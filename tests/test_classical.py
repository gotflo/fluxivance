"""G6 et T09 : modèle d'apprentissage classique (LightGBM quantile) sans fuite, sur séries synthétiques."""
import json
import math
import random
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ml.evaluation.backtest import Prediction, by_origin, hourly_grid, rolling_origin, temporal_split
from ml.evaluation.run_backtest import complete_origins, evaluate, main as backtest_main

try:
    import lightgbm  # noqa: F401
except ImportError:
    lightgbm = None

START = datetime(2026, 1, 5, tzinfo=UTC)
HOUR = timedelta(hours=1)


def cycle(days=50, seed=11, gaps=0.02):
    """Série synthétique : cycle quotidien, effet de fin de semaine, bruit et quelques trous."""
    rng = random.Random(seed)
    points = []
    for h in range(days * 24):
        stamp = START + h * HOUR
        base = 20 + 9 * math.sin(2 * math.pi * ((h % 24) - 8) / 24) + (5 if stamp.weekday() >= 5 else 0)
        value = max(0.0, round(base + rng.gauss(0, 2)))
        points.append((stamp, None if rng.random() < gaps else value))
    return hourly_grid(points, site="synthetic-site", metric="patients_waiting")


class Features(unittest.TestCase):
    def test_features_never_read_after_the_origin(self):
        from ml.classical.boosting import FEATURES, features

        window = tuple(float(i) for i in range(168))
        names = dict(zip(FEATURES, features(window, 1, START)))
        self.assertEqual(names["last"], 167.0)
        self.assertEqual(names["target_minus_24"], 167.0 - 23)
        self.assertEqual(names["target_minus_168"], 167.0 - 167)
        far = dict(zip(FEATURES, features(window, 30, START)))
        self.assertTrue(math.isnan(far["target_minus_24"]))
        short = dict(zip(FEATURES, features(window[-24:], 3, START)))
        self.assertTrue(math.isnan(short["target_minus_168"]))
        self.assertFalse(math.isnan(short["lag_12"]))

    def test_gaps_stay_missing_and_calendar_uses_toronto_time(self):
        from ml.classical.boosting import FEATURES, features

        window = (None,) * 20 + (4.0, None, 6.0)
        origin = datetime(2026, 7, 1, 4, tzinfo=UTC)
        names = dict(zip(FEATURES, features(window, 3, origin)))
        self.assertTrue(math.isnan(names["lag_1"]))
        self.assertEqual(names["mean_3"], 5.0)
        self.assertEqual(names["missing_24"], 24 - 2)
        self.assertEqual(names["origin_hour"], 0)
        self.assertEqual(names["target_hour"], 3)
        self.assertEqual(names["target_weekday"], 2)


