"""Provisionner les rôles dans une base d'amorçage neuve du projet Compose de reprise."""
import os
import re
import sys
import tempfile
from pathlib import Path

from alembic import command
from alembic.config import Config
import psycopg
from psycopg import sql

from infra.entrypoint import ROLES, TARGET, password
from scripts.provision_reader import grant_reader
from services.collectors import provision


def main():
    name = sys.argv[1]
    if not re.fullmatch(r"fluxivance_bootstrap_[a-f0-9]{32}", name):
        raise ValueError("Nom de base d’amorçage inattendu.")
    with tempfile.TemporaryDirectory() as temp:
        credentials = Path(temp) / "pgpass"
        with os.fdopen(os.open(credentials, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600), "w") as file:
            for label, role in ROLES.items():
                file.write(f"db:5432:*:{role}:{password(label)}\n")
        os.environ.update(PGHOST="db", PGPORT="5432", PGPASSFILE=str(credentials), PGUSER=ROLES["admin"],
                          PGDATABASE=name, PGCONNECT_TIMEOUT="5")
        with psycopg.connect(dbname="postgres", autocommit=True) as admin:
            if admin.info.server_version // 10000 != 16:
                raise ValueError("PostgreSQL 16 requis.")
            if admin.execute("SELECT 1 FROM pg_database WHERE datname NOT IN ('postgres','template0','template1')").fetchone():
                raise ValueError("Le cluster de reprise contient déjà une base applicative.")
            if admin.execute("SELECT 1 FROM pg_roles WHERE rolname IN ('fluxivance_reader','fluxivance_worker')").fetchone():
                raise ValueError("Des rôles de l’application existent déjà dans le cluster.")
            admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0 ENCODING 'UTF8'").format(sql.Identifier(name)))
        command.upgrade(Config("alembic.ini"), TARGET)
        # Le provisionneur du projet lit le dernier champ d'un passfile individuel.
        worker_file = Path(temp) / "worker"
        with os.fdopen(os.open(worker_file, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600), "w") as file:
            file.write(f"db:5432:{name}:{ROLES['worker']}:{password('worker')}\n")
        os.environ["FLUXIVANCE_WORKER_PASSFILE"] = str(worker_file)
        provision.main()
        with psycopg.connect() as db:
            grant_reader(db, password("reader"))
        for label in ("reader", "worker"):
            with psycopg.connect(user=ROLES[label]) as db:
                db.execute("SELECT id FROM ed_observation LIMIT 1")
    print("Rôles du nouveau cluster vérifiés.")


if __name__ == "__main__":
    main()
