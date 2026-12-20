"""Contrat de /engine : état du moteur lu dans la base et les manifestes, sans valeur estimée."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

if sys.version_info < (3, 12):
    raise unittest.SkipTest("L'API utilise l'environnement Python 3.12.")

import psycopg
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from apps.api import engine
from apps.api.db import SOURCE, connection
from apps.api.main import app

ROOT = Path(__file__).resolve().parents[1]
PATH = "/api/v1/engine"


class EngineOfflineTests(unittest.TestCase):
    def test_models_declare_missing_weights_and_hardware_parsing(self):
        with tempfile.TemporaryDirectory() as empty, patch.dict(os.environ, {"FLUXIVANCE_CHECKPOINT_ROOT": empty}):
            models = {m["id"]: m for m in engine._models(gate_open=False)}
        self.assertEqual(models["persistence-v1"]["state"], "awaiting_g1")
        self.assertEqual(models["lightgbm"]["state"], "awaiting_g1")
        self.assertRegex(models["lightgbm"]["package"], r"^lightgbm \d+\.\d+")
        opened = {m["id"]: m["state"] for m in engine._models(gate_open=True)}
        self.assertEqual((opened["daily-naive-v2"], opened["lightgbm"]), ("ready", "weights_absent"))
        loaded = {m["id"]: m["state"] for m in engine._models(gate_open=True, registered={"lightgbm"})}
        self.assertEqual(loaded["lightgbm"], "ready")
        self.assertEqual(models["chronos2"]["state"], "weights_absent")
        self.assertEqual(models["timesfm25"]["state"], "weights_absent")
        self.assertEqual(models["chronos2-lora"]["state"], "awaiting_corpus")
        self.assertEqual(models["chronos2"]["license"], "Apache-2.0")
        with tempfile.TemporaryDirectory() as folder:
            audit = Path(folder) / "environnement.json"
            audit.write_text(json.dumps({"gpu": {"stdout": "name, driver_version, memory.total [MiB]\r\n"
                                                           "Carte synthétique, 1.0, 4096 MiB"}}), encoding="utf-8")
            (Path(folder) / "cuda.json").write_text(json.dumps({"status": "PASS",
                                                                 "finished_at": "2026-01-01T00:00:00+00:00"}))
            with patch.dict(os.environ, {"FLUXIVANCE_HARDWARE_AUDIT": str(audit)}):
                hardware = engine._hardware()
            with patch.dict(os.environ, {"FLUXIVANCE_HARDWARE_AUDIT": str(Path(folder) / "absent.json")}):
                self.assertIsNone(engine._hardware())
        self.assertEqual((hardware["gpu"], hardware["vram_mib"], hardware["cuda_test"]),
                         ("Carte synthétique", 4096, "PASS"))


@unittest.skipUnless(os.environ.get("PGDATABASE") == "fluxivance_synthetic",
                     "Définir PGDATABASE=fluxivance_synthetic pour les tests de lecture PostgreSQL.")
class EngineApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.getenv("PGHOST") not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("La base synthétique doit être locale.")
        cls.db = psycopg.connect(autocommit=True, row_factory=dict_row)
        cls.addClassCleanup(cls.db.close)
        assert cls.db.execute("SELECT current_database() AS db").fetchone()["db"] == "fluxivance_synthetic"
        schema = sql.Identifier("synthetic_engine_" + uuid4().hex)
        cls.db.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        cls.addClassCleanup(cls.db.execute, sql.SQL("DROP SCHEMA {} CASCADE").format(schema))
        cls.db.execute(sql.SQL("SET search_path TO {}").format(schema))
        with patch.dict(os.environ, {"PGOPTIONS": "-csearch_path=" + schema.as_string(cls.db)}):
            command.upgrade(Config(str(ROOT / "alembic.ini")), "0003_contrat_requis")
        cls.db.execute("INSERT INTO territory VALUES ('synthetic','America/Toronto')")
        cls.db.execute("INSERT INTO source VALUES (%s,'https://synthetic.invalid','synthetic')", (SOURCE,))
        cls.db.execute("INSERT INTO site VALUES (%s,'100','synthetic','Site synthétique',45,-70)", (SOURCE,))
        cls.db.execute("INSERT INTO source_contract VALUES ('synthetic',%s,%s)",
                       (SOURCE, Jsonb({"attribution": "Attribution de test synthétique"})))
        cls.client = TestClient(app)

    def setUp(self):
        # Porte fermée, quel que soit l'état du registre du dépôt.
        self.enterContext(patch.dict(os.environ, {"FLUXIVANCE_REGISTRY": os.devnull}))
        self.db.execute("BEGIN")
        self.addCleanup(self.db.execute, "ROLLBACK")
        app.dependency_overrides[connection] = lambda: self.db
        self.addCleanup(app.dependency_overrides.pop, connection)

    def test_empty_archive_then_one_collection(self):
        body = self.client.get(PATH).json()
        self.assertEqual(body["collector"]["status"], "no_data")
        self.assertEqual((body["archive"]["observations"], body["archive"]["min_hours_7d"]), (0, 0))
        self.assertEqual(body["forecasting"]["ledger"], "awaiting_g1")
        self.assertIsNone(body["forecasting"]["forecasts"])
        self.assertEqual(body["agent"]["write_tools"], 0)
        self.assertIn("get_latest", body["agent"]["tools"])
        self.assertEqual({m["family"] for m in body["models"]}, {"baseline", "classical", "deep"})

        rid = self.db.execute("""INSERT INTO raw_snapshot(source_id,fetched_at,http_status,sha256,uri,schema_version,
               provider_fetched_at,provider_stale,stale_at_fetch,contract_sha256)
               VALUES (%s,clock_timestamp(),200,%s,'synthetic','1.0',clock_timestamp(),false,false,'synthetic')
               RETURNING id""", (SOURCE, "c" * 64)).fetchone()["id"]
        self.db.execute("""INSERT INTO ed_observation(source_id,site_id,observed_at,known_at,raw_id,revision,
              measure_sha256,quality_flags,patients_waiting)
              VALUES (%s,'100',date_trunc('hour', clock_timestamp()),clock_timestamp(),%s,1,%s,
                      ARRAY['synthetic'],7)""", (SOURCE, rid, "c" * 64))
        for status in ("ok", "failed"):
            self.db.execute("""INSERT INTO job_run(source_id,status,finished_at,next_attempt_at)
                               VALUES (%s,%s,clock_timestamp(),clock_timestamp())""", (SOURCE, status))
        body = self.client.get(PATH).json()
        self.assertEqual((body["archive"]["observations"], body["archive"]["raw_snapshots"]), (1, 1))
        self.assertEqual(body["archive"]["min_hours_7d"], 1)
        self.assertEqual((body["collector"]["runs_24h"], body["collector"]["failed_24h"]), (2, 1))
        self.assertEqual(body["collector"]["status"], "failing")
        self.assertTrue(body["collector"]["next_expected_at"].endswith("Z"))


if __name__ == "__main__":
    unittest.main()
