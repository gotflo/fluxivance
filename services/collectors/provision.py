"""Prépare les références et les droits du rôle local après migration."""
import json
from pathlib import Path

import psycopg
from psycopg import sql


def main():
    registry = json.loads(Path("config/sources.yaml").read_text(encoding="utf-8"))
    src = next(s for s in registry["sources"] if s["id"] == "patient_quebec")
    password = Path("data/local/pgpass").read_text().rsplit(":", 1)[1].strip()
    with psycopg.connect() as db:
        if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='fluxivance_worker'").fetchone():
            db.execute(sql.SQL("CREATE ROLE fluxivance_worker LOGIN PASSWORD {}").format(sql.Literal(password)))
        db.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        db.execute("GRANT USAGE ON SCHEMA public TO fluxivance_worker")
        db.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO fluxivance_worker")
        db.execute("GRANT INSERT ON site,raw_snapshot,ed_observation,job_run,source_contract TO fluxivance_worker")
        db.execute("GRANT UPDATE (finished_at,status,rows,error_code,http_status,raw_id,next_attempt_at) ON job_run TO fluxivance_worker")
        db.execute("GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO fluxivance_worker")
        db.execute("INSERT INTO territory VALUES (%s,%s) ON CONFLICT DO NOTHING",
                   (registry["territory"], registry["timezone"]))
        db.execute("INSERT INTO source VALUES (%s,%s,%s) ON CONFLICT (id) DO UPDATE SET url=EXCLUDED.url, attribution=EXCLUDED.attribution",
                   (src["id"], src["url"], src["attribution"]))


if __name__ == "__main__":
    main()
