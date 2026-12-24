"""T05 et T09 : modèle commun à toutes les urgences, sur séries synthétiques, sans base ni réseau."""
import math
import random
import unittest
from datetime import UTC, datetime, timedelta

import numpy as np

from ml.evaluation.backtest import hourly_grid, temporal_split

try:
    import lightgbm
except ImportError:
    lightgbm = None
else:
    from ml.classical import common
    from ml.classical.boosting import FEATURES, QuantileBoosting, design
    from ml.evaluation import common_model
    from ml.evaluation.replay import replay

START = datetime(2026, 1, 5, tzinfo=UTC)
HOUR = timedelta(hours=1)
FAST = {"max_rounds": 30, "patience": 10, "params": {"num_leaves": 15, "min_data_in_leaf": 20, "num_threads": 1}}
CONTEXT = 48


def cycle(site="a", days=30, seed=11, start=START, level=20, until=None):
    """Cycle quotidien d'une urgence. `until` remplace tout ce qui suit cet instant par une valeur absurde."""
    rng = random.Random(seed)
    points = []
    for h in range(days * 24):
        stamp = start + h * HOUR
        hour = (stamp - START) // HOUR
        value = max(0.0, round(level * (1 + 0.45 * math.sin(2 * math.pi * (hour % 24) / 24) + rng.gauss(0, 0.1))))
        points.append((stamp, 9999.0 if until and stamp >= until else value))
    return hourly_grid(points, site=site, metric="patients_waiting")


