"""T09, F16 et F17 : backtest rolling-origin sans fuite, métriques appariées, calibration, porte G1 du worker."""
import math
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from ml.baselines.hospital import CURRENT
from ml.evaluation.backtest import (BASELINES, Prediction, Row, block_bootstrap_ci, conformal_intervals, hourly_grid,
                                    paired, pinball, precomputed, reachable, rolling_origin, score,
                                    seasonal_scale, temporal_split)
from ml.evaluation.run_backtest import (NeuralBatch, evaluate, local_to_utc, main as backtest_main, merge_points,
                                        synthetic_series)
from services.forecasting.worker import SHADOWS, GateClosed, gate

START = datetime(2026, 1, 5, tzinfo=UTC)
HOUR = timedelta(hours=1)


class GridAndSplits(unittest.TestCase):
    def test_grid_keeps_gaps_and_rejects_misaligned_points(self):
        points = [(START, 5), (START + HOUR, None), (START + 3 * HOUR, 0), (START + 4 * HOUR + timedelta(minutes=25), 9)]
        series = hourly_grid(points, site="s", metric="patients_waiting")
        self.assertEqual(series.values, (5.0, None, None, 0.0, None))
        self.assertAlmostEqual(series.coverage, 0.4)

    def test_splits_are_disjoint_with_purge(self):
        splits = temporal_split(1000, purge=24)
        self.assertEqual(splits["train"], range(0, 576))
        self.assertEqual(splits["validation"], range(600, 776))
        self.assertEqual(splits["test"], range(800, 976))
        with self.assertRaises(ValueError):
            temporal_split(10, train=0.9, validation=0.2)

    def test_local_time_ambiguity_is_excluded(self):
        zone = ZoneInfo("America/Toronto")
        self.assertIsNone(local_to_utc("2026-11-01T01:00", zone))
        self.assertIsNone(local_to_utc("2026-03-08T02:00", zone))
        self.assertEqual(local_to_utc("2026-12-03T23:00", zone), datetime(2026, 12, 4, 4, tzinfo=UTC))


