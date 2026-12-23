"""F21, T08 et T09 : alerte expérimentale de dépassement, sur exemples calculés à la main et séries synthétiques."""
import copy
import json
import math
import random
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ml.evaluation.backtest import Prediction, Series, temporal_split

try:
    import lightgbm  # noqa: F401
except ImportError:
    lightgbm = None

START = datetime(2026, 1, 5, tzinfo=UTC)


def occupancy(days=60, seed=5, gaps=0.02):
    """Occupation synthétique : cycle quotidien autour de 88 %, bruit, quelques trous, des passages au-delà de 100 %."""
    rng = random.Random(seed)
    values = []
    for h in range(days * 24):
        level = 88 + 14 * math.sin(2 * math.pi * ((h % 24) - 8) / 24) + rng.gauss(0, 5)
        values.append(None if rng.random() < gaps else float(round(level)))
    return Series("synthetic-site", "occupancy_pct", START, tuple(values))


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class Scores(unittest.TestCase):
    def test_brier_matches_a_hand_calculation(self):
        from ml.evaluation.alert import brier

        # Écarts 0,2, 0,5, 0,1 et 1, au carré : (0,04 + 0,25 + 0,01 + 1) / 4 = 0,325.
        self.assertAlmostEqual(brier([0.8, 0.5, 0.1, 0.0], [1, 0, 0, 1]), 0.325, places=12)

    def test_average_precision_groups_equal_probabilities(self):
        from ml.evaluation.alert import average_precision

        # Paliers : 0,9 (1 sur 1), 0,5 (2 sur 3), 0,1 (2 sur 4). Aire : 1/2 puis 1/2 de 2/3.
        self.assertAlmostEqual(average_precision([0.9, 0.5, 0.5, 0.1], [1, 1, 0, 0]), 0.5 + 0.5 * 2 / 3)
        self.assertAlmostEqual(average_precision([0.3] * 4, [1, 0, 0, 0]), 0.25)
        self.assertIsNone(average_precision([0.3], [0]))

    def test_reliability_bins_keep_counts_and_edges(self):
        from ml.evaluation.alert import reliability, reliability_summary

        table = reliability([0.0, 0.3, 0.35, 1.0], [0, 0, 1, 1])
        self.assertEqual([(b["from"], b["n"], b["observed"]) for b in table],
                         [(0.0, 1, 0.0), (0.3, 2, 0.5), (0.9, 1, 1.0)])
        summary = reliability_summary([0.0, 0.3, 0.35, 1.0], [0, 0, 1, 1])
        self.assertAlmostEqual(summary["gap"], 2 / 4 * (0.5 - 0.325))
        self.assertAlmostEqual(summary["announced_over_observed"], 1.65 / 2)

    def test_alert_counts_separate_false_alarms_and_onsets(self):
        from ml.evaluation.alert import alert_counts

        counts = alert_counts([1, 1, 0, 0, 1], [1, 0, 1, 0, 1], [1, 0, 0, 0, 0])
        self.assertEqual((counts["hits"], counts["false_positives"], counts["missed"]), (2, 1, 1))
        self.assertAlmostEqual(counts["recall"], 2 / 3)
        self.assertAlmostEqual(counts["false_positive_rate"], 1 / 2)
        self.assertEqual((counts["onsets"], counts["onsets_detected"]), (2, 1))

    def test_threshold_maximises_f1_and_prefers_fewer_alerts(self):
        from ml.evaluation.alert import choose_threshold

        self.assertEqual(choose_threshold([0.1, 0.2, 0.6, 0.9], [0, 0, 1, 1]), 0.6)
        self.assertIsNone(choose_threshold([0.4, 0.5], [0, 0]))

    def test_probability_from_quantiles_hits_its_anchors(self):
        from ml.evaluation.alert import probability_above

        self.assertAlmostEqual(probability_above(Prediction(100.0, 80.0, 130.0)), 0.5)
        self.assertAlmostEqual(probability_above(Prediction(90.0, 80.0, 100.0)), 0.1)
        self.assertAlmostEqual(probability_above(Prediction(110.0, 100.0, 140.0)), 0.9)
        self.assertEqual(probability_above(Prediction(100.0, 100.0, 100.0)), 0.0)
        self.assertEqual(probability_above(Prediction(101.0, 101.0, 101.0)), 1.0)


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class Outcomes(unittest.TestCase):
    def test_exceeding_is_strict_and_unknown_stays_unknown(self):
        from ml.evaluation.alert import exceeds

        self.assertEqual([exceeds(v) for v in (0.0, 100.0, 100.1, 157.0)], [False, False, True, True])
        self.assertIsNone(exceeds(None))

    def test_missing_origins_and_targets_are_left_out(self):
        from ml.evaluation.alert import cases

        values = [90.0] * 40
        values[30], values[33], values[36] = None, 100.0, 114.0
        series = Series("s", "occupancy_pct", START, tuple(values))
        found = cases(series, range(25, 40), 1)
        # Origine 30 absente, cible 30 absente (origine 29), cible 40 hors de la série (origine 39).
        self.assertEqual(found.origins.tolist(), [o for o in range(25, 39) if o not in (29, 30)])
        self.assertEqual([int(o) for o, y in zip(found.origins, found.outcomes) if y], [35])
        self.assertEqual([int(o) for o, c in zip(found.origins, found.current) if c], [36])

    def test_rare_groups_fall_back_to_the_overall_frequency(self):
        import numpy as np

        from ml.evaluation.alert import MIN_GROUP, frequencies

        groups = np.array([0] * MIN_GROUP + [1] * 3)
        outcomes = np.array([1] * 6 + [0] * (MIN_GROUP - 6) + [1] * 3)
        given = frequencies(groups, outcomes)([0, 1, 7])
        self.assertAlmostEqual(given[0], 6 / MIN_GROUP)
        self.assertAlmostEqual(given[1], 9 / (MIN_GROUP + 3))
        self.assertAlmostEqual(given[2], 9 / (MIN_GROUP + 3))