def ranges(series):
    cut = temporal_split(len(series.values), purge=24)
    return cut["train"], cut["validation"], cut["test"]


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class CommonModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.own = {"a": cycle("a"), "b": cycle("b", seed=12, level=8)}
        cls.others = {"c": cycle("c", seed=13, level=60), "d": cycle("d", seed=14, days=20, start=START + 240 * HOUR)}
        cls.train, cls.validation, cls.test = ranges(cls.own["a"])
        cls.fitted, cls.info = common_model.learn(cls.own, cls.others, (cls.train, cls.validation), (1, 6), CONTEXT,
                                                  **FAST)

    def outputs(self, own, others, name):
        fitted, _ = common_model.learn(own, others, (self.train, self.validation), (6,), CONTEXT, **FAST)
        return common_model.forecasts(self.own["a"], fitted, self.test[:12], (6,), name, CONTEXT)

    def test_local_recipe_is_the_service_model(self):
        service = QuantileBoosting(max_rounds=30, patience=10)
        for site, series in self.own.items():
            expected = service.fit_horizon(series, self.train, self.validation, 6, CONTEXT)
            rows, _, kept = design(series, self.test, 6, CONTEXT)
            lasts = [series.values[o] for o in kept]
            found = self.fitted[site, 6][common.LOCAL]
            self.assertEqual(found.predict(rows, lasts), expected.predict(rows, lasts))
            self.assertEqual(found.margin, expected.margin)
            for key in ("n", "mae", "pinball", "raw_coverage", "margin"):
                self.assertEqual(found.validation[key], expected.validation[key])

    def test_the_test_period_never_reaches_any_recipe(self):
        # Toute valeur postérieure au début du test devient absurde, chez les hôpitaux suivis comme chez les autres.
        limit = START + self.test.start * HOUR
        own = {"a": cycle("a", until=limit), "b": cycle("b", seed=12, level=8, until=limit)}
        others = {"c": cycle("c", seed=13, level=60, until=limit),
                  "d": cycle("d", seed=14, days=20, start=START + 240 * HOUR, until=limit)}
        for name in (common.LOCAL, *common_model.COMPARED):
            with self.subTest(name):
                self.assertEqual(self.outputs(own, others, name), self.outputs(self.own, self.others, name))
        # Témoin : une absurdité placée dans la validation d'une autre urgence change bien le modèle commun.
        early = START + (self.validation.start + 5) * HOUR
        moved = {**self.others, "c": cycle("c", seed=13, level=60, until=early)}
        self.assertNotEqual(self.outputs(self.own, moved, "commun"), self.outputs(self.own, self.others, "commun"))
        self.assertEqual(self.outputs(self.own, moved, common.LOCAL), self.outputs(self.own, self.others, common.LOCAL))

    def test_a_later_archive_stops_at_the_same_date(self):
        rows = common.site_rows(self.others["d"], START, self.validation.stop, 6, CONTEXT)
        self.assertEqual(rows.origins[0], 240)
        self.assertEqual(rows.origins[-1], self.validation.stop - 1)
        self.assertEqual(rows.last[0], self.others["d"].values[0])
        half = hourly_grid([(START + HOUR / 2, 1.0)], site="e", metric="patients_waiting")
        with self.assertRaises(ValueError):
            common.site_rows(half, START, 10, 1, CONTEXT)

    def test_scale_makes_hospitals_comparable(self):
        series = self.own["a"]
        ten = hourly_grid([(series.at(i), v * 10) for i, v in enumerate(series.values)], site="z", metric=series.metric)
        small, scale = common.rescale(design(series, range(60, 90), 3, CONTEXT)[0])
        large, wide = common.rescale(design(ten, range(60, 90), 3, CONTEXT)[0])
        np.testing.assert_allclose(small[:, :-1], large[:, :-1], rtol=1e-12)
        np.testing.assert_allclose(wide, 10 * scale)
        untouched = [FEATURES.index(n) for n in ("missing_24", "target_hour", "target_weekday", "origin_hour")]
        np.testing.assert_array_equal(small[:, untouched], design(series, range(60, 90), 3, CONTEXT)[0][:, untouched])
        # Une urgence presque vide ne divise jamais par moins de 1.
        empty = np.zeros((1, len(FEATURES)))
        self.assertEqual(common.rescale(empty)[1][0], 1.0)

    def test_recipes_are_built_from_their_parts(self):
        rows, _, kept = design(self.own["a"], self.test, 6, CONTEXT)
        recipes = self.fitted["a", 6]
        alone, shared = (recipes[name].part.deltas(rows) for name in (common.LOCAL, "commun"))
        for a, b, m in zip(alone, shared, recipes["moyenne"].part.deltas(rows)):
            np.testing.assert_allclose(m, (a + b) / 2)
        self.assertIs(recipes["ajuste"].part.base, recipes["commun"].part)
        for name in (common.LOCAL, *common.RECIPES):
            for p in recipes[name].predict(rows, [self.own["a"].values[o] for o in kept]):
                self.assertTrue(0 <= p.q10 <= p.q50 <= p.q90)
        self.assertEqual(self.info[6]["sites"], 4)

    def test_measure_compares_every_recipe_on_the_same_targets(self):
        result = common_model.measure(self.own, self.others, (1, 6), CONTEXT, **FAST)
        self.assertEqual({c["variant"] for c in result["cases"]}, set(common_model.COMPARED))
        self.assertEqual(len(result["cases"]), 2 * 2 * 2 * 4)
        for key in {(c["site"], c["mode"], c["horizon"]) for c in result["cases"]}:
            same = [c for c in result["cases"] if (c["site"], c["mode"], c["horizon"]) == key]
            self.assertEqual(len({(c["n"], c["full_mae"]) for c in same}), 1)
        self.assertEqual(result["splits"]["test"], [self.test.start, self.test.stop])

    def test_followed_hospitals_must_share_their_period(self):
        with self.assertRaises(ValueError):
            common_model.learn({"a": self.own["a"], "b": cycle("b", days=29)}, {}, (self.train, self.validation), (1,),
                               CONTEXT, **FAST)

    def test_archives_are_cut_at_their_publication(self):
        series = self.others["c"]
        cut = common_model.known_at(series, series.at(100))
        self.assertEqual(len(cut.values), 99)
        self.assertIsNone(common_model.known_at(series, series.start))

    def test_replay_refuses_a_model_that_saw_the_period(self):
        late = common_model.Replayed(self.fitted, "patients_waiting", "commun", START + HOUR)
        fine = common_model.Replayed(self.fitted, "patients_waiting", common.LOCAL, START)
        with self.assertRaises(ValueError):
            replay(None, fine, (), (1,), START, START + HOUR, others={"commun": late})


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class Rule(unittest.TestCase):
    def reports(self, validation, test, verdicts, replayed=None, replay_verdicts=("égal",)):
        """Rapports minimaux : `commun` porte les valeurs données, les deux autres recettes restent en retrait."""
        def ratio(name, value):
            return value if name == "commun" else 1.2

        def case(name, value, label, **more):
            return {"variant": name, "site": "a", "horizon": 1, "ratio": ratio(name, value), "verdict": label, **more}

        archives = [{"metric": "m", "validation": [{"variant": n, "ratio": ratio(n, validation)}
                                                    for n in common_model.COMPARED],
                     "cases": [case(n, test, v, mode=mode) for n in common_model.COMPARED for v in verdicts
                               for mode in common_model.MODES]}]
        extra = {"persistence_ratio": 0.9, "full_persistence_ratio": 1.0, "coverage": 0.8, "full_coverage": 0.7}
        replays = [] if replayed is None else [{"metric": "m", "cases": [
            case(n, replayed, v, **extra) for n in common_model.COMPARED for v in replay_verdicts]}]
        return common_model.summarize(archives, replays)

    def test_all_conditions_are_required(self):
        good = ("mieux", "égal")
        self.assertEqual(self.reports(0.95, 0.96, good, 0.97)["decision"], "oui")
        self.assertEqual(self.reports(0.99, 0.96, good, 0.97)["decision"], "non")
        self.assertEqual(self.reports(0.95, 0.99, good, 0.97)["decision"], "non")
        self.assertEqual(self.reports(0.95, 0.96, ("mieux", "moins bien"), 0.97)["decision"], "non")
        self.assertEqual(self.reports(0.95, 0.96, good, 1.01)["decision"], "non")
        self.assertEqual(self.reports(0.95, 0.96, good, 0.97, ("moins bien",))["decision"], "non")

    def test_the_control_is_reported_but_never_chosen(self):
        archives = [{"metric": "m", "validation": [{"variant": n, "ratio": 0.5 if n == common.CONTROL else 1.1}
                                                    for n in common_model.COMPARED],
                     "cases": [{"variant": n, "site": "a", "horizon": 1, "ratio": 0.5, "verdict": "mieux", "mode": mode}
                               for n in common_model.COMPARED for mode in common_model.MODES]}]
        summary = common_model.summarize(archives, [])
        self.assertIn(common.CONTROL, summary["recipes"])
        self.assertIn(summary["chosen"], common.RECIPES)

    def test_without_replay_the_rule_stays_open(self):
        self.assertEqual(self.reports(0.95, 0.96, ("mieux",))["decision"], "BLOCKED")

    def test_the_test_period_does_not_choose_the_recipe(self):
        summary = self.reports(1.3, 0.5, ("mieux",), 0.5)
        self.assertNotEqual(summary["chosen"], "commun")
        self.assertEqual(summary["decision"], "non")


if __name__ == "__main__":
    unittest.main()
