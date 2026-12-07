"""Tests synthétiques de l'import de la collecte en ligne dans PostgreSQL.

Base isolée fluxivance_synthetic uniquement, un schéma jetable par test. Les lots sont synthétiques."""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import chdir, redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

if sys.version_info < (3, 12):
    raise unittest.SkipTest("L'import et ses tests demandent le venv Python 3.12.")

import httpx
import psycopg
from alembic import command
from alembic.config import Config
from psycopg import IsolationLevel, sql
from psycopg.rows import dict_row

from scripts import import_online_archive as importer
from scripts import verify_archive
from services.collectors import online, worker
from test_online_collect import URL, FakeClock, Source, json_response, synthetic_body, synthetic_registry


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.environ.get("PGDATABASE") == "fluxivance_synthetic",
                     "Définir PGDATABASE=fluxivance_synthetic sur une instance PostgreSQL locale de test.")
class OnlineImportTests(unittest.TestCase):
    def setUp(self):
        if os.environ.get("PGHOST") not in {"127.0.0.1", "::1", "localhost"}:
            self.fail("Un PGHOST loopback explicite est requis pour ces tests.")
        self.db = psycopg.connect(autocommit=True)
        self.addCleanup(self.db.close)
        self.assertEqual(self.db.execute("SELECT current_database()").fetchone()[0], "fluxivance_synthetic")
        self.schema = "synthetic_" + uuid4().hex
        self.db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(self.schema)))
        self.addCleanup(self.db.execute, sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(self.schema)))
        self.db.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(self.schema)))
        with patch.dict(os.environ, {"PGOPTIONS": "-csearch_path=" + self.schema}):
            command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
        self.db.execute("INSERT INTO territory VALUES ('synthetic', 'America/Toronto')")
        self.db.execute("INSERT INTO source VALUES (%s,%s,'synthetic')", (worker.SOURCE, URL))
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / "root"
        self.archive = Path(scratch.name) / "archive-branch"
        self.root.mkdir()
        self.store = online.DirectoryStore(self.archive)
        self.now = datetime.now(UTC)

    def online_run(self, at, *responses):
        clock = FakeClock(at)
        online.run(synthetic_registry(), self.store, Source(*responses).client, f"synthetic-{at:%Y%m%dT%H%M%S}",
                   "synthetic", clock=clock, sleep=clock.sleep)

    def lines(self):
        return [line for _, line in importer.read_manifest(self.archive)]

    def replay(self, **options):
        return importer.import_archive(self.db, self.archive, self.root, lock_wait=0, **options)

    def count(self, table):
        return self.db.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))).fetchone()[0]

    def test_replay_is_idempotent_and_known_at_comes_from_manifest(self):
        start = self.now - timedelta(hours=3)
        first = synthetic_body(start - timedelta(minutes=30))
        second = synthetic_body(start + timedelta(minutes=20))
        self.online_run(start, json_response(first))
        self.online_run(start + timedelta(minutes=15), json_response(first))
        self.online_run(start + timedelta(minutes=30), httpx.Response(503), httpx.Response(503))
        self.online_run(start + timedelta(minutes=45), json_response(second))
        report = self.replay()
        self.assertEqual((report["counts"], report["errors"]), ({"ok": 3, "failed": 1}, []))
        self.assertEqual([self.count(t) for t in ("raw_snapshot", "ed_observation", "online_run", "job_run")],
                         [3, 6, 4, 0])
        lines = self.lines()
        known = self.db.execute("""
            SELECT DISTINCT o.known_at, r.fetched_at, r.uri, r.sha256 FROM ed_observation o
            JOIN raw_snapshot r ON r.id=o.raw_id WHERE o.observed_at=%s""", (start - timedelta(minutes=30),)).fetchall()
        sha = lines[0]["sha256"]
        self.assertEqual(known, [(online.parse_utc(lines[0]["fetched_at"]), online.parse_utc(lines[0]["fetched_at"]),
                                  f"data/archive/patient_quebec/{sha[:2]}/{sha}.json.gz", sha)])
        self.assertTrue((self.root / known[0][2]).is_file())
        self.assertEqual(len(list((self.root / "data/archive").rglob("*.json.gz"))), 2)
        runs = self.db.execute("""SELECT status,rows,http_status,error_code,attempts,collected_by,raw_id IS NOT NULL
                                  FROM online_run ORDER BY requested_at""").fetchall()
        self.assertEqual(runs, [("ok", 3, 200, None, 1, "online-collect", True),
                                ("ok", 0, 200, None, 1, "online-collect", True),
                                ("failed", 0, 503, "http_503", 2, "online-collect", False),
                                ("ok", 3, 200, None, 1, "online-collect", True)])
        again = self.replay()
        self.assertEqual(again["counts"], {"deja_importee": 4})
        self.assertEqual([self.count(t) for t in ("raw_snapshot", "ed_observation", "online_run")], [3, 6, 4])
        with self.assertRaises(psycopg.errors.ObjectNotInPrerequisiteState):
            self.db.execute("DELETE FROM online_run")

    def test_dry_run_through_command_line_writes_nothing(self):
        self.online_run(self.now - timedelta(hours=1), json_response(synthetic_body(self.now - timedelta(hours=2))))
        output = io.StringIO()
        arguments = ["--archive-dir", str(self.archive), "--root", str(self.root), "--dry-run"]
        with patch.dict(os.environ, {"PGOPTIONS": "-csearch_path=" + self.schema}), redirect_stdout(output):
            self.assertEqual(importer.main(arguments), 0)
        report = json.loads(output.getvalue())
        self.assertEqual((report["counts"], report["dry_run"], report["database"]),
                         ({"ok": 1}, True, "fluxivance_synthetic"))
        self.assertEqual([self.count(t) for t in ("raw_snapshot", "ed_observation", "online_run")], [0, 0, 0])
        self.assertFalse((self.root / "data").exists())
        self.assertEqual(self.replay()["counts"], {"ok": 1})

    def test_out_of_order_captures_keep_revision_sequence_verifiable(self):
        latest = self.now - timedelta(minutes=20)
        local_body = synthetic_body(latest)
        with chdir(self.root):
            client = httpx.AsyncClient(transport=httpx.MockTransport(lambda request: json_response(local_body)))
            status = worker.collect(self.db, client, synthetic_registry(), worker.ARCHIVE)
        self.assertEqual(status, "ok")
        gap = self.now - timedelta(hours=2, minutes=30)
        self.online_run(self.now - timedelta(hours=2), json_response(synthetic_body(gap)))
        self.online_run(self.now - timedelta(hours=1, minutes=45), json_response(synthetic_body(gap)))
        self.online_run(self.now - timedelta(hours=1, minutes=39), json_response(synthetic_body(gap, waiting=5)))
        # Même lot reçu en ligne avant le worker local, puis une correction de ce lot.
        self.online_run(self.now - timedelta(minutes=10), json_response(local_body))
        self.online_run(self.now - timedelta(minutes=4), json_response(synthetic_body(latest, waiting=3)))
        self.assertEqual(self.replay()["counts"], {"ok": 3, "out_of_order": 2})
        # Captures plus anciennes ajoutées ensuite au manifeste. L'état de l'archive est retiré
        # pour que le collecteur synthétique accepte des instants antérieurs.
        (self.archive / online.state_path("patient_quebec")).unlink()
        self.online_run(self.now - timedelta(hours=1, minutes=50), json_response(synthetic_body(gap)))
        (self.archive / online.state_path("patient_quebec")).unlink()
        self.online_run(self.now - timedelta(hours=1, minutes=42), json_response(synthetic_body(gap, waiting=7)))
        self.assertEqual(self.replay()["counts"], {"deja_importee": 5, "ok": 1, "out_of_order": 1})
        revisions = self.db.execute("""SELECT observed_at,revision,patients_waiting FROM ed_observation
                                       WHERE site_id=%s ORDER BY observed_at,revision""", ("51218394",)).fetchall()
        self.assertEqual(revisions, [(gap, 1, 0), (gap, 2, 5), (latest, 1, 0)])
        statuses = self.db.execute("SELECT status,rows FROM online_run ORDER BY requested_at").fetchall()
        self.assertEqual(statuses, [("ok", 3), ("ok", 0), ("ok", 0), ("out_of_order", 0), ("ok", 3),
                                    ("out_of_order", 0), ("out_of_order", 0)])
        with psycopg.connect(options=f"-c search_path={self.schema}", row_factory=dict_row) as reader:
            reader.isolation_level = IsolationLevel.REPEATABLE_READ
            reader.read_only = True
            role = reader.execute("SELECT current_user AS role").fetchone()["role"]
            report = verify_archive.verify(reader, archive_root=self.root, database="fluxivance_synthetic", role=role)
        # Le rôle de test n'est pas le rôle restreint du worker : seul ce contrôle peut échouer ici.
        self.assertEqual(set(report["integrity"]["failures"]) - {"privileges_worker"}, set())
        self.assertEqual(report["integrity"]["verified_distinct_gzip"], 3)
        self.assertEqual(report["raw_snapshots"], 5)
        self.assertEqual(report["online_runs"]["attempts"], 7)
        self.assertEqual(report["online_runs"]["counts"], {"ok": 4, "out_of_order": 3})
        self.assertEqual(report["poll_intervals_seconds"]["count"], 7)


if __name__ == "__main__":
    unittest.main()
