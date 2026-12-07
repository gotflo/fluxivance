"""Démonstration locale isolée du cycle de prévision sur des données synthétiques."""

import json
import os
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql

from packages.features.hospital import digest
from services.forecasting.ledger import issue, require_fixture
from services.validation.ledger import reconcile, scores

SOURCE = "synthetic_forecast"
SITE = "synthetic-site"
ORIGIN = datetime(2024, 11, 3, 5, 40, tzinfo=UTC)
CONTRACT = digest({"synthetic": True})
ROOT = Path(__file__).resolve().parents[2]


@contextmanager
def isolated_schema():
    if os.environ.get("PGDATABASE") != "fluxivance_synthetic" or os.environ.get("PGHOST") not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise ValueError(
            "Définir explicitement PGDATABASE=fluxivance_synthetic et PGHOST sur la boucle locale."
        )
    schema = "synthetic_forecast_" + uuid4().hex
    identifier = sql.Identifier(schema)
    with psycopg.connect(autocommit=True) as db:
        require_fixture(db)
        db.execute(sql.SQL("CREATE SCHEMA {}").format(identifier))
        try:
            db.execute(sql.SQL("SET search_path TO {}").format(identifier))
            # Alembic ouvre une connexion séparée. PGOPTIONS dirige cette connexion vers le schéma isolé.
            previous = os.environ.get("PGOPTIONS")
            os.environ["PGOPTIONS"] = f"-csearch_path={schema}"
            try:
                command.upgrade(Config(str(ROOT / "alembic.ini")), "0004_prevision")
            finally:
                if previous is None:
                    os.environ.pop("PGOPTIONS", None)
                else:
                    os.environ["PGOPTIONS"] = previous
            db.execute("INSERT INTO territory VALUES ('synthetic','America/Toronto')")
            db.execute("INSERT INTO source VALUES (%s,'https://synthetic.invalid','synthetic')", (SOURCE,))
            db.execute("INSERT INTO site VALUES (%s,%s,'synthetic','Site synthétique',0,0)", (SOURCE, SITE))
            db.execute(
                "INSERT INTO source_contract VALUES (%s,%s,%s::jsonb)",
                (CONTRACT, SOURCE, '{"synthetic":true}'),
            )
            yield db, schema
        finally:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(identifier))


def add_observation(db, observed_at, known_at, value, revision=1, *, flags=(), stale=False):
    """Construit une observation agrégée de test et son origine explicitement synthétique."""
    fingerprint = digest([observed_at.isoformat(), known_at.isoformat(), value, revision, list(flags), stale])
    row = db.execute(
        """
        INSERT INTO raw_snapshot (source_id,fetched_at,http_status,sha256,uri,schema_version,provider_fetched_at,
            provider_stale,stale_at_fetch,contract_sha256)
        VALUES (%s,%s,200,%s,'synthetic://fixture','synthetic',%s,%s,%s,%s) RETURNING id
    """,
        (SOURCE, known_at, fingerprint, known_at, stale, stale, CONTRACT),
    ).fetchone()[0]
    return db.execute(
        """
        INSERT INTO ed_observation (source_id,site_id,observed_at,known_at,ingested_at,revision,raw_id,measure_sha256,
            patients_waiting,patients_present,occupancy_pct,quality_flags)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,40,125,%s) RETURNING id
    """,
        (SOURCE, SITE, observed_at, known_at, known_at, revision, row, fingerprint, value, list(flags)),
    ).fetchone()[0]


def run():
    with isolated_schema() as (db, _):
        add_observation(db, ORIGIN, ORIGIN + timedelta(minutes=1), 32)
        series = {
            "source": SOURCE,
            "site": SITE,
            "metric": "patients_waiting",
            "horizon": 1,
            "model": "persistence-v1",
        }
        forecast = issue(
            db,
            **series,
            cutoff_at=ORIGIN + timedelta(minutes=2),
            generated_at=ORIGIN + timedelta(minutes=3),
            run_id=uuid4(),
        )
        target = ORIGIN + timedelta(hours=1)
        add_observation(db, target, target + timedelta(minutes=2), 35)
        reconcile(db, forecast, target + timedelta(minutes=3))
        return {
            "synthetic": True,
            "forecast_id": str(forecast),
            "point": 32,
            "target_at": target.isoformat(),
            "metrics": scores(db, **series, as_of=target + timedelta(minutes=4)),
        }


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
