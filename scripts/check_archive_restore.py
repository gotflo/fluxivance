"""Tester la restauration du lot PostgreSQL et de ses gzip dans une base locale jetable."""
import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import IsolationLevel, sql
from psycopg.rows import dict_row

from scripts.verify_archive import privileges


ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "data/tooling/pgsql/bin"
LOCAL = ROOT / "data/local"
ACCESS = dict(host="127.0.0.1", hostaddr="127.0.0.1", port=55432, user="fluxivance_admin",
              passfile=str(LOCAL / "pgpass-admin"), connect_timeout=5, options="-c timezone=UTC")


def contents(db):
    names = db.execute("""
        SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename
    """).fetchall()
    result = {}
    for (name,) in names:
        query = sql.SQL('SELECT row_to_json(t)::text FROM public.{} t ORDER BY row_to_json(t)::text COLLATE "C"')
        checksum = hashlib.sha256()
        rows = 0
        for (line,) in db.execute(query.format(sql.Identifier(name))):
            checksum.update(line.encode("utf-8") + b"\n")
            rows += 1
        result[name] = {"rows": rows, "sha256": checksum.hexdigest()}
    return result


def copy_blobs(db, destination):
    blobs = db.execute("SELECT DISTINCT sha256, uri FROM raw_snapshot ORDER BY sha256").fetchall()
    records = []
    for sha, uri in blobs:
        relative = Path("data/archive/patient_quebec") / sha[:2] / (sha + ".json.gz")
        if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha) or Path(uri) != relative:
            raise ValueError("Chemin ou empreinte hors du périmètre de restauration S1")
        original = (ROOT / relative).resolve()
        original.relative_to((ROOT / "data/archive/patient_quebec").resolve())
        copy = destination / relative
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, copy)
        with gzip.open(copy, "rb") as stream:
            body = stream.read(2 * 1024 * 1024 + 1)
        if len(body) > 2 * 1024 * 1024 or hashlib.sha256(body).hexdigest() != sha:
            raise ValueError(f"Empreinte du gzip restauré incorrecte pour {sha}")
        records.append({"sha256": sha, "uri": relative.as_posix(), "compressed_bytes": copy.stat().st_size})
    return records


def client_env():
    return {**os.environ, "PGHOST": ACCESS["host"], "PGHOSTADDR": ACCESS["hostaddr"],
            "PGPORT": str(ACCESS["port"]), "PGUSER": ACCESS["user"], "PGPASSFILE": ACCESS["passfile"],
            "PGCONNECT_TIMEOUT": "5", "PGCLIENTENCODING": "UTF8", "PGOPTIONS": "-c timezone=UTC"}


@contextmanager
def restored(dump):
    """Restaurer le dump dans une base locale jetable, ouverte en lecture seule puis retirée."""
    scratch = "fluxivance_restore_" + uuid4().hex
    scratch_id = sql.Identifier(scratch)
    with psycopg.connect(dbname="postgres", autocommit=True, **ACCESS) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0 ENCODING 'UTF8'").format(scratch_id))
        try:
            subprocess.run([BIN / "pg_restore.exe", "--exit-on-error", "--single-transaction",
                            "--dbname", scratch, dump], check=True, env=client_env(), timeout=180)
            with psycopg.connect(dbname=scratch, **ACCESS) as copy:
                copy.read_only = True
                yield copy
        finally:
            # CREATE a réussi sur ce nom inédit ; seule cette base temporaire est retirée.
            admin.execute(sql.SQL("DROP DATABASE {}").format(scratch_id))


def describe(copy):
    """Contenu des tables, droits du collecteur, migration et captures référencées d'une base restaurée."""
    tables = contents(copy)
    copy.execute("SET LOCAL ROLE fluxivance_worker")
    with copy.cursor(row_factory=dict_row) as cursor:
        rights = privileges(cursor)["status"]
    revision = copy.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    return tables, rights, revision, set(copy.execute("SELECT DISTINCT sha256,uri FROM raw_snapshot").fetchall())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    start = datetime.now(UTC)
    stamp = start.strftime("%Y%m%dT%H%M%S%fZ")
    bundle = LOCAL / "restore_checks" / stamp
    bundle.mkdir(parents=True, exist_ok=False)
    dump = bundle / "fluxivance.dump"

    with psycopg.connect(dbname="fluxivance", **ACCESS) as origin:
        origin.isolation_level = IsolationLevel.REPEATABLE_READ
        origin.read_only = True
        snapshot, version = origin.execute("SELECT pg_export_snapshot(), current_setting('server_version')").fetchone()
        subprocess.run([BIN / "pg_dump.exe", "--dbname=fluxivance", "--format=custom",
                        "--snapshot", snapshot, "--file", dump], check=True, env=client_env(), timeout=180)
        original_tables = contents(origin)
        blobs = copy_blobs(origin, bundle)

    timer = time.monotonic()
    with restored(dump) as copy:
        restored_tables, rights, revision, restored_blobs = describe(copy)
    if restored_tables != original_tables or rights != "PASS":
        raise ValueError("Écart sur le contenu des tables ou les droits restaurés")
    if restored_blobs != {(r["sha256"], r["uri"]) for r in blobs}:
        raise ValueError("Écart entre les références restaurées et les gzip copiés")
    with dump.open("rb") as stream:
        dump_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    result = {"status": "PASS", "started_at": start.isoformat(), "finished_at": datetime.now(UTC).isoformat(),
              "postgres_version": version, "migration": revision, "backup_path": bundle.relative_to(ROOT).as_posix(),
              "dump_bytes": dump.stat().st_size, "dump_sha256": dump_sha256,
              "restore_and_compare_seconds": round(time.monotonic() - timer, 3),
              "tables_compared": restored_tables, "worker_privileges": rights,
              "copied_blobs": blobs, "temporary_database_removed": True}
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"restauration_{stamp}.json"
    with path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(path)


if __name__ == "__main__":
    main()
