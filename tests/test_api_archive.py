"""Contrats HTTP, avec fixtures synthétiques dans une base PostgreSQL isolée."""
import csv
import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

if sys.version_info < (3, 12):
    raise unittest.SkipTest("L’API utilise l’environnement Python 3.12.")

import psycopg
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from apps.api.db import SOURCE, connection
from apps.api.main import app


ROOT = Path(__file__).resolve().parents[1]
PREFIX = "/api/v1"


class ApiOfflineTests(unittest.TestCase):
    def test_sources_gates_proof_and_database_failure(self):
        client = TestClient(app)
        sources = client.get(PREFIX+"/sources").json()["items"]
        self.assertEqual([s["id"] for s in sources if s["enabled"]], [SOURCE])
        with client, patch("apps.api.db.ConnectionPool.getconn",
                           side_effect=psycopg.OperationalError("masquer ce détail")):
            for suffix in ("/health", "/territories", "/sites", "/sites/51218394/latest",
                           "/forecasts/"+str(uuid4())+"/proof", "/validation/metrics"):
                resp = client.get(PREFIX+suffix)
                self.assertEqual(resp.status_code, 503)
                self.assertEqual(resp.json()["detail"]["status"], "database_unavailable")
                self.assertNotIn("masquer", resp.text)


@unittest.skipUnless(os.environ.get("PGDATABASE") == "fluxivance_synthetic",
                     "Définir PGDATABASE=fluxivance_synthetic pour les tests de lecture PostgreSQL.")
class SyntheticArchiveApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.getenv("PGHOST") not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("La base synthétique doit être locale.")
        cls.db = psycopg.connect(autocommit=True, row_factory=dict_row)
        cls.addClassCleanup(cls.db.close)
        assert cls.db.execute("SELECT current_database() AS db").fetchone()["db"] == "fluxivance_synthetic"
        schema = sql.Identifier("synthetic_api_" + uuid4().hex)
        cls.db.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        cls.addClassCleanup(cls.db.execute, sql.SQL("DROP SCHEMA {} CASCADE").format(schema))
        cls.db.execute(sql.SQL("SET search_path TO {}").format(schema))
        # Même révision que la base réelle pendant G1 : le registre prospectif est absent.
        with patch.dict(os.environ, {"PGOPTIONS": "-csearch_path="+schema.as_string(cls.db)}):
            command.upgrade(Config(str(ROOT/"alembic.ini")), "0003_contrat_requis")
        cls.db.execute("INSERT INTO territory VALUES ('synthetic','America/Toronto')")
        cls.db.execute("INSERT INTO source VALUES (%s,'https://synthetic.invalid','synthetic')", (SOURCE,))
        cls.db.execute("INSERT INTO site VALUES (%s,'100','synthetic','Site synthétique',45,-70)", (SOURCE,))
        cls.db.execute("INSERT INTO source_contract VALUES ('synthetic',%s,%s)",
                       (SOURCE, Jsonb({"attribution": "Attribution de test synthétique"})))
        cls.client = TestClient(app)

    def setUp(self):
        self.db.execute("BEGIN")
        self.addCleanup(self.db.execute, "ROLLBACK")
        app.dependency_overrides[connection] = lambda: self.db
        self.addCleanup(app.dependency_overrides.pop, connection)

    def revision(self, stamp, revision, waiting, occupancy=125):
        sha = ("a" if revision == 1 else "b")*64
        rid = self.db.execute("""INSERT INTO raw_snapshot(source_id,fetched_at,http_status,sha256,uri,
               schema_version,provider_fetched_at,provider_stale,stale_at_fetch,contract_sha256)
               VALUES (%s,clock_timestamp(),200,%s,'synthetic','1.0',%s,false,false,'synthetic') RETURNING id""",
               (SOURCE,sha,stamp)).fetchone()["id"]
        self.db.execute("""INSERT INTO ed_observation(source_id,site_id,observed_at,known_at,raw_id,revision,
              measure_sha256,quality_flags,patients_waiting,occupancy_pct)
              VALUES (%s,'100',%s,clock_timestamp(),%s,%s,%s,ARRAY['synthetic'],%s,%s)""",
              (SOURCE,stamp,rid,revision,sha,waiting,occupancy))
        self.db.execute("""INSERT INTO job_run(source_id,status,finished_at,raw_id,next_attempt_at)
                           VALUES (%s,'ok',clock_timestamp(),%s,clock_timestamp())""", (SOURCE,rid))

    def test_no_data_unknown_site_and_gates(self):
        self.assertEqual(self.client.get(PREFIX+"/health").json()["status"], "no_data")
        self.assertEqual(self.client.get(PREFIX+"/sites/100/latest").json()["detail"]["status"], "no_observation")
        self.assertEqual(self.client.get(PREFIX+"/sites/999/history").status_code,404)
        self.assertEqual(self.client.get(PREFIX+"/sites/100/forecasts").json()["items"], [])
        self.assertEqual(self.client.get(PREFIX+"/sites/100/forecasts").json()["status"], "awaiting_g1")
        self.assertEqual(self.client.get(PREFIX+"/validation/metrics").json()["gate"], "G1")
        self.assertEqual(self.client.get(PREFIX+"/forecasts/"+str(uuid4())+"/proof").status_code, 404)
        self.assertEqual(self.client.get(PREFIX+"/reports/export", params={
            "site_id": "100", "type": "forecasts"}).status_code, 409)
        self.assertEqual(self.client.get(PREFIX+"/sites?territory=synthetic").json()["items"][0]["id"], "100")
        self.assertEqual(self.client.get(PREFIX+"/territories").json()["items"][0]["timezone"], "America/Toronto")

    def test_collection_slots_and_archive_coverage(self):
        for status, rows in (("ok", 3), ("ok", 0), ("failed", None), ("running", None)):
            self.db.execute("""INSERT INTO job_run(source_id,status,rows,finished_at,next_attempt_at)
                               VALUES (%s,%s,%s,clock_timestamp(),clock_timestamp())""", (SOURCE, status, rows))
        body = self.client.get(PREFIX+"/health/collections").json()
        totals = {k: sum(i[k] for i in body["items"]) for k in ("runs", "new", "unchanged", "failed")}
        self.assertEqual(totals, {"runs": 4, "new": 1, "unchanged": 1, "failed": 1})
        self.assertEqual(body["slot_minutes"], 15)
        self.assertTrue(all(i["slot"].endswith("Z") and i["slot"][14:16] in ("00", "15", "30", "45")
                            for i in body["items"]))
        self.assertNotIn("error_code", body["items"][0])
        self.assertEqual(self.client.get(PREFIX+"/health/collections", params={"hours": 100}).status_code, 422)
        empty = self.client.get(PREFIX+"/archive/coverage", params={"territory": "synthetic"}).json()["items"]
        self.assertEqual((empty[0]["observations"], empty[0]["first_observed_at"]), (0, None))
        self.revision("2026-01-01T00:50:00Z", 1, 4)
        self.revision("2026-01-01T00:50:00Z", 2, 5)
        self.revision("2026-01-01T02:50:00Z", 1, 6)
        row = self.client.get(PREFIX+"/archive/coverage", params={"territory": "synthetic"}).json()["items"][0]
        self.assertEqual((row["site_id"], row["observations"], row["revisions"]), ("100", 2, 1))
        self.assertEqual((row["first_observed_at"], row["last_observed_at"]),
                         ("2026-01-01T00:50:00Z", "2026-01-01T02:50:00Z"))

    def test_revisions_stable_pagination_timezone_and_export(self):
        a,b = "2026-01-01T00:50:00Z","2026-01-01T01:50:00Z"
        self.revision(a,1,0)
        self.revision(a,2,5)
        self.revision(b,1,None)
        path = PREFIX+"/sites/100/history"
        first = self.client.get(path, params={"from":"2025-12-31T19:50:00-05:00","limit":1}).json()
        self.assertEqual(first["items"][0]["value"], 5)
        self.assertEqual(first["items"][0]["revision"], 2)
        self.assertTrue(first["items"][0]["observed_at"].endswith("Z"))
        self.revision(b,2,0)
        second = self.client.get(path, params={"cursor":first["next_cursor"]}).json()
        self.assertIsNone(second["next_cursor"])
        self.assertIsNone(second["items"][0]["value"])
        self.assertEqual(self.client.get(path, params={"cursor":first["next_cursor"],"metric":"occupancy_pct"}).status_code,422)
        self.assertEqual(self.client.get(path, params={"cursor":"???bad"}).status_code,422)
        self.assertEqual(self.client.get(path, params={"from":"2026-01-01T00:00:00"}).status_code,422)
        self.assertEqual(self.client.get(path, params={"from":b,"to":a}).status_code,422)
        self.assertEqual(self.client.get(path, params={"metric":"unknown"}).status_code,422)
        self.assertEqual(self.client.get(path, params={"limit":10001}).status_code,422)
        latest = self.client.get(PREFIX+"/sites/100/latest").json()
        self.assertEqual(latest["values"]["patients_waiting"], 0)
        self.assertIsNone(latest["values"]["patients_present"])
        self.assertEqual(latest["values"]["occupancy_pct"], 125)
        self.assertEqual(latest["attribution"], "Attribution de test synthétique")
        self.assertTrue(latest["stale"])
        archive_csv = self.client.get(PREFIX+"/reports/export", params={
            "site_id":"100","type":"observations","from":a,"to":b,"metric":"patients_waiting"})
        result = list(csv.DictReader(io.StringIO(archive_csv.text)))
        self.assertEqual([(r["value"],r["revision"]) for r in result],[("5","2")])
        self.assertEqual(result[0]["raw_sha256"],"b"*64)
