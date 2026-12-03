"""Tests synthétiques de la collecte. Tout trafic HTTP passe par MockTransport."""
import asyncio
import gzip
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import chdir, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

if sys.version_info < (3, 12):
    raise unittest.SkipTest("Le collecteur et ses tests demandent le venv Python 3.12.")

import httpx
import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql

from services.collectors import hospital, worker


ROOT = Path(__file__).resolve().parents[1]
SITES = ["51218394", "51224541", "51221364"]
URL = "https://synthetic.invalid/urgences"


def synthetic_batch(observed_at):
    return {
        "schemaVersion": "1.0", "msssUpdatedAt": observed_at.isoformat(),
        "source": {"licenseUrl": "https://creativecommons.org/licenses/by/4.0/"},
        "attribution": {"url": "https://patient.quebec"},
        "dataUpdatedAt": observed_at.isoformat(), "stale": False, "count": len(SITES),
        "hospitals": [
            {"id": site, "name": f"Site synthétique {i}", "lat": 45, "lng": -71,
             "emergency": {
                 "patientsTotal": 12, "patientsWaitingForPhysician": 0,
                 "functionalStretchers": 4, "occupiedStretchers": 5, "occupancyPct": 125,
                 "patientsOver24h": None, "patientsOver48h": 0,
                 "avgStayStretcherHours": 2.5, "avgStayAmbulatoryHours": None,
             }}
            for i, site in enumerate(SITES, 1)
        ],
    }


def encode(payload):
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


@contextmanager
def synthetic_client(handler):
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        yield client
    finally:
        asyncio.run(client.aclose())


class SyntheticContractTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.payload = synthetic_batch(self.now)

    def parse(self, payload=None, fetched_at=None):
        return hospital.parse_batch(encode(self.payload if payload is None else payload),
                                    SITES, fetched_at or self.now)

    def test_three_configured_sites_and_extra_site(self):
        self.payload["hospitals"].append({"id": "synthetic-unselected"})
        self.payload["count"] += 1
        batch, sites, stale = self.parse()
        self.assertEqual(batch.count, 4)
        self.assertEqual([s.id for s in sites], SITES)
        self.assertFalse(stale)
        reading = sites[0].emergency
        self.assertEqual(reading.patients_waiting, 0)
        self.assertIsNone(reading.over24h)
        self.assertEqual(reading.occupancy_pct, 125)
        self.assertIn("missing_over24h", reading.flags())
        self.assertNotIn("missing_patients_waiting", reading.flags())
        self.assertNotIn("occupancy_mismatch", reading.flags())

    def test_missing_or_duplicate_site_and_schema_drift(self):
        for failure in ("missing", "duplicate", "count", "schema", "field", "license", "attribution"):
            with self.subTest(failure=failure):
                payload = synthetic_batch(self.now)
                if failure == "missing":
                    payload["hospitals"].pop()
                    payload["count"] -= 1
                elif failure == "duplicate":
                    payload["hospitals"][1]["id"] = SITES[0]
                elif failure == "count":
                    payload["count"] += 1
                elif failure == "schema":
                    payload["schemaVersion"] = "2.0"
                elif failure == "license":
                    payload["source"]["licenseUrl"] = "https://synthetic.invalid/unknown-license"
                elif failure == "attribution":
                    del payload["attribution"]
                else:
                    del payload["hospitals"][1]["emergency"]["patientsTotal"]
                with self.assertRaises(hospital.InvalidBatch):
                    self.parse(payload)

    def test_freshness_boundary_and_future_provider_timestamps(self):
        self.assertFalse(self.parse(fetched_at=self.now + timedelta(minutes=120))[2])
        self.assertTrue(self.parse(fetched_at=self.now + timedelta(minutes=120, seconds=1))[2])
        self.payload["stale"] = True
        self.assertTrue(self.parse()[2])
        for key in ("msssUpdatedAt", "dataUpdatedAt"):
            with self.subTest(field=key):
                payload = synthetic_batch(self.now)
                payload[key] = (self.now + timedelta(seconds=1)).isoformat()
                with self.assertRaisesRegex(hospital.InvalidBatch, "future_provider_time"):
                    self.parse(payload)

    def test_zero_denominator_and_inconsistent_measurements(self):
        fields = self.payload["hospitals"][0]["emergency"]
        fields.update(functionalStretchers=0, occupancyPct=None, patientsWaitingForPhysician=13)
        _, sites, _ = self.parse()
        self.assertIsNone(sites[0].emergency.occupancy_pct)
        self.assertTrue({"missing_occupancy_pct", "zero_denominator", "waiting_exceeds_present"}
                        <= set(sites[0].emergency.flags()))
        fields.update(functionalStretchers=4, occupancyPct=110)
        self.assertIn("occupancy_mismatch", self.parse()[1][0].emergency.flags())
        for value in (-1, True, "1"):
            with self.subTest(value=value):
                fields["patientsTotal"] = value
                with self.assertRaises(hospital.InvalidBatch):
                    self.parse()

    def test_gzip_roundtrip_content_addressing_and_corruption(self):
        with tempfile.TemporaryDirectory() as scratch:
            body = encode(self.payload)
            folder = Path(scratch)
            digest, path = hospital.archive_body(body, folder)
            self.assertEqual(digest, hashlib.sha256(body).hexdigest())
            self.assertEqual(gzip.decompress(path.read_bytes()), body)
            self.assertEqual(hospital.archive_body(body, folder), (digest, path))
            path.write_bytes(gzip.compress(b"synthetic-corruption", mtime=0))
            with self.assertRaisesRegex(OSError, "archive_hash_mismatch"):
                hospital.archive_body(body, folder)

    def test_fetch_refuses_insecure_redirect_html_and_oversized_body(self):
        for response, error in (
            (httpx.Response(302, headers={"location": "https://synthetic.invalid/moved"}), httpx.HTTPStatusError),
            (httpx.Response(200, headers={"content-type": "text/html"}, text="synthetic"), hospital.InvalidBatch),
            (httpx.Response(200, headers={"content-type": "application/json"},
                            content=b"x" * (worker.MAX_SIZE + 1)), hospital.InvalidBatch),
        ):
            with self.subTest(status=response.status_code, error=error.__name__):
                handler = Mock(return_value=response)
                with synthetic_client(handler) as client:
                    with self.assertRaisesRegex(hospital.InvalidBatch, "https_required"):
                        worker.fetch(client, "http://synthetic.invalid")
                    handler.assert_not_called()
                    with self.assertRaises(error):
                        worker.fetch(client, URL)
                handler.assert_called_once()

    def test_second_scheduler_process_skips_and_lock_is_released(self):
        with tempfile.TemporaryDirectory() as scratch, chdir(scratch):
            Path("data/local").mkdir(parents=True)
            # Si le verrou échoue, ce planificateur simulé empêche tout polling réel.
            program = ("from unittest.mock import patch\n"
                       "from services.collectors import worker\n"
                       "with patch.object(worker, 'BlockingScheduler') as scheduler:\n"
                       "    assert worker.main() == 0\n"
                       "    scheduler.assert_not_called()\n")
            with worker.worker_lock() as acquired:
                self.assertTrue(acquired)
                proc = subprocess.run([sys.executable, "-c", program], cwd=scratch,
                                      env={**os.environ, "PYTHONPATH": str(ROOT)},
                                      capture_output=True, text=True, timeout=15)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertFalse(Path("data/local/worker.pid").exists())
            with worker.worker_lock() as acquired:
                self.assertTrue(acquired)

    def test_download_deadline_cancels_slow_async_transport(self):
        async def delayed(_request):
            await asyncio.sleep(2)
            return httpx.Response(200, json=self.payload)

        deadline = asyncio.timeout
        with synthetic_client(delayed) as client:
            with patch.object(worker.asyncio, "timeout", side_effect=lambda _: deadline(0.01)) as timer:
                with self.assertRaises(httpx.ReadTimeout):
                    worker.fetch(client, URL)
                timer.assert_called_once_with(15)


