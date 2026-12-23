"""Copier la dernière sauvegarde de la VM sur le poste et l'éprouver par une vraie restauration.

La copie vient de la VM par SSH ou, si la VM a disparu, de l'espace de stockage par un lien de lecture (--link).
Le résultat (bundle, manifest.json, receipt.json) est le lot qu'attend restore_compose.sh : il permet
de remonter la plateforme sur une VM neuve si l'actuelle disparaît. PostgreSQL local doit être démarré.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import partial as bound
from pathlib import Path

from scripts.cloud.verify_bundle import ARCHIVE, SHA, sha_file, verify_files


ROOT = Path(__file__).resolve().parents[2]
REMOTE = "/var/backups/fluxivance"
STAMP = re.compile(r"\d{8}T\d{4}Z")
WAITS = (2, 10, 30)


def call(request, waits=WAITS):
    """Corps de la réponse de l'espace de stockage. Une panne passagère est réessayée, un refus ne l'est pas."""
    for wait in (*waits, None):
        try:
            with urllib.request.urlopen(request, timeout=120) as answer:
                return answer.read()
        except urllib.error.HTTPError as exc:
            if wait is None or (exc.code < 500 and exc.code != 429):
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if wait is None:
                raise
        time.sleep(wait)


def latest(names):
    """La liste d'empreintes est écrite en dernier : sa présence marque une sauvegarde complète."""
    stamps = [name.removeprefix("SHA256SUMS-") for name in names if name.startswith("SHA256SUMS-")]
    stamps = [stamp for stamp in stamps if STAMP.fullmatch(stamp)]
    if not stamps:
        raise ValueError("Aucune sauvegarde complète sur la VM.")
    return max(stamps)


def check_sums(folder, stamp, base_only=False):
    """Comparer les fichiers reçus aux empreintes calculées sur la VM. L'espace de stockage n'a que la base."""
    expected = {}
    for line in (folder / f"SHA256SUMS-{stamp}").read_text(encoding="ascii").splitlines():
        digest, path = line.split(maxsplit=1)
        expected[path.rsplit("/", 1)[-1]] = digest
    names = {f"fluxivance-{stamp}.dump", f"archive-{stamp}.tgz"}
    if set(expected) != names:
        raise ValueError("La liste d'empreintes ne couvre pas la base et l'archive.")
    for name in sorted(names - ({f"archive-{stamp}.tgz"} if base_only else set())):
        if sha_file(folder / name) != expected[name]:
            raise ValueError(f"Copie altérée : {name}")


def canonical(references):
    """Chemin de chaque capture citée par la base, refusé s'il sort de la forme attendue."""
    wanted = {}
    for sha, uri in references:
        relative = ARCHIVE / sha[:2] / (sha + ".json.gz")
        if not SHA.fullmatch(sha) or uri != "data/" + relative.as_posix():
            raise ValueError("Référence de capture non canonique dans la base.")
        wanted[relative.as_posix()] = sha
    return wanted


def extract(tarball, references, bundle):
    """Écrire les seules captures citées par la base. L'archive, prise juste après, peut en contenir d'autres."""
    wanted = canonical(references)
    records = []
    with tarfile.open(tarball, "r|gz") as archive:
        for member in archive:
            sha = wanted.pop(member.name, None) if member.isreg() else None
            if sha is None:
                continue
            target = bundle / "data" / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as out:
                shutil.copyfileobj(archive.extractfile(member), out)
            records.append({"sha256": sha, "uri": "data/" + member.name, "compressed_bytes": target.stat().st_size})
    if wanted:
        raise ValueError(f"{len(wanted)} capture(s) citée(s) par la base et absente(s) de l'archive.")
    return sorted(records, key=lambda record: record["sha256"])


def listing(link, prefix):
    names, start = [], ""
    while start is not None:
        query = urllib.parse.urlencode({"prefix": prefix, "start": start} if start else {"prefix": prefix})
        page = json.loads(call(f"{link}?{query}"))
        names += [item["name"] for item in page["objects"]]
        start = page.get("nextStartWith")
    return names


def download(link, references, bundle, waits=WAITS):
    """Rapporter de l'espace de stockage les captures citées par la base."""
    def one(item):
        name, sha = item
        body = call(f"{link}captures/{sha[:2]}/{sha}.json.gz", waits)
        target = bundle / "data" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
        return {"sha256": sha, "uri": "data/" + name, "compressed_bytes": len(body)}

    with ThreadPoolExecutor(8) as pool:
        return sorted(pool.map(one, canonical(references).items()), key=lambda record: record["sha256"])


