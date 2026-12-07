"""Restaurer un lot vérifié dans une nouvelle base PostgreSQL 16 via libpq."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql

from scripts.cloud.verify_bundle import verify_database, verify_files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--pg-restore", default="pg_restore")
    parser.add_argument("--rehearse", action="store_true",
                        help="Retirer uniquement la candidate créée par cet essai après la comparaison.")
    args = parser.parse_args()
    manifest, receipt = verify_files(args.bundle, args.manifest)
    if receipt != json.loads(args.receipt.read_bytes()):
        raise ValueError("Le reçu d’origine ne correspond pas au lot.")
    stage = "fluxivance_stage_" + uuid4().hex
    identifier = sql.Identifier(stage)
    with psycopg.connect(dbname="postgres", autocommit=True, connect_timeout=5) as admin:
        if admin.info.server_version // 10000 != 16:
            raise ValueError("La base candidate exige PostgreSQL 16.")
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0 ENCODING 'UTF8'").format(identifier))
        print(f"Base candidate créée : {stage}", file=sys.stderr, flush=True)
        try:
            subprocess.run([args.pg_restore, "--no-password", "--exit-on-error", "--single-transaction",
                            "--dbname", stage, str(args.bundle / "fluxivance.dump")], check=True,
                           env={**os.environ, "PGCONNECT_TIMEOUT": "5", "PGCLIENTENCODING": "UTF8"})
            result = verify_database(stage, manifest)
        finally:
            if args.rehearse:
                admin.execute(sql.SQL("DROP DATABASE {}").format(identifier))
    print(json.dumps({"statut": "PASS", "mode": "répétition" if args.rehearse else "candidate conservée",
                      "gzip": len(manifest["copied_blobs"]), **result}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