@unittest.skipUnless(os.environ.get("PGDATABASE") == "fluxivance_synthetic",
                     "Définir PGDATABASE=fluxivance_synthetic sur une instance PostgreSQL locale de test.")
class SyntheticPostgresTests(unittest.TestCase):
    def setUp(self):
        if os.environ.get("PGHOST") not in {"127.0.0.1", "::1", "localhost"}:
            self.fail("Un PGHOST loopback explicite est requis pour ces tests.")
        self.db = psycopg.connect(autocommit=True)
        self.addCleanup(self.db.close)
        self.assertEqual(self.db.execute("SELECT current_database()").fetchone()[0], "fluxivance_synthetic")
        self.schema = sql.Identifier("synthetic_" + uuid4().hex)
        self.db.execute(sql.SQL("CREATE SCHEMA {}").format(self.schema))
        self.addCleanup(self.db.execute, sql.SQL("DROP SCHEMA {} CASCADE").format(self.schema))
        self.db.execute(sql.SQL("SET search_path TO {}").format(self.schema))
        # La migration ouvre sa propre connexion. PGOPTIONS cible le même schéma
        # privé pour cette connexion seulement, y compris la table alembic_version.
        with patch.dict(os.environ, {"PGOPTIONS": "-csearch_path=" + self.schema.as_string(self.db)}):
            command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
        self.db.execute("INSERT INTO territory VALUES ('synthetic', 'America/Toronto')")
        self.db.execute("INSERT INTO source VALUES (%s,%s,'synthetic')", (worker.SOURCE, URL))
        self.registry = {"territory": "synthetic", "timezone": "America/Toronto", "site_ids": list(SITES),
                         "sources": [{"id": worker.SOURCE, "url": URL, "qualified_url": URL, "enabled": True,
                                      "qualification_status": "qualified"}]}
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.archive = Path(scratch.name)
        self.payload = synthetic_batch(datetime.now(timezone.utc) - timedelta(minutes=1))

    def poll(self, response, expected_requests=1):
        handler = Mock(side_effect=[response])
        with synthetic_client(handler) as client:
            result = worker.collect(self.db, client, self.registry, self.archive)
        self.assertEqual(handler.call_count, expected_requests)
        if expected_requests:
            self.assertEqual(str(handler.call_args.args[0].url), URL)
        return result

    def due(self):
        self.db.execute("UPDATE job_run SET next_attempt_at=clock_timestamp()-interval '1 second'")

    def test_snapshots_and_revisions_a_a_b_a(self):
        original = encode(self.payload)
        self.payload["hospitals"][0]["emergency"]["patientsWaitingForPhysician"] = 1
        corrected = encode(self.payload)
        for body in (original, original, corrected, original):
            self.due()
            response = httpx.Response(200, content=body, headers={"content-type": "application/json"})
            self.assertEqual(self.poll(response), "ok")
        runs = self.db.execute("SELECT rows FROM job_run ORDER BY id").fetchall()
        self.assertEqual(runs, [(3,), (0,), (1,), (1,)])
        history = self.db.execute("""
            SELECT o.revision,o.patients_waiting,o.over24h,o.occupancy_pct,o.known_at=s.fetched_at,
                   o.observed_at<=o.known_at,s.sha256,s.uri
            FROM ed_observation o JOIN raw_snapshot s ON s.id=o.raw_id
            WHERE o.site_id=%s ORDER BY revision""", (SITES[0],)).fetchall()
        self.assertEqual([row[:6] for row in history],
                         [(1, 0, None, 125, True, True), (2, 1, None, 125, True, True),
                          (3, 0, None, 125, True, True)])
        for row, body in zip(history, (original, corrected, original), strict=True):
            self.assertEqual(row[6], hashlib.sha256(body).hexdigest())
            self.assertEqual(gzip.decompress(Path(row[7]).read_bytes()), body)
        self.assertEqual(self.db.execute("SELECT count(*) FROM raw_snapshot").fetchone()[0], 4)
        self.assertEqual(self.db.execute("SELECT count(*) FROM ed_observation").fetchone()[0], 5)
        self.assertEqual(len(list(self.archive.rglob("*.json.gz"))), 2)

    def test_advisory_lock_and_disabled_source_prevent_http(self):
        with psycopg.connect(autocommit=True) as holder:
            holder.execute("SELECT pg_advisory_lock(hashtext(%s))", (worker.SOURCE,))
            self.assertEqual(self.poll(None, 0), "busy")
        self.registry["sources"][0]["enabled"] = False
        self.assertEqual(self.poll(None, 0), "disabled")
        self.registry["sources"][0].update(enabled=True, url="https://other.synthetic.invalid/")
        self.assertEqual(self.poll(None, 0), "unqualified_url")
        self.assertEqual(self.db.execute("SELECT count(*) FROM job_run").fetchone()[0], 0)

    def test_new_snapshot_must_reference_its_qualification(self):
        self.assertEqual(self.poll(httpx.Response(200, json=self.payload)), "ok")
        with self.assertRaises(psycopg.errors.CheckViolation) as failure:
            self.db.execute("""
                INSERT INTO raw_snapshot (source_id, fetched_at, http_status, sha256, uri, schema_version,
                                          provider_fetched_at, provider_stale, stale_at_fetch)
                SELECT source_id, fetched_at + interval '1 second', http_status, sha256, uri,
                       schema_version, provider_fetched_at, provider_stale, stale_at_fetch
                FROM raw_snapshot
            """)
        self.assertEqual(failure.exception.diag.constraint_name, "raw_snapshot_contract_required")
        self.assertEqual(self.db.execute("SELECT count(*) FROM raw_snapshot").fetchone()[0], 1)

    def test_site_selection_is_frozen_per_capture(self):
        fourth = "synthetic-4"
        self.payload["hospitals"].append(dict(self.payload["hospitals"][0], id=fourth))
        self.payload["count"] += 1
        self.assertEqual(self.poll(httpx.Response(200, json=self.payload)), "ok")
        self.registry["site_ids"].append(fourth)
        self.due()
        self.assertEqual(self.poll(httpx.Response(200, json=self.payload)), "ok")
        captures = self.db.execute("""
            SELECT c.registry_entry, c.sha256, r.fetched_at FROM raw_snapshot r
            JOIN source_contract c ON c.sha256=r.contract_sha256 ORDER BY r.id
        """).fetchall()
        self.assertEqual(len(captures), 2)
        for (entry, sha, fetched), expected in zip(captures, [SITES, SITES + [fourth]], strict=True):
            scope = hospital.collection_scope(entry["collection_scope"])
            self.assertEqual(hospital.contract_hash(entry), sha)
            self.assertEqual(scope["site_ids"], expected)
            sites = hospital.parse_batch(encode(self.payload), scope["site_ids"], fetched)[1]
            self.assertEqual([site.id for site in sites], expected)
        self.assertEqual(self.db.execute("SELECT rows FROM job_run ORDER BY id").fetchall(), [(3,), (1,)])

    def test_429_retry_after_is_honoured_and_retry_budget_bounded(self):
        minimum_retry = datetime.now(timezone.utc) + timedelta(minutes=30)
        self.assertEqual(self.poll(httpx.Response(429, headers={"Retry-After": "1800"})), "retry")
        next_at, code = self.db.execute("SELECT next_attempt_at,http_status FROM job_run").fetchone()
        self.assertGreaterEqual(next_at, minimum_retry)
        self.assertEqual(code, 429)
        self.assertEqual(self.poll(None, 0), "cached")
        self.due()
        self.assertEqual(self.poll(httpx.Response(503)), "failed")
        self.assertEqual(self.poll(None, 0), "cached")
        self.due()
        self.assertEqual(self.poll(httpx.Response(500)), "retry")
        self.assertEqual(self.db.execute("SELECT count(*) FROM raw_snapshot").fetchone()[0], 0)

    def test_timeout_then_forbidden_suspends_access(self):
        self.assertEqual(self.poll(httpx.ReadTimeout("timeout synthétique")), "retry")
        self.due()
        self.assertEqual(self.poll(httpx.Response(403)), "suspended")
        self.assertEqual(self.poll(None, 0), "suspended")
        self.assertTrue(self.db.execute("SELECT next_attempt_at='infinity'::timestamptz "
                                        "FROM job_run ORDER BY id DESC LIMIT 1").fetchone()[0])

    def test_invalid_batch_quarantined_stale_batch_preserved(self):
        invalid = dict(self.payload, schemaVersion="synthetic-unknown")
        self.assertEqual(self.poll(httpx.Response(200, json=invalid)), "failed")
        self.assertEqual(self.db.execute("SELECT count(*) FROM ed_observation").fetchone()[0], 0)
        blobs = list((self.archive / "quarantine").rglob("*.json.gz"))
        self.assertEqual(len(blobs), 1)
        self.assertEqual(json.loads(gzip.decompress(blobs[0].read_bytes())), invalid)
        self.due()
        self.payload["stale"] = True
        self.assertEqual(self.poll(httpx.Response(200, json=self.payload)), "stale")
        self.assertEqual(self.db.execute("SELECT provider_stale,stale_at_fetch FROM raw_snapshot").fetchone(),
                         (True, True))
        self.assertEqual(self.db.execute("SELECT count(*) FROM ed_observation").fetchone()[0], 3)

    def test_invalid_representation_preserves_http_200_in_job(self):
        response = httpx.Response(200, text="<html>synthetic</html>",
                                  headers={"content-type": "text/html; charset=utf-8"})
        self.assertEqual(self.poll(response), "failed")
        job = self.db.execute("SELECT http_status,error_code,rows,raw_id FROM job_run").fetchone()
        self.assertEqual(job, (200, "unexpected_http_representation", 0, None))
        self.assertEqual(self.db.execute("SELECT count(*) FROM raw_snapshot").fetchone()[0], 0)

    def test_finishing_transaction_failure_rolls_back_and_records_failure(self):
        finish_job = worker.finish

        def simulate_failure(db, job, status, rows, raw_id, code, detail, due):
            if status == "ok":
                self.assertEqual(rows, 3)
                self.assertIsNotNone(raw_id)
                raise psycopg.OperationalError("Échec synthétique avant validation")
            return finish_job(db, job, status, rows, raw_id, code, detail, due)

        with patch.object(worker, "finish", side_effect=simulate_failure) as calls:
            self.assertEqual(self.poll(httpx.Response(200, json=self.payload)), "failed")
            self.assertEqual(calls.call_count, 2)
        job = self.db.execute("SELECT status,rows,raw_id,finished_at IS NOT NULL,error_code FROM job_run")
        self.assertEqual(job.fetchone(), ("failed", 0, None, True, "OperationalError"))
        self.assertEqual(self.db.execute("SELECT count(*) FROM raw_snapshot").fetchone()[0], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM ed_observation").fetchone()[0], 0)

    def test_database_failure_mid_batch_rolls_back_records(self):
        self.db.execute("ALTER TABLE site ADD CHECK (id <> '51221364')")
        self.assertEqual(self.poll(httpx.Response(200, json=self.payload)), "failed")
        self.assertEqual(self.db.execute("SELECT rows,raw_id FROM job_run").fetchone(), (0, None))
        for table in ("site", "ed_observation", "raw_snapshot"):
            self.assertEqual(self.db.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table)))
                             .fetchone()[0], 0)

    def test_truncated_existing_archive_finishes_job_without_new_observations(self):
        body = encode(self.payload)

        def response():
            return httpx.Response(200, content=body, headers={"content-type": "application/json"})

        self.assertEqual(self.poll(response()), "ok")
        path = next(self.archive.rglob("*.json.gz"))
        path.write_bytes(path.read_bytes()[:-4])
        self.due()
        self.assertEqual(self.poll(response()), "failed")
        last = self.db.execute("SELECT finished_at IS NOT NULL,rows FROM job_run ORDER BY id DESC LIMIT 1")
        self.assertEqual(last.fetchone(), (True, 0))
        self.assertEqual(self.db.execute("SELECT count(*) FROM raw_snapshot").fetchone()[0], 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM ed_observation").fetchone()[0], 3)
