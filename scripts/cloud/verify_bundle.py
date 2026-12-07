"""Contrôle hors ligne d'un lot Fluxivance et comparaison facultative de la base restaurée."""
import argparse
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path


ARCHIVE = Path("archive/patient_quebec")
SHA = re.compile(r"[0-9a-f]{64}")
MAX_BODY = 2 * 1024 * 1024


def sha_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def regular(root, relative):
    path = root
    for part in relative.parts:
        path = path / part
        if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
            raise ValueError(f"Lien inattendu dans le lot : {relative}")
    if not path.is_file():
        raise ValueError(f"Fichier manquant : {relative}")
    return path


def verify_files(bundle, manifest_path, installed_data=None):
    manifest = json.loads(manifest_path.read_bytes())
    if manifest.get("status") != "PASS" or manifest.get("worker_privileges") != "PASS":
        raise ValueError("Le rapport d’origine ne documente pas une restauration validée.")
    dump = regular(bundle, Path("fluxivance.dump"))
    digest = sha_file(dump)
    if digest != manifest["dump_sha256"] or dump.stat().st_size != manifest["dump_bytes"]:
        raise ValueError("Empreinte ou taille du dump incorrecte.")
    compressed = {}
    data = installed_data if installed_data is not None else bundle / "data"
    if data.is_symlink() or (hasattr(data, "is_junction") and data.is_junction()):
        raise ValueError("La racine de données doit être un répertoire ordinaire.")
    for record in manifest["copied_blobs"]:
        sha = record["sha256"]
        if not isinstance(sha, str) or not SHA.fullmatch(sha):
            raise ValueError("Empreinte JSON invalide dans le manifeste.")
        relative = ARCHIVE / sha[:2] / (sha + ".json.gz")
        uri = (Path("data") / relative).as_posix()
        if record["uri"] != uri or uri in compressed:
            raise ValueError("Référence non canonique ou dupliquée dans le manifeste.")
        path = regular(data, relative)
        if path.stat().st_size != record["compressed_bytes"]:
            raise ValueError(f"Taille du gzip incorrecte : {uri}")
        with gzip.open(path, "rb") as stream:
            body = stream.read(MAX_BODY + 1)
        if len(body) > MAX_BODY or hashlib.sha256(body).hexdigest() != sha:
            raise ValueError(f"Contenu du gzip incorrect : {uri}")
        compressed[uri] = sha_file(path)
    # Le lot exporté répertorie exclusivement les fichiers référencés par raw_snapshot.
    # Sur le volume publié, une quarantaine éventuelle est également un signe d'activité.
    found = {(Path("data") / path.relative_to(data)).as_posix() for path in (data / ARCHIVE).rglob("*")
             if path.is_file() or path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())}
    if found != set(compressed):
        raise ValueError("Le répertoire d’archives contient des entrées absentes du manifeste.")
    receipt = {"format": 1, "manifest_sha256": sha_file(manifest_path), "dump_sha256": digest,
               "compressed_sha256_by_uri": compressed}
    return manifest, receipt


def verify_database(name, manifest, compose=False):
    import psycopg
    from psycopg import IsolationLevel
    from psycopg.rows import dict_row
    from scripts.check_archive_restore import contents
    from scripts.verify_archive import privileges

    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", name):
        raise ValueError("Nom de base invalide.")
    params = {"dbname": name, "connect_timeout": 5, "options": "-c timezone=UTC"}
    if compose:
        from infra.entrypoint import password
        params.update(host="db", port=5432, user="fluxivance_admin", password=password("admin"))
    with psycopg.connect(**params) as db:
        db.read_only = True
        db.isolation_level = IsolationLevel.REPEATABLE_READ
        if db.info.server_version // 10000 != 16:
            raise ValueError("PostgreSQL 16 requis.")
        if db.execute("SHOW transaction_read_only").fetchone() != ("on",):
            raise ValueError("La connexion de vérification doit être en lecture seule.")
        tables = contents(db)
        if tables != manifest["tables_compared"]:
            differences = [t for t in sorted(set(tables) | set(manifest["tables_compared"]))
                           if tables.get(t) != manifest["tables_compared"].get(t)]
            raise ValueError("Contenu différent dans les tables : " + ", ".join(differences))
        revision = db.execute("SELECT version_num FROM public.alembic_version").fetchall()
        if revision != [(manifest["migration"],)]:
            raise ValueError("Révision Alembic différente du rapport.")
        references = set(db.execute("SELECT DISTINCT sha256,uri FROM public.raw_snapshot"))
        if references != {(b["sha256"], b["uri"]) for b in manifest["copied_blobs"]}:
            raise ValueError("Les références de la base diffèrent de la liste des gzip.")
        db.execute("SET LOCAL ROLE fluxivance_worker")
        with db.cursor(row_factory=dict_row) as cursor:
            if privileges(cursor)["status"] != "PASS":
                raise ValueError("Droits du rôle de collecte différents du contrat.")
        return {"base": name, "migration": manifest["migration"], "tables": len(tables),
                "lignes_par_table": {t: desc["rows"] for t, desc in tables.items()},
                "droits_worker": "PASS", "transaction": "READ ONLY REPEATABLE READ"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, help="Comparer au reçu d’origine conservé séparément.")
    parser.add_argument("--write-receipt", type=Path, help="Créer un nouveau reçu sans remplacer de fichier.")
    parser.add_argument("--installed-data", type=Path, help="Contrôler aussi l’archive installée sous cette racine data.")
    parser.add_argument("--database", help="Comparer la base en lecture seule, via la connexion libpq locale.")
    parser.add_argument("--compose", action="store_true", help="Lire le secret db_admin du service Compose init.")
    args = parser.parse_args()
    manifest, receipt = verify_files(args.bundle, args.manifest)
    if args.receipt and receipt != json.loads(args.receipt.read_bytes()):
        raise ValueError("Le reçu diffère : manifeste, dump ou octets gzip modifiés.")
    if args.installed_data:
        _, installed = verify_files(args.bundle, args.manifest, args.installed_data)
        if installed != receipt:
            raise ValueError("Les octets des gzip installés diffèrent du lot.")
    result = {"statut": "PASS", "gzip": len(receipt["compressed_sha256_by_uri"]),
              "dump_sha256": receipt["dump_sha256"], "manifeste_sha256": receipt["manifest_sha256"],
              "reçu_origine_comparé": bool(args.receipt), "volume_contrôlé": bool(args.installed_data)}
    if args.database:
        result["postgresql"] = verify_database(args.database, manifest, args.compose)
    if args.write_receipt:
        with args.write_receipt.open("x", encoding="utf-8") as out:
            json.dump(receipt, out, ensure_ascii=False, indent=2, sort_keys=True)
            out.write("\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, KeyError, ValueError) as exc:
        print(f"ÉCHEC : {exc}", file=sys.stderr)
        sys.exit(1)
