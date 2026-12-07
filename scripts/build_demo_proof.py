"""Construit la démonstration SYNTHÉTIQUE de la fiche de preuve, par le vrai pipeline.

Émission, rapprochement et lecture HTTP passent par le code de production, dans un schéma jetable de la
base `fluxivance_synthetic`. Les valeurs sont générées : elles ne décrivent aucun hôpital et ne peuvent
figurer dans aucun tableau de performance. Usage :
    PGDATABASE=fluxivance_synthetic python scripts/build_demo_proof.py --out apps/web/public/demo
"""
import argparse
import json
import math
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import psycopg
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from apps.api.db import SOURCE, connection
from apps.api.main import app
from packages.features.hospital import digest
from services.forecasting.worker import emit_cycle, reconcile_cycle

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = datetime(2026, 11, 30, 18, 50, tzinfo=UTC)
HOUR, MIN = timedelta(hours=1), timedelta(minutes=1)


def waiting(t):
    """Profil journalier déterministe, sans prétention de réalisme."""
    local = (t.hour - 5) % 24
    return round(18 + 9 * math.sin((local - 8) / 24 * 2 * math.pi) + 2 * math.cos(t.day))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get("PGDATABASE") != "fluxivance_synthetic" or os.getenv("PGHOST") not in ("127.0.0.1", "localhost"):
        raise SystemExit("Réservé à la base locale fluxivance_synthetic.")
    name = "synthetic_demo_" + uuid4().hex
    with psycopg.connect(autocommit=True) as writer, psycopg.connect(autocommit=True, row_factory=dict_row) as reader:
        writer.execute("SET TIME ZONE 'UTC'")
        writer.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
        try:
            writer.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(name)))
            with patch.dict(os.environ, {"PGOPTIONS": "-csearch_path=" + name}):
                command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
            writer.execute("INSERT INTO territory VALUES ('synthetic','America/Toronto')")
            writer.execute("INSERT INTO source VALUES (%s,'https://synthetic.invalid','Données synthétiques')", (SOURCE,))
            writer.execute("INSERT INTO site VALUES (%s,'100','synthetic','Site synthétique',45,-70)", (SOURCE,))
            writer.execute("INSERT INTO source_contract VALUES ('synthetic',%s,%s)",
                           (SOURCE, Jsonb({"attribution": "Données synthétiques : démonstration du logiciel"})))

            def observe(at, value):
                sha = digest(["synthetic", at.isoformat(), value])
                raw = writer.execute("""INSERT INTO raw_snapshot(source_id,fetched_at,http_status,sha256,uri,
                      schema_version,provider_fetched_at,provider_stale,stale_at_fetch,contract_sha256)
                      VALUES (%s,%s,200,%s,'synthetic://demo','1.0',%s,false,false,'synthetic') RETURNING id""",
                                     (SOURCE, at + 2 * MIN, sha, at + 2 * MIN)).fetchone()[0]
                writer.execute("""INSERT INTO ed_observation(source_id,site_id,observed_at,known_at,raw_id,revision,
                      measure_sha256,quality_flags,patients_waiting,patients_present,occupancy_pct)
                      VALUES (%s,'100',%s,%s,%s,1,%s,ARRAY['synthetic'],%s,%s,%s)""",
                               (SOURCE, at, at + 2 * MIN, raw, sha, value, value + 25, 80 + value))

            for lag in range(170, -1, -1):
                observe(ORIGIN - lag * HOUR, waiting(ORIGIN - lag * HOUR))
            emit_cycle(writer, source=SOURCE, sites=["100"], now=ORIGIN + 5 * MIN,
                       models=["persistence-v1", "daily-naive-v1"], horizons=[1, 3, 6], metrics=["patients_waiting"])
            for step in (1, 2, 3):
                observe(ORIGIN + step * HOUR, waiting(ORIGIN + step * HOUR))
            reconcile_cycle(writer, source=SOURCE, now=ORIGIN + 3 * HOUR + 4 * MIN)

            reader.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(name)))
            app.dependency_overrides[connection] = lambda: reader
            client = TestClient(app)
            forecasts = client.get("/api/v1/sites/100/forecasts", params={"metric": "patients_waiting"}).json()
            chosen = next(f for f in forecasts["items"] if f["model_version"] == "daily-naive-v1"
                          and f["horizon_h"] == 3)
            proof = client.get(f"/api/v1/forecasts/{chosen['id']}/proof").json()
            history = client.get("/api/v1/sites/100/history", params={
                "metric": "patients_waiting", "from": (ORIGIN - 24 * HOUR).isoformat(),
                "to": (ORIGIN + 4 * HOUR).isoformat()}).json()
            app.dependency_overrides.pop(connection)
        finally:
            writer.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name)))
    if not all(v is not False for v in proof["checks"].values()):
        raise SystemExit("Un contrôle de la preuve synthétique a échoué.")
    payload = {"synthetic": True,
               "notice": "DONNÉES SYNTHÉTIQUES : démonstration du logiciel. Aucun résultat réel.",
               "generator": "scripts/build_demo_proof.py (pipeline de production, schéma fluxivance_synthetic)",
               "site": {"id": "100", "name": "Site synthétique"},
               "forecasts": forecasts["items"], "proof": proof, "history": history["items"]}
    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / "preuve-synthetique.json"
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(target, len(forecasts["items"]), "prévisions", proof["forecast"]["evaluation_status"])


if __name__ == "__main__":
    main()