class Harness(unittest.TestCase):
    def test_rolling_origin_passes_the_origin_to_trained_models(self):
        series = hourly_grid([(START + i * HOUR, float(i)) for i in range(60)], site="s", metric="m")
        table = {(o, 1): Prediction(float(o)) for o in range(30, 40)}
        rows, _ = rolling_origin(series, {"table": by_origin(table)}, (1,), range(30, 40), context=24)
        self.assertEqual([r.prediction.q50 for r in rows], [float(o) for o in range(30, 40)])
        rows, abstentions = rolling_origin(series, {"table": by_origin(table)}, (1,), range(40, 42), context=24)
        self.assertEqual((rows, abstentions), ([], {"table": 2}))

    def test_complete_origins_follow_the_gap_free_rule(self):
        values = [1.0] * 100
        values[50] = None
        series = hourly_grid([(START + i * HOUR, v) for i, v in enumerate(values)], site="s", metric="m")
        kept = complete_origins(series, range(20, 90), 24)
        self.assertEqual(kept, [o for o in range(23, 90) if not 50 <= o <= 73])


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class Boosting(unittest.TestCase):
    def setUp(self):
        from ml.classical.boosting import QuantileBoosting

        self.model = QuantileBoosting(max_rounds=200, patience=30)
        self.series = cycle()
        self.splits = temporal_split(len(self.series.values), purge=24)

    def test_test_forecasts_ignore_values_after_their_origin(self):
        table, info = self.model.fit_predict(self.series, self.splits, (1, 6), 168)
        cut = self.splits["test"].start + 40
        values = list(self.series.values)
        values[cut + 1:] = [999.0] * (len(values) - cut - 1)
        changed = type(self.series)(self.series.site, self.series.metric, self.series.start, tuple(values))
        other, _ = self.model.fit_predict(changed, self.splits, (1, 6), 168)
        for (origin, horizon), prediction in table.items():
            if origin <= cut:
                self.assertEqual(other[(origin, horizon)], prediction)
        self.assertEqual(set(info["rounds"]), {1, 6})

    def test_quantiles_are_ordered_non_negative_and_beat_persistence(self):
        table, info = self.model.fit_predict(self.series, self.splits, (6,), 168)
        self.assertTrue(table)
        errors, naive = [], []
        for (origin, horizon), p in table.items():
            self.assertTrue(0.0 <= p.q10 <= p.q50 <= p.q90)
            actual = self.series.values[origin + horizon]
            if actual is not None:
                errors.append(abs(p.q50 - actual))
                naive.append(abs(self.series.values[origin] - actual))
        self.assertLess(sum(errors) / len(errors), 0.7 * sum(naive) / len(naive))
        self.assertGreater(info["validation"][6]["n"], 100)
        self.assertGreater(info["model_bytes"], 0)

    def test_counts_near_zero_never_go_negative(self):
        rng = random.Random(3)
        points = [(START + h * HOUR, float(rng.choice((0, 0, 0, 1, 2)))) for h in range(40 * 24)]
        series = hourly_grid(points, site="s", metric="patients_waiting")
        table, _ = self.model.fit_predict(series, temporal_split(len(series.values), purge=24), (3,), 168)
        self.assertTrue(all(p.q10 >= 0.0 for p in table.values()))

    def test_too_short_history_abstains_instead_of_guessing(self):
        series = hourly_grid([(START + h * HOUR, 5.0) for h in range(90)], site="s", metric="m")
        table, info = self.model.fit_predict(series, temporal_split(90, purge=24), (24,), 168)
        self.assertEqual(table, {})
        self.assertIsNone(info["validation"][24])
        sparse = hourly_grid([(START + h * HOUR, 5.0 if h > 560 else None) for h in range(800)], site="s",
                             metric="m")
        table, info = self.model.fit_predict(sparse, temporal_split(800, purge=24), (1,), 168)
        self.assertEqual((table, info["validation"][1]), ({}, None))
        result = evaluate(sparse, (1,), 168, learners={"lightgbm": self.model})
        self.assertEqual(result["abstentions"]["lightgbm"], len(temporal_split(800, purge=1)["test"]))
        self.assertEqual(result["versus_champion"], [])

    def test_purge_shorter_than_the_horizon_is_refused(self):
        splits = {"train": range(0, 600), "validation": range(601, 900), "test": range(901, 1100)}
        with self.assertRaises(ValueError):
            self.model.fit_predict(self.series, splits, (1, 24), 168)

    def test_calibration_widens_intervals_learned_on_the_second_validation_half(self):
        from ml.classical.boosting import QuantileBoosting, conformal_margin, widen

        self.assertEqual(conformal_margin([0.5, -1.0, 2.0, 0.0], coverage=0.5), 0.5)
        self.assertEqual(conformal_margin([1.0, 3.0], coverage=0.9), 3.0)
        self.assertEqual(widen(Prediction(5.0, 4.0, 6.0), -2.0), Prediction(5.0, 5.0, 5.0))
        self.assertEqual(widen(Prediction(1.0, 0.5, 2.0), 1.0), Prediction(1.0, 0.0, 3.0))
        calibrated, info = self.model.fit_predict(self.series, self.splits, (6,), 168)
        raw, _ = QuantileBoosting(max_rounds=200, patience=30, calibrate=False).fit_predict(
            self.series, self.splits, (6,), 168)
        check = info["validation"][6]
        self.assertEqual(check["first_origin"], self.splits["validation"].start + len(self.splits["validation"]) // 2)
        margin = check["margin"]
        for key, p in calibrated.items():
            self.assertEqual(p.q50, raw[key].q50)
            self.assertAlmostEqual(p.q90, max(p.q50, raw[key].q90 + margin))

    def test_cli_trains_on_labelled_synthetic_series(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(backtest_main(["--synthetic", "--models", "lightgbm", "--horizons", "1,6",
                                            "--out", tmp]), 0)
            report = json.loads((Path(tmp) / "backtest.json").read_text(encoding="utf-8"))
            result = report["results"][0]
            self.assertEqual(report["availability"], "synthetic")
            self.assertIn("lightgbm", result["learners"])
            self.assertEqual({v["model"] for v in result["versus_champion"]}, {"lightgbm"})
            self.assertTrue(any(s["model"] == "lightgbm" for s in result["scores"]))
            self.assertIn("lightgbm", (Path(tmp) / "backtest.md").read_text(encoding="utf-8"))
        with self.assertRaises(SystemExit):
            backtest_main(["--synthetic", "--models", "inconnu", "--out", "unused"])