def build(folder, stamp, captures):
    """Restaurer la base reçue, relire chaque capture et écrire le lot de reprise."""
    from scripts.check_archive_restore import describe, restored

    bundle = folder / "bundle"
    bundle.mkdir()
    dump = (folder / f"fluxivance-{stamp}.dump").rename(bundle / "fluxivance.dump")
    with restored(dump) as copy:
        tables, rights, revision, references = describe(copy)
    if rights != "PASS":
        raise ValueError("Droits du collecteur incorrects dans la base restaurée.")
    manifest = {"status": "PASS", "origin": f"sauvegarde de la VM {stamp}", "checked_at": datetime.now(UTC).isoformat(),
                "migration": revision, "dump_bytes": dump.stat().st_size, "dump_sha256": sha_file(dump),
                "tables_compared": tables, "worker_privileges": rights,
                "copied_blobs": captures(references, bundle)}
    path = folder / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _, receipt = verify_files(bundle, path)
    (folder / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                         encoding="utf-8")
    return manifest


def prune(root, keep):
    """Retirer les copies les plus anciennes ; seuls les dossiers nommés par une date de sauvegarde sont concernés."""
    copies = sorted(path for path in root.iterdir() if path.is_dir() and STAMP.fullmatch(path.name))
    for path in copies[:-keep]:
        shutil.rmtree(path)
    return len(copies[:-keep])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vm", type=Path, default=ROOT / "data/local/oracle_vm_micro.json", help="Fiche de la VM.")
    parser.add_argument("--key", type=Path, default=Path.home() / ".ssh/fluxivance_oracle")
    parser.add_argument("--out", type=Path, default=ROOT / "data/local/copies_vm")
    parser.add_argument("--keep", type=int, default=7, help="Nombre de copies gardées sur le poste.")
    parser.add_argument("--now", action="store_true", help="Lancer d'abord une sauvegarde sur la VM.")
    parser.add_argument("--link", type=Path, help="Fichier d'un lien de lecture : partir de l'espace de stockage.")
    args = parser.parse_args()
    if args.keep < 1:
        parser.error("--keep doit valoir au moins 1")
    if args.link and args.now:
        parser.error("--now demande une VM en marche")
    link = args.link.read_text(encoding="ascii").strip() if args.link else None
    host = "ubuntu@" + json.loads(args.vm.read_bytes())["public_ip"]
    options = ["-i", str(args.key), "-o", "BatchMode=yes", "-o", "ConnectTimeout=15"]
    if args.now:
        subprocess.run(["ssh", *options, host, "sudo systemctl start fluxivance-backup.service"], check=True, timeout=600)
    if link:
        names = [name.removeprefix("bases/") for name in listing(link, "bases/")]
    else:
        names = subprocess.run(["ssh", *options, host, "ls " + REMOTE], check=True, timeout=60,
                               capture_output=True, text=True).stdout.split()
    stamp = latest(names)
    final = args.out / stamp
    if final.exists():
        print(json.dumps({"statut": "DÉJÀ COPIÉE", "sauvegarde": stamp}, ensure_ascii=False))
        return
    partial = args.out / (stamp + ".partiel")
    if partial.exists():
        shutil.rmtree(partial)
    partial.mkdir(parents=True)
    files = (f"SHA256SUMS-{stamp}", f"fluxivance-{stamp}.dump")
    tarball = partial / f"archive-{stamp}.tgz"
    if link:
        for name in files:
            (partial / name).write_bytes(call(f"{link}bases/{name}"))
    else:
        subprocess.run(["scp", "-q", *options, *(f"{host}:{REMOTE}/{name}" for name in (*files, tarball.name)),
                        str(partial)], check=True, timeout=900)
    check_sums(partial, stamp, base_only=bool(link))
    manifest = build(partial, stamp, bound(download, link) if link else bound(extract, tarball))
    tarball.unlink(missing_ok=True)
    partial.rename(final)
    rows = {table: description["rows"] for table, description in manifest["tables_compared"].items()}
    print(json.dumps({"statut": "PASS", "origine": "stockage" if link else "VM", "sauvegarde": stamp,
                      "lot": str(final), "migration": manifest["migration"],
                      "captures": len(manifest["copied_blobs"]), "lignes_par_table": rows,
                      "copies_retirées": prune(args.out, args.keep)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, KeyError, ValueError, tarfile.TarError, subprocess.SubprocessError) as exc:
        print(f"ÉCHEC : {exc}", file=sys.stderr)
        sys.exit(1)
