"""Recette synthétique des fonctionnalités temporelles V6 et des registres PostgreSQL."""

import math
import os
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

if sys.version_info < (3, 12):
    raise unittest.SkipTest("Les tests de prévision utilisent le venv Python 3.12.")

import psycopg
from psycopg import sql

from ml.baselines.hospital import predict
from ml.evaluation.scores import summarize
from packages.features.hospital import build
from services.forecasting.ledger import issue
from services.forecasting.synthetic_demo import (
    ORIGIN,
    SITE,
    SOURCE,
    add_observation,
    isolated_schema,
)
from services.validation.ledger import reconcile, scores

MIN = timedelta(minutes=1)
HOUR = timedelta(hours=1)
SERIES = {
    "source": SOURCE,
    "site": SITE,
    "metric": "patients_waiting",
    "horizon": 1,
    "model": "persistence-v1",
}


class ForecastRules(unittest.TestCase):
    def test_seasonal_baselines_are_anchored_at_target_with_seven_valid_days(self):
        s = {
            "origin_at": ORIGIN.isoformat(),
            "cutoff_at": ORIGIN.isoformat(),
            "hourly_lags": list(range(169)),
            "current_stale": False,
        }
        self.assertEqual(predict(s, ORIGIN, 3, "daily-naive-v1"), (21, None))
        self.assertEqual(predict(s, ORIGIN, 3, "weekly-naive-v1"), (165, None))
        self.assertEqual(predict(s, ORIGIN, 1, "persistence-v1"), (0, None))
        s["hourly_lags"][90] = None
        self.assertEqual(predict(s, ORIGIN, 1, "daily-naive-v1"), (None, "incomplete_valid_week"))
        self.assertEqual(predict(s, ORIGIN, 1, "persistence-v1"), (0, None))
        # La v2 tolère un trou ailleurs dans la semaine, mais jamais à son heure de référence.
        self.assertEqual(predict(s, ORIGIN, 3, "daily-naive-v2"), (21, None))
        self.assertEqual(predict(s, ORIGIN, 3, "weekly-naive-v2"), (165, None))
        s["hourly_lags"][21] = None
        self.assertEqual(predict(s, ORIGIN, 3, "daily-naive-v2"), (None, "missing_seasonal_reference"))
        with self.assertRaises(ValueError):
            predict(s, ORIGIN + HOUR, 1, "persistence-v1")
        with self.assertRaises(ValueError):
            predict(s, ORIGIN.replace(tzinfo=None), 1, "persistence-v1")

    def test_t08_fixture_and_denominators(self):
        rows = [
            ("experimental", "verified", 32, 35, 30, 35),
            ("experimental", "verified", 18, 16, 17, 19),
            ("experimental", "verified", 9, 10, None, None),
            ("experimental", "missing", 7, None, None, None),
            ("abstained", None, None, None, None, None),
        ]
        result = summarize(rows)
        self.assertEqual((result["n"], result["eligible"], result["abstained"]), (3, 4, 1))
        self.assertEqual((result["mae"], result["rmse"]), (2, math.sqrt(14 / 3)))
        self.assertAlmostEqual(result["bias"], -2 / 3)
        self.assertEqual(
            (result["match_rate"], result["interval_n"], result["interval_coverage"]), (0.75, 2, 0.5)
        )
        self.assertEqual(result["interval_mean_width"], 3.5)
        self.assertIsNone(summarize([])["mae"])
        self.assertIsNone(summarize([])["match_rate"])

    def test_demo_refuses_another_database_before_connecting(self):
        with (
            patch.dict(os.environ, {"PGDATABASE": "fixture_refusee", "PGHOST": "127.0.0.1"}),
            self.assertRaisesRegex(ValueError, "fluxivance_synthetic"),
            isolated_schema(),
        ):
            pass


