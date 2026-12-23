"""Copier la dernière sauvegarde de la VM sur le poste et l'éprouver par une vraie restauration.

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
from datetime import UTC, datetime
from pathlib import Path

from scripts.cloud.verify_bundle import ARCHIVE, SHA, sha_file, verify_files


ROOT = Path(__file__).resolve().parents[2]
REMOTE = "/var/backups/fluxivance"
STAMP = re.compile(r"\d{8}T\d{4}Z")


def latest(names):
    """La liste d'empreintes est écrite en dernier : sa présence marque une sauvegarde complète."""
    stamps = [name.removeprefix("SHA256SUMS-") for name in names if name.startswith("SHA256SUMS-")]
    stamps = [stamp for stamp in stamps if STAMP.fullmatch(stamp)]
    if not stamps:
        raise ValueError("Aucune sauvegarde complète sur la VM.")
    return max(stamps)


def check_sums(folder, stamp):
    """Comparer les fichiers reçus aux empreintes calculées sur la VM."""
    expected = {}
    for line in (folder / f"SHA256SUMS-{stamp}").read_text(encoding="ascii").splitlines():
        digest, path = line.split(maxsplit=1)
        expected[path.rsplit("/", 1)[-1]] = digest
    names = {f"fluxivance-{stamp}.dump", f"archive-{stamp}.tgz"}
    if set(expected) != names:
        raise ValueError("La liste d'empreintes ne couvre pas la base et l'archive.")
    for name in sorted(names):
        if sha_file(folder / name) != expected[name]:
            raise ValueError(f"Copie altérée : {name}")


def extract(tarball, references, bundle):
    """Écrire les seules captures citées par la base. L'archive, prise juste après, peut en contenir d'autres."""
    wanted = {}
    for sha, uri in references:
        relative = ARCHIVE / sha[:2] / (sha + ".json.gz")
        if not SHA.fullmatch(sha) or uri != "data/" + relative.as_posix():
            raise ValueError("Référence de capture non canonique dans la base.")
        wanted[relative.as_posix()] = sha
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


def build(folder, stamp):
    """Restaurer la base reçue, relire chaque capture et écrire le lot de reprise."""
    from scripts.check_archive_restore import describe, restored

    bundle = folder / "bundle"
    bundle.mkdir()
    dump = (folder / f"fluxivance-{stamp}.dump").rename(bundle / "fluxivance.dump")
    tarball = folder / f"archive-{stamp}.tgz"
    with restored(dump) as copy:
        tables, rights, revision, references = describe(copy)
    if rights != "PASS":
        raise ValueError("Droits du collecteur incorrects dans la base restaurée.")
    manifest = {"status": "PASS", "origin": f"sauvegarde de la VM {stamp}", "checked_at": datetime.now(UTC).isoformat(),
                "migration": revision, "dump_bytes": dump.stat().st_size, "dump_sha256": sha_file(dump),
                "tables_compared": tables, "worker_privileges": rights,
                "copied_blobs": extract(tarball, references, bundle)}
    path = folder / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _, receipt = verify_files(bundle, path)
    (folder / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                         encoding="utf-8")
    tarball.unlink()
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
    args = parser.parse_args()
    if args.keep < 1:
        parser.error("--keep doit valoir au moins 1")
    host = "ubuntu@" + json.loads(args.vm.read_bytes())["public_ip"]
    options = ["-i", str(args.key), "-o", "BatchMode=yes", "-o", "ConnectTimeout=15"]
    if args.now:
        subprocess.run(["ssh", *options, host, "sudo systemctl start fluxivance-backup.service"], check=True, timeout=600)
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
    files = (f"SHA256SUMS-{stamp}", f"fluxivance-{stamp}.dump", f"archive-{stamp}.tgz")
    subprocess.run(["scp", "-q", *options, *(f"{host}:{REMOTE}/{name}" for name in files), str(partial)],
                   check=True, timeout=900)
    check_sums(partial, stamp)
    manifest = build(partial, stamp)
    partial.rename(final)
    rows = {table: description["rows"] for table, description in manifest["tables_compared"].items()}
    print(json.dumps({"statut": "PASS", "sauvegarde": stamp, "lot": str(final), "migration": manifest["migration"],
                      "captures": len(manifest["copied_blobs"]), "lignes_par_table": rows,
                      "copies_retirées": prune(args.out, args.keep)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, KeyError, ValueError, tarfile.TarError, subprocess.SubprocessError) as exc:
        print(f"ÉCHEC : {exc}", file=sys.stderr)
        sys.exit(1)
