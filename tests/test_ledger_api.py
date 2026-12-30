"""F11 à F14, F19 : lecture HTTP du registre prospectif sur un schéma synthétique à la dernière migration."""
import csv
import io
import json
import math
import os
import random
import tempfile
import unittest
from collections import defaultdict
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

from apps.api import ledger
from apps.api.db import SOURCE, connection
from apps.api.limits import RateLimiter
from apps.api.main import app
from packages.features.hospital import digest
from ml.evaluation.backtest import Prediction
from ml.evaluation.scores import summarize
from services.agent.tools import ProofArgs, tool_get_proof
from services.forecasting.ledger import issue, register_model
from services.forecasting.worker import emit_cycle, reconcile_cycle
from services.validation.ledger import reconcile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "/api/v1"
ORIGIN = datetime(2024, 11, 3, 5, 50, tzinfo=UTC)
MIN, HOUR = timedelta(minutes=1), timedelta(hours=1)


class Shadow:
    """Modèle en ombre simulé : une prévision fixe, sans LightGBM."""

    def __init__(self, version, point):
        self.version, self.point = version, point

    def predict(self, snapshot, generated_at, horizon):
        return Prediction(self.point, self.point - 2, self.point + 2), None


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
        # Tous les tests lisent sous la même adresse : chacun a son propre compteur.
        limiter = patch("apps.api.main.limiter", RateLimiter(600))
        limiter.start()
        self.addCleanup(limiter.stop)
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
        # Tables du registre présentes, porte fermée, aucune émission : l'état d'avant la décision G1.
        self.enterContext(patch.dict(os.environ, {"FLUXIVANCE_REGISTRY": os.devnull}))
        listing = self.client.get(PREFIX + "/sites/100/forecasts").json()
        self.assertEqual((listing["status"], listing["gate"], listing["items"]), ("awaiting_g1", "G1", []))
        self.assertEqual(self.client.get(PREFIX + "/validation/metrics").json()["gate"], "G1")
        self.assertEqual(self.client.get(PREFIX + "/reports/export", params={
            "site_id": "100", "type": "forecasts"}).status_code, 409)
        engine = self.client.get(PREFIX + "/engine").json()["forecasting"]
        self.assertEqual((engine["ledger"], engine["enabled"], engine["forecasts"]), ("awaiting_g1", False, None))

        with tempfile.TemporaryDirectory() as folder:
            registry = Path(folder) / "sources.yaml"
            with patch.dict(os.environ, {"FLUXIVANCE_REGISTRY": str(registry)}):
                # Porte déclarée ouverte sans le fichier de la décision : fermée, comme pour le worker.
                for settings in ({"enabled": True}, {"enabled": True, "g1_decision": "docs/decisions/absente.md"}):
                    registry.write_text(json.dumps({"forecasting": settings}), encoding="utf-8")
                    self.assertEqual(self.client.get(PREFIX + "/validation/metrics").json()["gate"], "G1")
                registry.write_text(json.dumps({"forecasting": {
                    "enabled": True, "g1_decision": "docs/decisions/0008-ouverture-g1.md"}}), encoding="utf-8")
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
        path = PREFIX + "/sites/100/forecasts?metric=patients_waiting"
        full, brief = self.client.get(path).json(), self.client.get(path + "&brief=true").json()
        self.assertEqual({k: v for k, v in brief.items() if k != "items"}, {k: v for k, v in full.items() if k != "items"})
        kept = set(brief["items"][0])
        self.assertFalse(kept & {"sha256", "run_id", "cutoff_at", "lead_min"})
        self.assertEqual(brief["items"], [{k: v for k, v in item.items() if k in kept} for item in full["items"]])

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

    def test_metrics_computed_by_the_database_follow_the_reference_definition(self):
        """Mille émissions tirées au sort, rejugées ligne à ligne par ml/evaluation/scores.py."""
        draw, reader = random.Random(20261230), self.reader
        reader.execute("""CREATE TEMP TABLE forecast (id int PRIMARY KEY, source_id text, site_id text, metric text,
            horizon_h int, model_version text, status text, target_at timestamptz, point float8, q10 float8, q90 float8,
            baseline float8)""")
        reader.execute("""CREATE TEMP TABLE evaluation (forecast_id int, revision int, status text, actual float8,
            PRIMARY KEY (forecast_id, revision))""")
        reader.execute("CREATE TEMP TABLE model_registry (version text, family text, configuration jsonb)")
        for name in ("evaluation", "forecast", "model_registry"):
            self.addCleanup(reader.execute, f"DROP TABLE IF EXISTS pg_temp.{name}")
        models = {"persistence-v1": ("persistence", "champion"), "lgb-1": ("lightgbm", "shadow"), "lgb-2": ("lightgbm", "shadow")}
        for version, (family, role) in models.items():
            reader.execute("INSERT INTO model_registry VALUES (%s,%s,%s)", (version, family, Jsonb({"role": role})))
        groups = defaultdict(list)
        for n in range(1_000):
            site, metric, horizon = draw.choice("ab"), draw.choice(("patients_waiting", "occupancy_pct")), draw.choice((1, 6))
            version = draw.choice(list(models))
            abstained = draw.random() < 0.1
            point = None if abstained else draw.uniform(0, 80)
            low, high = (None, None) if abstained or draw.random() < 0.2 else (point - draw.random()*9, point + draw.random()*9)
            baseline = None if draw.random() < 0.2 else draw.uniform(0, 80)
            reader.execute("INSERT INTO forecast VALUES (%s,%s,%s,%s,%s,%s,%s,now()-interval '1 day',%s,%s,%s,%s)",
                           (n, SOURCE, site, metric, horizon, version, "abstained" if abstained else "issued",
                            point, low, high, baseline))
            state = actual = None
            for revision in range(1, 1 + (0 if abstained else draw.choice((0, 1, 1, 2)))):
                state = draw.choice(("verified", "verified", "verified", "missing", "invalid", "conflict"))
                actual = draw.uniform(0, 80) if state == "verified" else None
                reader.execute("INSERT INTO evaluation VALUES (%s,%s,%s,%s)", (n, revision, state, actual))
            family, role = models[version]
            groups[site, metric, horizon, family if role == "shadow" else version].append(
                ("abstained" if abstained else "issued", state, point, actual, low, high, baseline, version))
        found = ledger.validation_metrics(reader)
        self.assertEqual([(r["site_id"], r["metric"], r["horizon_h"], r["model_version"]) for r in found], sorted(groups))
        for row, (key, rows) in zip(found, sorted(groups.items())):
            expected = summarize([r[:6] for r in rows])
            pairs = [(r[2], r[3], r[6]) for r in rows if r[1] == "verified" and r[6] is not None]
            expected |= {"baseline_n": len(pairs), "versions": len({r[7] for r in rows}),
                         "baseline_mae": math.fsum(abs(b - a) for _, a, b in pairs) / len(pairs)}
            expected["skill"] = 1 - math.fsum(abs(p - a) for p, a, _ in pairs) / len(pairs) / expected["baseline_mae"]
            for name, value in expected.items():
                self.assertAlmostEqual(row[name], value, 9, (key, name))
        self.assertEqual(ledger.validation_metrics(reader, site="a", metric="occupancy_pct"),
                         [r for r in found if (r["site_id"], r["metric"]) == ("a", "occupancy_pct")])

    def test_shadow_forecasts_are_scored_but_never_listed(self):
        # Deux versions successives du modèle, chacune à son origine ; la référence n'émet qu'à la seconde.
        self.observe(ORIGIN - HOUR, ORIGIN - HOUR + MIN, 30)
        self.observe(ORIGIN, ORIGIN + MIN, 32)
        reference = self.emit(1)
        shadows = []
        for day, point, origin in (("1", 34.0, ORIGIN - HOUR), ("2", 34.0, ORIGIN)):
            model = Shadow("lightgbm-2024110" + day, point)
            register_model(self.writer, model.version, "lightgbm", {"role": "shadow"})
            register_model(self.writer, model.version, "lightgbm", {"role": "shadow"})
            shadows.append(issue(self.writer, source=SOURCE, site="100", metric="patients_waiting",
                                 cutoff_at=origin + 2 * MIN, generated_at=origin + 3 * MIN, horizon=1,
                                 model=model.version, run_id=uuid4(), predictor=model))
        with self.assertRaisesRegex(ValueError, "autre fiche"):
            register_model(self.writer, "lightgbm-20241101", "lightgbm", {"role": "champion"})
        target = ORIGIN + HOUR
        self.observe(target, target + 2 * MIN, 35)
        for forecast in (reference, *shadows):
            reconcile(self.writer, forecast, target + 3 * MIN)

        path = PREFIX + "/sites/100/forecasts"
        self.assertEqual([i["id"] for i in self.client.get(path).json()["items"]], [str(reference)])
        named = self.client.get(path, params={"model": "lightgbm-20241101"}).json()["items"]
        self.assertEqual([(i["id"], i["role"], i["q10"], i["q90"], i["covered"]) for i in named],
                         [(str(shadows[0]), "shadow", 32.0, 36.0, True)])
        family = self.client.get(path, params={"model": "lightgbm"}).json()["items"]
        self.assertEqual({i["id"] for i in family}, {str(s) for s in shadows})
        by_family = self.client.get(PREFIX + "/validation/metrics", params={"model": "lightgbm"}).json()["items"]
        self.assertEqual([(m["model_version"], m["versions"], m["n"]) for m in by_family], [("lightgbm", 2, 2)])
        metrics = {m["model_version"]: m for m in self.client.get(PREFIX + "/validation/metrics").json()["items"]}
        self.assertEqual(set(metrics), {"persistence-v1", "lightgbm"})
        pooled = metrics["lightgbm"]
        self.assertEqual((pooled["role"], pooled["versions"], pooled["n"], pooled["mae"], pooled["interval_coverage"]),
                         ("shadow", 2, 2, 1.5, 1.0))
        self.assertEqual((metrics["persistence-v1"]["role"], metrics["persistence-v1"]["versions"]), ("reference", 1))
        proof = self.client.get(PREFIX + f"/forecasts/{shadows[0]}/proof").json()
        self.assertEqual(proof["forecast"]["role"], "shadow")
        answer = tool_get_proof(self.reader, {"zone": UTC}, ProofArgs(forecast_id=shadows[0]))
        self.assertEqual((answer["status"], answer["facts"], answer["statements"]), ("no_data", [], []))
        self.assertEqual((proof["model"]["family"], proof["model"]["configuration"]), ("lightgbm", {"role": "shadow"}))
        self.assertTrue(proof["checks"]["interval_recomputed"])
        rows = list(csv.DictReader(io.StringIO(self.client.get(PREFIX + "/reports/export", params={
            "site_id": "100", "type": "evaluation"}).text)))
        self.assertEqual(sorted(r["role"] for r in rows), ["reference", "shadow", "shadow"])
        models = {m["id"]: m["state"] for m in self.client.get(PREFIX + "/engine").json()["models"]}
        self.assertEqual(models["lightgbm"], "ready")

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
