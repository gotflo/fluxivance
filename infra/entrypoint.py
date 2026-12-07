"""Démarrage des composants Compose sur le seul service PostgreSQL interne."""
import os
import re
import sys
import tempfile
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config

from scripts.provision_reader import grant_reader
from services.collectors import provision


# Même révision que la base réelle du poste depuis l'ADR 0005 : une base restaurée doit être acceptée.
TARGET = "0005_collecte_en_ligne"
PREVIOUS = ("0001_collecte", "0002_contrat", "0003_contrat_requis", "0004_prevision")
HOST, PORT, DATABASE = "db", "5432", "fluxivance"
ROLES = {"admin": "fluxivance_admin", "reader": "fluxivance_reader", "worker": "fluxivance_worker"}


def password(label):
    text = (Path("/run/secrets")/f"db_{label}").read_text(encoding="ascii").strip()
    if not re.fullmatch(r"[0-9a-f]{64}", text):
        raise ValueError(f"Secret de connexion {label} invalide.")
    return text


def passfile(directory, label):
    path = directory/f"pgpass-{label}"
    with os.fdopen(os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600), "w", encoding="ascii") as stream:
        stream.write(f"{HOST}:{PORT}:{DATABASE}:{ROLES[label]}:{password(label)}\n")
    return str(path)


def initialize(directory):
    # Refuser une base ayant dépassé la migration cible ou portant une révision inconnue.
    # La commande « upgrade » ne doit jamais servir à ramener un schéma plus récent.
    with psycopg.connect() as db:
        if db.info.server_version // 10_000 != 16:
            raise RuntimeError("L’observatoire Compose requiert PostgreSQL 16.")
        if db.execute("SELECT to_regclass('public.alembic_version')").fetchone()[0]:
            versions = {r[0] for r in db.execute("SELECT version_num FROM public.alembic_version")}
            if len(versions) != 1 or not versions <= {*PREVIOUS, TARGET}:
                raise RuntimeError("Migration existante incompatible avec l’observatoire.")
    command.upgrade(Config("alembic.ini"), TARGET)
    os.environ["FLUXIVANCE_WORKER_PASSFILE"] = passfile(directory, "worker")
    provision.main()
    with psycopg.connect() as db:
        if db.execute("SELECT version_num FROM public.alembic_version").fetchall() != [(TARGET,)]:
            raise RuntimeError("Version Alembic inattendue.")
        grant_reader(db, password("reader"))
    # Un volume restauré peut contenir des rôles dont les secrets diffèrent.
    for label in ("reader", "worker"):
        path = passfile(directory, label) if label == "reader" else os.environ["FLUXIVANCE_WORKER_PASSFILE"]
        with psycopg.connect(user=ROLES[label], passfile=path) as db:
            db.execute("SELECT id FROM ed_observation LIMIT 1")
            if label == "reader" and db.execute("SHOW transaction_read_only").fetchone()[0] != "on":
                raise RuntimeError("Le rôle API doit être en lecture seule.")
    print(f"PostgreSQL 16, migration {TARGET} et deux logins vérifiés.")


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("init", "api", "scheduler"):
        raise SystemExit("Action attendue : init, api ou scheduler.")
    mode = sys.argv[1]
    label = {"init": "admin", "api": "reader", "scheduler": "worker"}[mode]
    os.umask(0o077)
    directory = Path(tempfile.mkdtemp(prefix="fluxivance-pg-"))
    credentials = passfile(directory, label)
    os.environ.update(PGHOST=HOST, PGPORT=PORT, PGDATABASE=DATABASE, PGUSER=ROLES[label],
                      PGPASSFILE=credentials, PGCONNECT_TIMEOUT="5", PGTZ="UTC", PGCLIENTENCODING="UTF8")
    if mode == "init":
        initialize(directory)
    elif mode == "api":
        os.environ.update(FLUXIVANCE_DB_HOST=HOST, FLUXIVANCE_DB_PORT=PORT,
                          FLUXIVANCE_DB_NAME=DATABASE, FLUXIVANCE_DB_PASSFILE=credentials)
        os.execv(sys.executable, [sys.executable, "-m", "uvicorn", "apps.api.main:app", "--host",
                                  "0.0.0.0", "--port", "8000", "--no-proxy-headers"])
    else:
        os.execv(sys.executable, [sys.executable, "-m", "services.collectors.worker"])


if __name__ == "__main__":
    main()