@unittest.skipUnless(
    os.getenv("PGDATABASE") == "fluxivance_synthetic", "Base de recette synthétique requise."
)
class ForecastPostgres(unittest.TestCase):
    def setUp(self):
        self.db, self.schema = self.enterContext(isolated_schema())
        self.raw = add_observation(self.db, ORIGIN, ORIGIN + MIN, 32)

    def emit(self, cutoff=ORIGIN + 2 * MIN, generated=ORIGIN + 3 * MIN, **values):
        args = {**SERIES, "cutoff_at": cutoff, "generated_at": generated, "run_id": uuid4(), **values}
        return issue(self.db, **args)

    def test_asof_revisions_and_idempotence_across_dst_fold(self):
        later = add_observation(self.db, ORIGIN, ORIGIN + 7 * MIN, 15, revision=2)
        run = uuid4()
        original = self.emit(run_id=run)
        self.assertEqual(self.emit(run_id=run), original)
        with self.assertRaisesRegex(ValueError, "clé"):
            self.emit(run_id=run, model="daily-naive-v1")
        updated = self.emit(cutoff=ORIGIN + 8 * MIN, generated=ORIGIN + 9 * MIN)

        def frozen(key):
            return self.db.execute(
                """
                SELECT f.point,s.source_revision_ids,f.lead_min FROM forecast f
                JOIN feature_snapshot s ON s.id=f.feature_id WHERE f.id=%s
            """,
                (key,),
            ).fetchone()

        self.assertEqual(frozen(original), (32, [self.raw], 57))
        self.assertEqual(frozen(updated), (15, [later], 51))
        self.assertEqual(self.db.execute("SELECT count(*) FROM feature_snapshot").fetchone()[0], 2)
        with self.assertRaisesRegex(ValueError, "Aucune origine"):
            self.emit(cutoff=ORIGIN)
        with self.assertRaisesRegex(ValueError, "cible"):
            self.emit(generated=ORIGIN + HOUR)

    def test_context_skips_future_and_keeps_missing_zero_stale_and_percent(self):
        add_observation(self.db, ORIGIN - HOUR, ORIGIN - HOUR + MIN, 0)
        add_observation(self.db, ORIGIN - 2 * HOUR, ORIGIN + 5 * MIN, 17)
        ctx = build(self.db, SOURCE, SITE, "patients_waiting", ORIGIN + 2 * MIN)
        self.assertEqual(ctx["hourly_lags"][:3], [32, 0, None])
        self.assertEqual(ctx["delta_1h"], 32)
        self.assertIsNone(ctx["rolling_means"]["3"])
        f = self.emit(metric="occupancy_pct")
        self.assertEqual(self.db.execute("SELECT point FROM forecast WHERE id=%s", (f,)).fetchone()[0], 125)
        add_observation(self.db, ORIGIN, ORIGIN + 8 * MIN, None, revision=2)
        f = self.emit(cutoff=ORIGIN + 9 * MIN, generated=ORIGIN + 9 * MIN)
        self.assertEqual(
            self.db.execute("SELECT point,abstention_reason FROM forecast WHERE id=%s", (f,)).fetchone(),
            (None, "missing_or_invalid_origin"),
        )
        f = self.emit(generated=ORIGIN + 121 * MIN, horizon=3)
        self.assertEqual(
            self.db.execute("SELECT abstention_reason FROM forecast WHERE id=%s", (f,)).fetchone()[0],
            "stale_input",
        )

    def test_t07_late_revision_keeps_original_and_scores_as_of(self):
        forecast = self.emit()
        target = ORIGIN + HOUR
        with self.assertRaisesRegex(ValueError, "échue"):
            reconcile(self.db, forecast, target - MIN)
        pending = reconcile(self.db, forecast, target)
        missing = reconcile(self.db, forecast, target + 24 * HOUR)
        matched = add_observation(self.db, target + 10 * MIN, target + 25 * HOUR, 35)
        verified = reconcile(self.db, forecast, target + 25 * HOUR)
        self.assertEqual(verified, reconcile(self.db, forecast, target + 25 * HOUR + MIN))
        corrected = add_observation(self.db, target + 10 * MIN, target + 26 * HOUR, 29, revision=2)
        new = reconcile(self.db, forecast, target + 26 * HOUR)
        states = list(
            self.db.execute(
                "SELECT id,status,observation_id,error,delta_seconds FROM evaluation ORDER BY revision"
            )
        )
        self.assertEqual(
            states,
            [
                (pending, "pending", None, None, None),
                (missing, "missing", None, None, None),
                (verified, "verified", matched, -3, 600),
                (new, "verified", corrected, 3, 600),
            ],
        )
        self.assertEqual(scores(self.db, **SERIES, as_of=target + 24 * HOUR)["missing"], 1)
        self.assertEqual(scores(self.db, **SERIES, as_of=target + 25 * HOUR)["bias"], -3)
        self.assertEqual(scores(self.db, **SERIES, as_of=target + 26 * HOUR)["bias"], 3)
        with self.assertRaisesRegex(ValueError, "antidater"):
            reconcile(self.db, forecast, target + HOUR)

    def test_full_week_baselines_use_actual_history_and_same_cutoff_reference(self):
        with self.db.transaction():
            for lag in range(1, 168):
                observed = ORIGIN - lag * HOUR
                add_observation(self.db, observed, observed + MIN, lag)
        for model, point in [("daily-naive-v1", 21), ("weekly-naive-v1", 165)]:
            key = self.emit(horizon=3, model=model)
            result = self.db.execute("SELECT point,baseline FROM forecast WHERE id=%s", (key,)).fetchone()
            self.assertEqual(result, (point, 32))

    def test_tolerance_conflict_and_invalid_after_grace(self):
        forecast = self.emit()
        target = ORIGIN + HOUR
        add_observation(self.db, target + 10 * MIN + timedelta(seconds=1), target + 11 * MIN, 16)
        reconcile(self.db, forecast, target + 24 * HOUR)
        add_observation(self.db, target + 5 * MIN, target + 25 * HOUR, None)
        reconcile(self.db, forecast, target + 25 * HOUR)
        add_observation(self.db, target - 5 * MIN, target + 26 * HOUR, 10)
        reconcile(self.db, forecast, target + 26 * HOUR)
        self.assertEqual(
            list(self.db.execute("SELECT status FROM evaluation ORDER BY revision")),
            [("missing",), ("invalid",), ("conflict",)],
        )

    def test_one_observation_cannot_validate_two_target_times(self):
        first = self.emit()
        add_observation(self.db, ORIGIN + 4 * MIN, ORIGIN + 5 * MIN, 18)
        second = self.emit(cutoff=ORIGIN + 6 * MIN, generated=ORIGIN + 7 * MIN)
        target = ORIGIN + HOUR
        add_observation(self.db, target + 2 * MIN, target + 8 * MIN, 24)
        reconcile(self.db, first, target + 10 * MIN)
        reconcile(self.db, second, target + 25 * HOUR)
        self.assertEqual(
            list(self.db.execute("SELECT status,reason FROM evaluation ORDER BY id")),
            [("verified", None), ("conflict", "assigned_to_other_target")],
        )

    def test_concurrent_same_run_creates_one_frozen_forecast(self):
        run = uuid4()

        def retry(_):
            with psycopg.connect(autocommit=True) as db:
                db.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(self.schema)))
                return issue(
                    db, **SERIES, cutoff_at=ORIGIN + 2 * MIN, generated_at=ORIGIN + 3 * MIN, run_id=run
                )

        with ThreadPoolExecutor(max_workers=2) as pool:
            issued = list(pool.map(retry, range(2)))
        self.assertEqual(issued[0], issued[1])
        self.assertEqual(self.db.execute("SELECT count(*) FROM forecast").fetchone()[0], 1)

    def test_ledger_blocks_mutation_for_owner_and_restricted_role(self):
        forecast = self.emit()
        reconcile(self.db, forecast, ORIGIN + HOUR)
        for table in ("model_registry", "feature_snapshot", "forecast", "evaluation", "observation_target"):
            for stmt in (f"DELETE FROM {table}", f"TRUNCATE {table} CASCADE"):
                with self.assertRaises(psycopg.errors.ObjectNotInPrerequisiteState):
                    self.db.execute(stmt)
        with self.assertRaises(psycopg.errors.ObjectNotInPrerequisiteState):
            self.db.execute("UPDATE forecast SET point=0")
        with self.assertRaises(psycopg.errors.CheckViolation):
            self.db.execute("""
                INSERT INTO feature_snapshot (source_id,site_id,metric,origin_at,cutoff_at,latest_known_at,
                    feature_version,feature_values,source_revision_ids,sha256)
                SELECT source_id,site_id,metric,origin_at,origin_at,origin_at,feature_version,feature_values,
                    source_revision_ids,repeat('f',64) FROM feature_snapshot
            """)
        role = self.db.execute("SELECT rolname FROM pg_roles WHERE rolname='fluxivance_worker'").fetchone()
        if role:
            self.db.execute(
                sql.SQL("GRANT USAGE ON SCHEMA {} TO fluxivance_worker").format(sql.Identifier(self.schema))
            )
            self.db.execute("GRANT SELECT,INSERT ON forecast,evaluation TO fluxivance_worker")
            self.db.execute("SET ROLE fluxivance_worker")
            try:
                for stmt in (
                    "UPDATE forecast SET point=1",
                    "DELETE FROM evaluation",
                    "TRUNCATE forecast CASCADE",
                ):
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        self.db.execute(stmt)
            finally:
                self.db.execute("RESET ROLE")