class RollingOrigin(unittest.TestCase):
    def test_models_never_see_the_target(self):
        values = tuple(float(i) for i in range(300))
        series = hourly_grid([(START + i * HOUR, v) for i, v in enumerate(values)], site="s", metric="m")
        seen = []

        def spy(context, horizon):
            seen.append((context[-1], horizon))
            return Prediction(context[-1])

        rows, _ = rolling_origin(series, {"spy": spy}, (1, 3), range(200, 210), context=24)
        self.assertEqual(len(rows), 20)
        for row in rows:
            self.assertEqual(row.actual, row.origin + row.horizon)
        self.assertTrue(all(last <= 209 for last, _ in seen))

    def test_baselines_abstain_without_reference_and_pairing_uses_same_targets(self):
        values = [10.0] * 200
        values[196 - 21] = None  # référence journalière de l'origine 196 à +3 h
        series = hourly_grid([(START + i * HOUR, v) for i, v in enumerate(values)], site="s", metric="m")
        rows, abstentions = rolling_origin(series, BASELINES, (3,), [196], context=168)
        self.assertEqual(abstentions, {"daily-naive-v1": 1})
        common = paired(rows, list(BASELINES))
        self.assertEqual(common, [])
        common = paired(rows, ["persistence-v1", "weekly-naive-v1"])
        self.assertEqual({r.model for r in common}, {"persistence-v1", "weekly-naive-v1"})

    def test_t08_scores_pinball_and_relative_mae(self):
        rows = [Row(0, 1, "m", Prediction(32, 30, 35), 35), Row(1, 1, "m", Prediction(18, 17, 19), 16),
                Row(2, 1, "m", Prediction(9), 10)]
        ref = [Row(i, 1, "persistence-v1", Prediction(r.actual + 4), r.actual) for i, r in enumerate(rows)]
        result = {s.model: s for s in score(rows + ref, scale=2.0)}
        m = result["m"]
        self.assertEqual((m.n, m.mae, m.rmse), (3, 2, math.sqrt(14 / 3)))
        self.assertAlmostEqual(m.bias, -2 / 3)
        self.assertEqual((m.interval_n, m.coverage, m.width), (2, 0.5, 3.5))
        self.assertEqual(m.mase, 1.0)
        self.assertEqual(m.relative_mae, 0.5)
        self.assertAlmostEqual(pinball(Prediction(10, 8, 12), 11), (0.1 * 3 + 0.5 * 1 + 0.1 * 1) / 3)
        self.assertEqual(seasonal_scale([1, None, 3, 5], period=2), 2)  # seule la paire (3, 1) est observée

    def test_conformal_bounds_learned_on_validation_only(self):
        validation = [Row(i, 1, "persistence-v1", Prediction(10), 10 + d) for i, d in enumerate(range(-5, 6))]
        model = conformal_intervals(BASELINES["persistence-v1"], validation, coverage=0.8)
        self.assertEqual(model.bounds, {1: (-4, 4)})  # rangs symétriques malgré l'arrondi binaire
        out = model([None, 7.0], 1)
        self.assertEqual((out.q10, out.q50, out.q90), (3.0, 7.0, 11.0))
        self.assertEqual(model([1.0], 6), Prediction(1.0))
        with self.assertRaises(ValueError):
            Prediction(5, 6, 7)

    def test_bootstrap_is_deterministic_and_requires_enough_blocks(self):
        diffs = [math.sin(i / 3) for i in range(200)]
        self.assertEqual(block_bootstrap_ci(diffs), block_bootstrap_ci(diffs))
        low, high = block_bootstrap_ci(diffs)
        self.assertLess(low, high)
        self.assertIsNone(block_bootstrap_ci(diffs[:30]))

    def test_precomputed_model_answers_from_batches_on_the_same_windows(self):
        values = [float(i % 24) for i in range(240)]
        values[215] = None
        series = hourly_grid([(START + i * HOUR, v) for i, v in enumerate(values)], site="s", metric="m")
        calls = []

        def batch(windows, horizon):
            calls.append((len(windows), horizon))
            return [None if any(v is None for v in w) else Prediction(w[-1] + horizon) for w in windows]

        origins = range(200, 230)
        model = precomputed(batch, series, origins, (1, 3), context=24)
        self.assertEqual(calls, [(29, 1), (29, 3)])  # l'origine 215 n'est pas observée
        rows, abstentions = rolling_origin(series, {"lot": model}, (1, 3), origins, context=24)
        # Les fenêtres des origines 216 à 229 contiennent le trou de 215 : 14 abstentions par horizon.
        self.assertEqual(abstentions, {"lot": 2 * 14})
        self.assertTrue(all(r.prediction.q50 == r.origin % 24 + r.horizon for r in rows))
        with self.assertRaises(KeyError):
            model(tuple(values[:24]), 1)

    def test_merge_keeps_one_copy_fills_gaps_and_drops_conflicts(self):
        a, b, c = (START + i * HOUR for i in range(3))
        first = {"s": {a: 4.0, b: None, c: 7.0}}
        second = {"s": {a: 4.0, b: 5.0, c: 8.0, c + HOUR: 0.0}}
        merged, stats = merge_points([first, second], ["s"])
        self.assertEqual(merged["s"], {a: 4.0, b: 5.0, c: None, c + HOUR: 0.0})
        self.assertEqual(stats["s"], {"overlap_hours": 3, "conflicts": 1})

    def test_neural_batch_maps_quantiles_and_keeps_abstentions(self):
        challenger = type("Fixture", (), {"quantiles": lambda self, windows, horizon: [(1.0, 2.0, 3.0), None]})()
        batch = NeuralBatch(challenger)
        out = batch([(1.0,), (None,)], 3)
        self.assertEqual(out, [Prediction(2.0, 1.0, 3.0), None])
        self.assertEqual(batch.windows, 2)

    def test_cli_merges_archives_of_both_formats(self):
        with tempfile.TemporaryDirectory() as tmp:
            github, boussole = Path(tmp, "g.csv"), Path(tmp, "b.csv")
            rows = [f"2026-01-{1 + h // 24:02d}T{h % 24:02d}:00" for h in range(24 * 12)]
            github.write_text("ts_local,facility_id,waiting\n" + "".join(
                f"{t},51218394,{i % 9}\n" for i, t in enumerate(rows[100:])), encoding="utf-8")
            boussole.write_text("ts,facility_id,waiting\n" + "".join(
                f"{t},51218394,{i % 9}\n" for i, t in enumerate(rows[:120])), encoding="utf-8")
            self.assertEqual(backtest_main(["--archives", f"github={github}", f"boussole={boussole}",
                                            "--allow-real-data", "--out", tmp]), 0)
            text = Path(tmp, "backtest.md").read_text(encoding="utf-8")
            self.assertIn("51218394 (20 heures en double, 20 conflit(s))", text)
            self.assertIn("**reconstructed**", text)
            with self.assertRaises(SystemExit):
                backtest_main(["--archives", f"inconnu={github}", "--allow-real-data", "--out", tmp])

    def test_short_context_and_long_horizons_keep_the_methods_that_can_answer(self):
        series = synthetic_series()["synthetic-site"]
        short = evaluate(series, (1, 6), 24)
        self.assertEqual({s["model"].split("+")[0] for s in short["scores"]}, {"persistence-v1", "daily-naive-v1"})
        self.assertEqual({v for v in short["champion_validation"]}, {1, 6})
        far = evaluate(series, (1, 48), 168)
        at_48 = {s["model"].split("+")[0] for s in far["scores"] if s["horizon"] == 48}
        self.assertEqual(at_48, {"persistence-v1", "weekly-naive-v1"})
        self.assertIn(1, {s["horizon"] for s in far["scores"]})
        self.assertTrue(reachable(BASELINES["weekly-naive-v1"], 1, 168))
        self.assertFalse(reachable(BASELINES["weekly-naive-v1"], 1, 72))
        self.assertFalse(reachable(BASELINES["daily-naive-v1"], 25, 168))

    def test_cli_refuses_real_archive_without_decision(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(SystemExit):
            csv_path = Path(tmp, "a.csv")
            csv_path.write_text("ts_local,facility_id,waiting\n", encoding="utf-8")
            backtest_main(["--csv", str(csv_path), "--out", tmp])

    def test_cli_runs_on_labelled_synthetic_series(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(backtest_main(["--synthetic", "--out", tmp]), 0)
            text = Path(tmp, "backtest.md").read_text(encoding="utf-8")
            self.assertIn("**synthetic**", text)
            self.assertIn("weekly-naive-v1+conformal80", text)


class ForecastGate(unittest.TestCase):
    def test_gate_requires_flag_and_documented_decision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(GateClosed, "disabled"):
                gate({"forecasting": {"enabled": False}}, root)
            with self.assertRaisesRegex(GateClosed, "decision"):
                gate({"forecasting": {"enabled": True, "g1_decision": "docs/decisions/g1.md"}}, root)
            (root / "docs/decisions").mkdir(parents=True)
            (root / "docs/decisions/g1.md").write_text("Décision G1", encoding="utf-8")
            models, horizons = gate({"forecasting": {"enabled": True, "g1_decision": "docs/decisions/g1.md",
                                                     "horizons": [1, 3]}}, root)
            self.assertEqual(horizons, [1, 3])
            with self.assertRaisesRegex(GateClosed, "unsupported"):
                gate({"forecasting": {"enabled": True, "g1_decision": "docs/decisions/g1.md",
                                      "models": ["chronos2"]}}, root)

    def test_repository_registry_opens_only_with_its_documented_decision(self):
        import json

        root = Path(__file__).resolve().parents[1]
        registry = json.loads((root / "config/sources.yaml").read_text(encoding="utf-8"))
        models, horizons = gate(registry, root)
        self.assertEqual((models, horizons), (list(CURRENT), [1, 3, 6]))
        self.assertEqual(registry["forecasting"]["shadow_models"], list(SHADOWS))
        with tempfile.TemporaryDirectory() as elsewhere, self.assertRaisesRegex(GateClosed, "decision"):
            gate(registry, Path(elsewhere))


if __name__ == "__main__":
    unittest.main()
