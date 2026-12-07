"""Préparer, depuis le compte administrateur local, les accès en lecture de l’observatoire."""
import os
import secrets
from pathlib import Path

import psycopg
from psycopg import sql


ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "data/local"
ROLE = "fluxivance_reader"
TABLES = ("territory", "site", "source", "source_contract", "raw_snapshot", "ed_observation", "job_run")
# Tables créées par les migrations 0004 (registre prospectif) et 0005 (collecte en ligne).
LEDGER_TABLES = ("model_registry", "feature_snapshot", "forecast", "observation_target", "evaluation", "online_run")


def private_file(path, content):
    try:
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w",
                       encoding="ascii", newline="\n") as stream:
            stream.write(content + "\n")
    except FileExistsError:
        pass


def grant_reader(db, password):
    role = db.execute("SELECT rolsuper,rolcreaterole,rolcreatedb,rolreplication,rolbypassrls "
                      "FROM pg_roles WHERE rolname=%s", (ROLE,)).fetchone()
    if role is None:
        db.execute(sql.SQL("CREATE ROLE fluxivance_reader LOGIN PASSWORD {}").format(sql.Literal(password)))
    elif any(role):
        raise RuntimeError("Le rôle de lecture existant possède des privilèges supplémentaires.")
    db.execute("ALTER ROLE fluxivance_reader SET default_transaction_read_only=on")
    db.execute("GRANT USAGE ON SCHEMA public TO fluxivance_reader")
    # Tables accordées seulement si leur migration est appliquée.
    ledger = [name for (name,) in db.execute(
        "SELECT t FROM unnest(%s::text[]) t WHERE to_regclass('public.'||t) IS NOT NULL",
        (list(LEDGER_TABLES),)).fetchall()]
    tables = sql.SQL(", ").join(sql.Identifier("public", table) for table in (*TABLES, *ledger))
    db.execute(sql.SQL("GRANT SELECT ON {} TO fluxivance_reader").format(tables))
    writable = db.execute("""
        SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='public' AND c.relkind IN ('r','p','v') AND
        (has_table_privilege(%s,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE') OR
         has_any_column_privilege(%s,c.oid,'INSERT,UPDATE'))
    """, (ROLE, ROLE)).fetchall()
    if writable or db.execute("SELECT has_schema_privilege(%s,'public','CREATE')", (ROLE,)).fetchone()[0]:
        raise RuntimeError("Les privilèges effectifs du lecteur permettent des écritures.")


def main():
    host, port, name = "127.0.0.1", 55432, "fluxivance"
    if not (LOCAL / "pgpass-admin").is_file():
        raise SystemExit("Initialiser d’abord le stockage privé avec local_archive.ps1 setup.")
    filename = LOCAL / "pgpass-reader"
    prefix = f"{host}:{port}:{name}:{ROLE}:"
    private_file(filename, prefix + secrets.token_hex(32))
    line = filename.read_text(encoding="ascii").strip()
    if not line.startswith(prefix) or not line[len(prefix):]:
        raise SystemExit("Le fichier de connexion du lecteur est invalide.")
    with psycopg.connect(host=host, port=port, dbname=name, user="fluxivance_admin",
                         passfile=str(LOCAL / "pgpass-admin"), connect_timeout=5) as db:
        grant_reader(db, line[len(prefix):])
    with psycopg.connect(host=host, port=port, dbname=name, user=ROLE, passfile=str(filename),
                         connect_timeout=5) as db:
        if db.execute("SHOW transaction_read_only").fetchone()[0] != "on":
            raise SystemExit("La session de l’observatoire accepte des écritures.")
        db.execute("SELECT id FROM ed_observation LIMIT 1")
    private_file(LOCAL / "observatoire-admin.token", secrets.token_urlsafe(32))
    print("Accès local vérifié. Le lecteur peut consulter les observations et les journaux.")


if __name__ == "__main__":
    main()