class Rule(unittest.TestCase):
    @unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
    def test_every_condition_can_refuse_the_alert(self):
        from ml.evaluation.alert import decide

        good = {"brier_diff_ci": (-0.05, -0.01), "n": 500, "exceedances": 150, "exceedance_days": 15, "calm_days": 20,
                "reliability": {"gap": 0.03, "announced_over_observed": 1.05}, "threshold": 0.4}
        self.assertEqual(decide(good), [])
        for change in ({"brier_diff_ci": (-0.05, 0.0)}, {"brier_diff_ci": None}, {"exceedances": 99},
                       {"exceedances": 401}, {"exceedance_days": 9}, {"calm_days": 9}, {"threshold": None},
                       {"reliability": {"gap": 0.061, "announced_over_observed": 1.0}},
                       {"reliability": {"gap": 0.01, "announced_over_observed": 0.7}},
                       {"reliability": {"gap": 0.01, "announced_over_observed": None}}):
            self.assertEqual(len(decide({**good, **change})), 1, change)


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class Protocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from ml.evaluation.alert import PURGE, choose

        cls.series = occupancy()
        cls.splits = temporal_split(len(cls.series.values), purge=PURGE)
        cls.choices = choose([cls.series])

    def altered(self, since):
        values = self.series.values[:since] + (180.0,) * (len(self.series.values) - since)
        return Series(self.series.site, self.series.metric, self.series.start, values)

    def test_choices_never_depend_on_the_test(self):
        from ml.evaluation.alert import choose

        self.assertEqual(choose([self.altered(self.splits["test"].start)]), self.choices)
        self.assertTrue(all(e["threshold"] is not None for e in self.choices["entries"]))
        # Témoin : une valeur de validation modifiée change bien les choix.
        self.assertNotEqual(choose([self.altered(self.splits["test"].start - 60)]), self.choices)

    def test_probabilities_ignore_values_after_their_origin(self):
        from ml.evaluation.alert import before_test, cases, model_probabilities, simple_probabilities

        cut = self.splits["test"].start + 50
        for approach in ("classifier", "quantiles"):
            found = []
            for series in (self.series, self.altered(cut + 1)):
                past = before_test(series, self.splits)
                learn = cases(past, range(0, self.splits["validation"].stop), 3)
                asked = cases(series, range(self.splits["test"].start, cut - 2), 3)
                found.append([model_probabilities(past, self.splits, 3, approach, 40, learn, asked).tolist(),
                              {k: v.tolist() for k, v in simple_probabilities(learn, asked).items()}])
            self.assertEqual(found[0], found[1])
            self.assertTrue(all(0.0 <= p <= 1.0 for p in found[0][0]))

    def test_judgement_reports_every_required_measure(self):
        from ml.evaluation.alert import SIMPLE, judge

        results = judge([self.series], self.choices)
        self.assertEqual([r["horizon"] for r in results], [1, 3, 6])
        for r in results:
            self.assertEqual(set(r["brier"]), {*SIMPLE, "lightgbm"})
            self.assertEqual(sum(b["n"] for b in r["reliability"]["bins"]), r["n"])
            self.assertEqual(r["alert"]["hits"] + r["alert"]["missed"], r["exceedances"])
            self.assertAlmostEqual(r["brier_diff"], r["brier"]["lightgbm"] - r["brier"][r["champion"]])
            self.assertEqual(r["candidate"], not r["refusals"])

    def test_a_rule_changed_after_the_choices_is_refused(self):
        from ml.evaluation.alert import judge

        changed = copy.deepcopy(self.choices)
        changed["rule"]["max_reliability_gap"] = 0.5
        with self.assertRaises(ValueError):
            judge([self.series], changed)

    def test_no_model_is_judged_without_enough_exceedances(self):
        from ml.evaluation.alert import choose

        calm = Series("s", "occupancy_pct", START, (80.0,) * 1440)
        with self.assertRaises(ValueError):
            choose([calm])
        choices = choose([self.series, calm])
        self.assertTrue(all(e["champion"] is None for e in choices["entries"] if e["site"] == "s"))


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class Command(unittest.TestCase):
    def test_the_test_is_read_once_after_the_choices(self):
        from ml.evaluation.alert import main
        from ml.evaluation.run_backtest import SITES

        series = occupancy()
        with tempfile.TemporaryDirectory() as tmp:
            archive, out = Path(tmp) / "a.csv", Path(tmp) / "out"
            lines = ["ts,facility_id,occ_pct"]
            for i, value in enumerate(series.values):
                stamp = (datetime(2026, 1, 5) + timedelta(hours=i)).isoformat(timespec="minutes")
                lines.append(f"{stamp},{SITES[0]},{'' if value is None else int(value)}")
            archive.write_text("\n".join(lines) + "\n", encoding="utf-8")
            command = ["--archives", f"boussole={archive}", "--out", str(out)]
            with self.assertRaises(SystemExit):
                main(["choose", *command])
            command.append("--allow-real-data")
            with self.assertRaises(SystemExit):
                main(["judge", *command])
            self.assertEqual(main(["choose", *command]), 0)
            self.assertEqual(main(["judge", *command]), 0)
            report = json.loads((out / "resultats.json").read_text(encoding="utf-8"))
            self.assertEqual((report["availability"], report["activated"]), ("reconstructed", False))
            with self.assertRaises(SystemExit):
                main(["choose", *command])
            archive.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                main(["judge", *command])


if __name__ == "__main__":
    unittest.main()
