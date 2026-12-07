"""Tests synthétiques de la collecte en ligne. Aucun appel réseau : MockTransport et dépôts Git locaux.

Toutes les réponses sont des lots synthétiques (sites et valeurs fictifs)."""
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

if sys.version_info < (3, 12):
    raise unittest.SkipTest("La collecte et ses tests demandent le venv Python 3.12.")

import httpx

from services.collectors import hospital, online


SITES = ["51218394", "51224541", "51221364"]
URL = "https://synthetic.invalid/urgences"
START = datetime(2026, 12, 7, 15, 4, tzinfo=UTC)


def synthetic_registry(**overrides):
    source = {"id": "patient_quebec", "url": URL, "qualified_url": URL, "enabled": True,
              "qualification_status": "qualified", "min_interval_seconds": 300,
              "attribution": "Source synthétique de test.",
              "license_url": "https://creativecommons.org/licenses/by/4.0/", **overrides}
    return {"territory": "synthetic", "timezone": "America/Toronto", "site_ids": list(SITES), "sources": [source]}


def synthetic_body(observed_at, waiting=0, schema="1.0"):
    payload = {
        "schemaVersion": schema, "msssUpdatedAt": observed_at.isoformat(), "dataUpdatedAt": observed_at.isoformat(),
        "stale": False, "count": len(SITES),
        "source": {"licenseUrl": "https://creativecommons.org/licenses/by/4.0/"},
        "attribution": {"url": "https://patient.quebec"},
        "hospitals": [{"id": site, "name": f"Site synthétique {i}", "lat": 45, "lng": -71,
                       "emergency": {"patientsTotal": 12, "patientsWaitingForPhysician": waiting,
                                     "functionalStretchers": 4, "occupiedStretchers": 3, "occupancyPct": 75,
                                     "patientsOver24h": 0, "patientsOver48h": 0,
                                     "avgStayStretcherHours": 2.5, "avgStayAmbulatoryHours": None}}
                      for i, site in enumerate(SITES, 1)],
    }
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def json_response(body, **headers):
    return httpx.Response(200, content=body, headers={"content-type": "application/json", **headers})


class FakeClock:
    """Horloge synthétique : chaque lecture avance d'une seconde, chaque attente avance d'autant."""

    def __init__(self, start):
        self.now = start
        self.sleeps = []

    def __call__(self):
        self.now += timedelta(seconds=1)
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += timedelta(seconds=seconds)


