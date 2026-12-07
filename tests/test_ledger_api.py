"""F11–F14, F19 : lecture HTTP du registre prospectif sur un schéma synthétique à la dernière migration."""
import csv
import io
import json
import math
import os
import tempfile
import unittest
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
from services.forecasting.ledger import issue
from services.forecasting.worker import emit_cycle, reconcile_cycle
from services.validation.ledger import reconcile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "/api/v1"
ORIGIN = datetime(2024, 11, 3, 5, 50, tzinfo=UTC)
MIN, HOUR = timedelta(minutes=1), timedelta(hours=1)


@unittest.skipUnless(os.environ.get("PGDATABASE") == "fluxivance_synthetic",
                     "Définir PGDATABASE=fluxivance_synthetic pour les tests du registre.")
class LedgerApiTests(unittest.TestCase):
    def setUp(self):
        if os.getenv("PGHOST") not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("La base synthétique doit être locale.")
        self.writer = psycopg.connect(autocommit=True)
        self.addCleanup(self.writer.close)
        assert self.writer.execute("SELECT current_database()").fetchone()[0] == "fluxivance_synthetic"
        name = "synthetic_ledger_" + uuid4().hex
        schema = sql.Identifier(name)
        self.writer.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        self.addCleanup(self.writer.execute, sql.SQL("DROP SCHEMA {} CASCADE").format(schema))
        self.writer.execute(sql.SQL("SET search_path TO {}").format(schema))
        with patch.dict(os.environ, {"PGOPTIONS": "-csearch_path=" + name}):
            command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
        w = self.writer
        w.execute("INSERT INTO territory VALUES ('synthetic','America/Toronto')")
        w.execute("INSERT INTO source VALUES (%s,'https://synthetic.invalid','synthetic')", (SOURCE,))
        w.execute("INSERT INTO site VALUES (%s,'100','synthetic','Site synthétique',45,-70)", (SOURCE,))
        w.execute("INSERT INTO source_contract VALUES ('synthetic',%s,%s)",
                  (SOURCE, Jsonb({"attribution": "Attribution de test synthétique"})))
        self.reader = psycopg.connect(autocommit=True, row_factory=dict_row)
        self.addCleanup(self.reader.close)
        self.reader.execute(sql.SQL("SET search_path TO {}").format(schema))
        app.dependency_overrides[connection] = lambda: self.reader
        self.addCleanup(app.dependency_overrides.pop, connection)
        self.client = TestClient(app)

    def observe(self, observed_at, known_at, waiting, revision=1):
        sha = digest([observed_at.isoformat(), revision, waiting])
        raw = self.writer.execute("""INSERT INTO raw_snapshot(source_id,fetched_at,http_status,sha256,uri,schema_version,
              provider_fetched_at,provider_stale,stale_at_fetch,contract_sha256)
              VALUES (%s,%s,200,%s,'synthetic://fixture','1.0',%s,false,false,'synthetic') RETURNING id""",
                                  (SOURCE, known_at, sha, known_at)).fetchone()[0]
        return self.writer.execute("""INSERT INTO ed_observation(source_id,site_id,observed_at,known_at,raw_id,revision,
              measure_sha256,quality_flags,patients_waiting,patients_present,occupancy_pct)
              VALUES (%s,'100',%s,%s,%s,%s,%s,ARRAY['synthetic'],%s,40,125) RETURNING id""",
                                   (SOURCE, observed_at, known_at, raw, revision, sha, waiting)).fetchone()[0]

    def emit(self, horizon=1):
        return issue(self.writer, source=SOURCE, site="100", metric="patients_waiting", cutoff_at=ORIGIN + 2 * MIN,
                     generated_at=ORIGIN + 3 * MIN, horizon=horizon, model="persistence-v1", run_id=uuid4())

    def test_empty_ledger_waits_for_g1_until_the_gate_opens(self):
        # Base réelle depuis l'ADR 0005 : tables du registre présentes, porte fermée, aucune émission.
        listing = self.client.get(PREFIX + "/sites/100/forecasts").json()
        self.assertEqual((listing["status"], listing["gate"], listing["items"]), ("awaiting_g1", "G1", []))
        self.assertEqual(self.client.get(PREFIX + "/validation/metrics").json()["gate"], "G1")
        self.assertEqual(self.client.get(PREFIX + "/reports/export", params={
            "site_id": "100", "type": "forecasts"}).status_code, 409)
        engine = self.client.get(PREFIX + "/engine").json()["forecasting"]
        self.assertEqual((engine["ledger"], engine["enabled"], engine["forecasts"]), ("awaiting_g1", False, None))

        with tempfile.TemporaryDirectory() as folder:
            registry = Path(folder) / "sources.yaml"
            registry.write_text(json.dumps({"forecasting": {"enabled": True}}), encoding="utf-8")
            with patch.dict(os.environ, {"FLUXIVANCE_REGISTRY": str(registry)}):
                opened = self.client.get(PREFIX + "/sites/100/forecasts").json()
                engine = self.client.get(PREFIX + "/engine").json()["forecasting"]
        self.assertEqual((opened["status"], opened["gate"], opened["items"]), ("ok", None, []))
        self.assertEqual((engine["ledger"], engine["forecasts"]), ("open", 0))

    def test_forecast_proof_metrics_and_exports(self):
        self.observe(ORIGIN, ORIGIN + MIN, 32)
        verified = self.emit(1)
        pending = self.emit(3)
        target = ORIGIN + HOUR
        self.observe(target, target + 2 * MIN, 35)
        reconcile(self.writer, verified, target + 3 * MIN)

        listing = self.client.get(PREFIX + "/sites/100/forecasts", params={"metric": "patients_waiting"}).json()
        self.assertEqual(listing["status"], "ok")
        self.assertIsNone(listing["gate"])
        states = {item["horizon_h"]: item["evaluation_status"] for item in listing["items"]}
        self.assertEqual(states, {1: "verified", 3: "pending"})
        due = self.client.get(PREFIX + "/sites/100/forecasts", params={"horizon": 1, "due": "true"}).json()["items"]
        self.assertEqual([(i["actual"], i["error"]) for i in due], [(35, -3)])

        proof = self.client.get(PREFIX + f"/forecasts/{verified}/proof").json()
        self.assertEqual(proof["forecast"]["point"], 32)
        self.assertTrue(all(proof["checks"][k] for k in ("cutoff_before_generation", "generated_before_target",
                                                          "inputs_known_at_cutoff", "feature_hash_matches",
                                                          "observation_published_after_generation",
                                                          "error_recomputed")))
        self.assertIsNone(proof["checks"]["interval_recomputed"])
        self.assertEqual(proof["evaluations"][0]["status"], "verified")
        self.assertEqual(proof["attribution"], "Attribution de test synthétique")
        self.assertEqual(len(proof["inputs"]), 1)
        self.assertTrue(proof["forecast"]["generated_at"].endswith("Z"))
        self.assertTrue(proof["model"]["created_at"].endswith("Z"))
        self.assertTrue(proof["features"]["latest_known_at"].endswith("Z"))
        self.assertEqual(self.client.get(PREFIX + f"/forecasts/{pending}/proof").json()["evaluations"], [])
        self.assertEqual(self.client.get(PREFIX + f"/forecasts/{uuid4()}/proof").status_code, 404)

        metrics = self.client.get(PREFIX + "/validation/metrics", params={"site": "100"}).json()["items"]
        one = next(m for m in metrics if m["horizon_h"] == 1)
        self.assertEqual((one["n"], one["mae"], one["bias"], one["baseline_mae"], one["skill"]), (1, 3, -3, 3, 0))
        three = next(m for m in metrics if m["horizon_h"] == 3)
        self.assertEqual((three["eligible"], three["pending"], three["mae"]), (1, 1, None))

        rows = list(csv.DictReader(io.StringIO(self.client.get(PREFIX + "/reports/export", params={
            "site_id": "100", "type": "forecasts"}).text)))
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["generated_at"].endswith("Z") for r in rows))
        evaluation = list(csv.DictReader(io.StringIO(self.client.get(PREFIX + "/reports/export", params={
            "site_id": "100", "type": "evaluation"}).text)))
        self.assertEqual([(r["status"], r["actual"], r["error"]) for r in evaluation], [("verified", "35.0", "-3.0")])

    def test_worker_cycle_is_idempotent_and_never_targets_the_past(self):
        for lag in range(169):
            self.observe(ORIGIN - lag * HOUR, ORIGIN - lag * HOUR + MIN, 20 + lag % 24)
        now = ORIGIN + 5 * MIN
        report = emit_cycle(self.writer, source=SOURCE, sites=["100"], now=now,
                            models=["persistence-v1", "daily-naive-v1"], horizons=[1, 3, 6],
                            metrics=["patients_waiting"])
        self.assertEqual((report["issued"], report["abstained"], report["existing"]), (6, 0, 0))
        again = emit_cycle(self.writer, source=SOURCE, sites=["100"], now=now + MIN,
                           models=["persistence-v1", "daily-naive-v1"], horizons=[1, 3, 6],
                           metrics=["patients_waiting"])
        self.assertEqual((again["issued"], again["existing"]), (0, 6))
        late = emit_cycle(self.writer, source=SOURCE, sites=["100"], now=ORIGIN + 90 * MIN,
                          models=["persistence-v1"], horizons=[1], metrics=["patients_waiting"])
        self.assertEqual(late["target_passed"], 1)
        daily = self.writer.execute("""SELECT point FROM forecast WHERE model_version='daily-naive-v1'
                                       AND horizon_h=3""").fetchone()[0]
        self.assertEqual(daily, 20 + 21 % 24)
        target = ORIGIN + HOUR
        self.observe(target, target + 2 * MIN, 30)
        checked = reconcile_cycle(self.writer, source=SOURCE, now=target + 3 * MIN)
        self.assertEqual((checked["checked"], checked.get("verified")), (2, 2))
        listing = self.client.get(PREFIX + "/sites/100/forecasts", params={"horizon": 1}).json()["items"]
        self.assertTrue(all(i["evaluation_status"] == "verified" for i in listing))
        self.assertTrue(math.isclose(listing[0]["actual"], 30))


if __name__ == "__main__":
    unittest.main()