class Source:
    """Transport simulé : sert les réponses prévues dans l'ordre et compte les requêtes."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def handler(self, request):
        self.requests.append(request)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def client(self):
        return httpx.AsyncClient(transport=httpx.MockTransport(self.handler))


def collect(store, source, at, registry=None, run_id=None, push_attempts=online.PUSH_ATTEMPTS):
    clock = FakeClock(at)
    result = online.run(registry or synthetic_registry(), store, source.client, run_id or f"synthetic-{at:%H%M}",
                        "synthetic", clock=clock, sleep=clock.sleep, push_attempts=push_attempts)
    return result, clock


def manifest(root, at=START):
    return [json.loads(line) for line in (root / online.manifest_path(at)).read_text("utf-8").splitlines()]


class OnlineWriterTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.store = online.DirectoryStore(self.root)

    def test_snapshot_stored_once_and_manifest_line_every_run(self):
        body = synthetic_body(START - timedelta(minutes=30))
        source = Source(json_response(body, etag='"synthetic-1"'), json_response(body))
        collect(self.store, source, START)
        collect(self.store, source, START + timedelta(minutes=15))
        self.assertEqual(len(source.requests), 2)
        self.assertEqual(source.requests[0].headers["user-agent"], "Fluxivance/0.1 (public-data-archive)")
        sha = hashlib.sha256(body).hexdigest()
        blobs = list((self.root / "raw").rglob("*.json.gz"))
        self.assertEqual([p.relative_to(self.root).as_posix() for p in blobs],
                         [f"raw/patient_quebec/{sha[:2]}/{sha}.json.gz"])
        self.assertEqual(gzip.decompress(blobs[0].read_bytes()), body)
        first, second = manifest(self.root)
        for line in (first, second):
            self.assertEqual((line["outcome"], line["http_status"], line["sha256"], line["size"], line["error"]),
                             ("fetched", 200, sha, len(body), None))
            self.assertEqual(line["validation"]["status"], "ok")
            self.assertEqual(line["validation"]["sites"], 3)
            self.assertLessEqual(online.parse_utc(line["requested_at"]), online.parse_utc(line["fetched_at"]))
        self.assertEqual((first["stored"], second["stored"]), (True, False))
        self.assertEqual((first["etag"], second["etag"]), ('"synthetic-1"', None))
        contract = json.loads((self.root / online.contract_path(first["contract_sha256"])).read_text("utf-8"))
        self.assertEqual(hospital.contract_hash(contract), first["contract_sha256"])
        self.assertEqual(contract["collection_scope"]["site_ids"], SITES)
        self.assertTrue((self.root / "README.md").read_text("utf-8").startswith("# Archive en ligne"))
        self.assertEqual((self.root / ".gitattributes").read_bytes(), b"* -text\n")

    def test_server_errors_retry_once_after_spacing_and_record_failure(self):
        source = Source(httpx.Response(503), httpx.Response(503))
        (captures, lines, _), clock = collect(self.store, source, START)
        self.assertEqual(len(source.requests), 2)
        self.assertEqual(clock.sleeps, [300.0])
        line, = manifest(self.root)
        self.assertEqual((line["outcome"], line["http_status"], line["error"], line["attempts"]),
                         ("failed", 503, "http_503", 2))
        self.assertIsNone(line["sha256"])
        self.assertIsNone(line["validation"])
        self.assertFalse((self.root / "raw").exists())

    def test_transport_error_then_success(self):
        body = synthetic_body(START - timedelta(minutes=30))
        source = Source(httpx.ConnectError("synthetic"), json_response(body))
        _, clock = collect(self.store, source, START)
        line, = manifest(self.root)
        self.assertEqual((line["outcome"], line["attempts"], line["error"]), ("fetched", 2, None))
        self.assertEqual(clock.sleeps, [300.0])

    def test_long_retry_after_is_deferred_to_later_runs(self):
        source = Source(httpx.Response(429, headers={"Retry-After": "3600"}))
        _, clock = collect(self.store, source, START)
        self.assertEqual(clock.sleeps, [])
        state = json.loads((self.root / online.state_path("patient_quebec")).read_text("utf-8"))
        self.assertGreaterEqual(online.parse_utc(state["not_before"]), START + timedelta(minutes=59))
        collect(self.store, source, START + timedelta(minutes=15))
        self.assertEqual(len(source.requests), 1)
        first, second = manifest(self.root)
        self.assertEqual((first["error"], second["outcome"], second["skip_reason"]),
                         ("http_429", "skipped", "not_before"))
        self.assertIsNone(second["requested_at"])

    def test_forbidden_suspends_until_human_decision(self):
        source = Source(httpx.Response(403))
        (captures, _, _), _ = collect(self.store, source, START)
        self.assertTrue(captures[0].suspended)
        collect(self.store, source, START + timedelta(hours=6))
        self.assertEqual(len(source.requests), 1)
        first, second = manifest(self.root)
        self.assertEqual((first["error"], first["next_attempt_at"]), ("http_403", None))
        self.assertEqual((second["outcome"], second["skip_reason"]), ("skipped", "suspended"))

    def test_minimum_spacing_between_runs(self):
        body = synthetic_body(START - timedelta(minutes=30))
        source = Source(json_response(body))
        collect(self.store, source, START)
        collect(self.store, source, START + timedelta(minutes=2))
        self.assertEqual(len(source.requests), 1)
        self.assertEqual(manifest(self.root)[1]["skip_reason"], "min_interval")

    def test_invalid_batch_quarantined_and_disabled_source_not_requested(self):
        body = synthetic_body(START - timedelta(minutes=30), schema="synthetic-unknown")
        source = Source(json_response(body))
        collect(self.store, source, START)
        line, = manifest(self.root)
        sha = hashlib.sha256(body).hexdigest()
        self.assertEqual((line["outcome"], line["path"], line["stored"]),
                         ("failed", f"raw/patient_quebec/quarantine/{sha[:2]}/{sha}.json.gz", True))
        self.assertEqual(line["validation"]["status"], "invalid")
        self.assertTrue(line["error"].startswith("schema:"))
        collect(self.store, source, START + timedelta(minutes=15), synthetic_registry(enabled=False))
        collect(self.store, source, START + timedelta(minutes=30),
                synthetic_registry(qualified_url="https://other.synthetic.invalid/"))
        self.assertEqual(len(source.requests), 1)
        self.assertEqual([line["skip_reason"] for line in manifest(self.root)[1:]], ["disabled", "unqualified_url"])


@unittest.skipUnless(shutil.which("git"), "Git est requis pour l'essai de la branche d'archive.")
class GitArchiveTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name)
        config = self.base / "isolated.gitconfig"
        config.write_text("", encoding="utf-8")
        # Configuration Git isolée du poste : aucun réglage global ni système.
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1"}
        origin = self.base / "origin.git"
        self.git("init", "--quiet", "--bare", str(origin))
        self.git("-C", str(origin), "config", "uploadpack.allowFilter", "true")
        self.git("-C", str(origin), "config", "uploadpack.allowAnySHA1InWant", "true")
        self.origin, self.url = origin, origin.as_uri()

    def git(self, *args):
        return subprocess.run(["git", *args], check=True, capture_output=True, env=self.env).stdout.decode()

    def store(self):
        return online.GitStore(self.url, "archive", self.base / "work", env=self.env)

    def test_orphan_branch_append_and_replay_after_concurrent_push(self):
        body = synthetic_body(START - timedelta(minutes=30))
        source = Source(json_response(body), json_response(body), json_response(body))
        collect(self.store(), source, START)
        root = self.git("-C", str(self.origin), "rev-list", "--max-parents=0", "archive").split()
        self.assertEqual(len(root), 1)
        collect(self.store(), source, START + timedelta(minutes=15))

        test = self

        class RacingStore(online.GitStore):
            raced = False

            def publish(self, changes, message):
                if not self.raced:
                    self.raced = True
                    other = test.store()
                    other.prepare()
                    other.publish({"concurrent.txt": b"synthetic\n"}, "Ajout concurrent synthétique")
                    other.close()
                return super().publish(changes, message)

        (_, _, commit), clock = collect(RacingStore(self.url, "archive", self.base / "work", env=self.env),
                                        source, START + timedelta(minutes=30))
        self.assertEqual(clock.sleeps, [5])
        self.assertEqual(len(source.requests), 3)
        log = self.git("-C", str(self.origin), "log", "--format=%H|%an|%ae|%s", "archive").splitlines()
        self.assertEqual(log[0].split("|")[0], commit)
        self.assertEqual([entry.split("|", 1)[1] for entry in log], [
            f"{online.BOT_NAME}|{online.BOT_EMAIL}|Collecte 2026-12-07T15:34Z",
            f"{online.BOT_NAME}|{online.BOT_EMAIL}|Ajout concurrent synthétique",
            f"{online.BOT_NAME}|{online.BOT_EMAIL}|Collecte 2026-12-07T15:19Z",
            f"{online.BOT_NAME}|{online.BOT_EMAIL}|Collecte 2026-12-07T15:04Z",
        ])
        files = set(self.git("-C", str(self.origin), "ls-tree", "-r", "--name-only", "archive").split())
        sha = hashlib.sha256(body).hexdigest()
        self.assertTrue({"README.md", ".gitattributes", "concurrent.txt", "state/patient_quebec.json",
                         f"raw/patient_quebec/{sha[:2]}/{sha}.json.gz",
                         "manifest/2026/12/07.jsonl"} <= files)
        self.assertEqual(sum(name.startswith("raw/") for name in files), 1)
        lines = [json.loads(line) for line in
                 self.git("-C", str(self.origin), "show", "archive:manifest/2026/12/07.jsonl").splitlines()]
        self.assertEqual([line["run_id"] for line in lines], ["synthetic-1504", "synthetic-1519", "synthetic-1534"])
        self.assertEqual([line["stored"] for line in lines], [True, False, False])


if __name__ == "__main__":
    unittest.main()
