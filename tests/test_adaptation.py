"""T14 et T16 : adaptation de Chronos-2, sur séries synthétiques. Le réseau est remplacé par une règle simple."""
import json
import math
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from ml.evaluation.backtest import Prediction, by_origin, rolling_origin

from test_common_model import FAST, START, cycle, lightgbm, ranges

if lightgbm is not None:
    from ml.classical.boosting import QuantileBoosting
    from ml.classical.common import Stages
    from ml.deep import lora
    from ml.evaluation import adaptation

HOUR = timedelta(hours=1)
CONTEXT = 48
ABSURD = 9999


def rule(pipeline, windows, horizons, batch=None):
    """Faux Chronos-2 : l'heure visée la veille, décalée de `pipeline`, avec un intervalle trop étroit."""
    table = {h: [] for h in horizons}
    for window in windows:
        for h in horizons:
            value = window[h - 24 - 1] if len(window) >= 24 and window[h - 24 - 1] is not None else window[-1]
            table[h].append(Prediction(value + pipeline, max(0.0, value + pipeline - 0.1), value + pipeline + 0.1))
    return table


PIPELINES = {"zero_shot": 0.0, "adapte": 0.5, "adapte_graine2": 0.6}


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class Windows(unittest.TestCase):
    def setUp(self):
        self.own = cycle("a", days=60)
        self.train, self.validation, _ = ranges(self.own)
        self.stages = Stages.of(self.train, self.validation)

    def series(self, stop):
        """Une urgence depuis le début et une autre, arrivée dix jours plus tard, absurdes à partir de `stop`."""
        limit = START + stop * HOUR
        return [cycle("a", days=60, until=limit), cycle("b", seed=5, days=50, start=START + 240 * HOUR, until=limit)]

    def test_learning_stops_at_the_same_date_everywhere(self):
        kept = lora.training_inputs(self.series(self.stages.train_stop), START, self.stages.train_stop)
        self.assertEqual([len(v) for v in kept], [self.stages.train_stop, self.stages.train_stop - 240])
        self.assertLess(max(v.max() for v in kept), ABSURD)

    def test_early_stopping_never_sees_the_check_half(self):
        kept = lora.stopping_windows(self.series(self.stages.middle), START, self.stages.start, self.stages.middle, 1)
        self.assertGreater(len(kept), 100)
        self.assertEqual({len(v) for v in kept}, {lora.CONTEXT + lora.LENGTH})
        self.assertLess(max(np.nanmax(v) for v in kept), ABSURD)

    def test_gaps_stay_gaps(self):
        self.assertTrue(np.isnan(lora.as_array((1, None, 3))[1]))

    def test_short_or_sparse_series_are_left_out(self):
        short = cycle("a", days=5)
        sparse = SimpleNamespace(start=START, values=tuple(1.0 if i % 3 == 0 else None for i in range(400)))
        self.assertEqual(lora.training_inputs([short, sparse], START, 400), [])


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.own = {"a": cycle("a"), "b": cycle("b", seed=12, level=8)}
        cls.train, cls.validation, cls.test = ranges(cls.own["a"])
        with patch.object(lora, "predict", rule):
            cls.report = adaptation.measure(cls.own, PIPELINES, (1, 6), CONTEXT, **FAST)

    def test_service_is_the_model_in_service(self):
        for site, series in self.own.items():
            table, info = QuantileBoosting(**FAST).fit_predict(
                series, {"train": self.train, "validation": self.validation, "test": self.test}, (1, 6), CONTEXT)
            rows, _ = rolling_origin(series, {"m": by_origin(table)}, (1, 6), self.test, context=CONTEXT)
            for horizon in (1, 6):
                errors = [abs(r.prediction.q50 - r.actual) for r in rows if r.horizon == horizon]
                case = next(c for c in self.report["cases"] if (c["site"], c["horizon"], c["variant"], c["mode"]) ==
                            (site, horizon, "zero_shot", "toutes_origines"))
                self.assertEqual(case["n"], len(errors))
                self.assertAlmostEqual(case["full_mae"], math.fsum(errors) / len(errors), places=12)
                check = next(c for c in self.report["validation"] if (c["site"], c["horizon"], c["variant"]) ==
                             (site, horizon, "zero_shot"))
                self.assertAlmostEqual(check["full_mae"], info["validation"][horizon]["mae"], places=12)

    def test_every_case_is_compared_on_the_same_pairs(self):
        for mode in ("fenetres_completes", "toutes_origines"):
            counts = {}
            for c in self.report["cases"] + self.report["adaptation"]["cases"]:
                if c["mode"] == mode:
                    counts.setdefault((c["site"], c["horizon"]), set()).add(c["n"])
            self.assertEqual(len(counts), 4)
            self.assertTrue(all(len(n) == 1 for n in counts.values()))

    def test_calibration_widens_intervals_that_are_too_narrow(self):
        share = lambda state: [c["coverage"] for c in self.report["coverage"] if c["model"] == "zero_shot"
                               and c["calibrated"] is state and c["mode"] == "toutes_origines"]
        self.assertLess(max(share(False)), 0.5)
        self.assertGreater(min(share(True)), 0.6)

    def test_test_period_changes_neither_margins_nor_checks(self):
        spoiled = {"a": cycle("a", until=START + self.test.start * HOUR),
                   "b": cycle("b", seed=12, level=8, until=START + self.test.start * HOUR)}
        with patch.object(lora, "predict", rule):
            other = adaptation.measure(spoiled, PIPELINES, (1, 6), CONTEXT, **FAST)
        self.assertEqual(other["validation"], self.report["validation"])
        self.assertEqual(other["adaptation"]["validation"], self.report["adaptation"]["validation"])

    def test_average_needs_both_answers(self):
        one, two = Prediction(2.0, 1.0, 3.0), Prediction(4.0, 3.0, 7.0)
        raw = adaptation.with_averages({"service": {1: one}, "zero_shot": {1: two, 2: two}, "adapte": {}})
        self.assertEqual(raw["moyenne_zero_shot"], {1: Prediction(3.0, 2.0, 5.0)})
        self.assertEqual(raw["moyenne_adapte"], {})

    def test_replayed_models_answer_like_the_study(self):
        until = START + 900 * HOUR
        with patch.object(lora, "predict", rule):
            models, checks, _ = adaptation.prepare(self.own, PIPELINES, "patients_waiting", until, (1, 6), CONTEXT,
                                                   **FAST)
            window = self.own["a"].values[600 - CONTEXT + 1: 601]
            snapshot = {"site": "a", "metric": "patients_waiting", "hourly_lags": list(reversed(window)),
                        "origin_at": (START + 600 * HOUR).isoformat()}
            with patch.object(adaptation, "reference", lambda *_: (1, None)):
                got = {name: m.predict(snapshot, until, 6)[0] for name, m in models.items()}
                self.assertEqual(models["adapte"].predict({**snapshot, "metric": "autre"}, until, 6),
                                 (None, "model_not_trained"))
            with patch.object(adaptation, "reference", lambda *_: (None, "stale")):
                self.assertEqual(models["adapte"].predict(snapshot, until, 6), (None, "stale"))
        raw = rule(0.0, [window], (6,))[6][0]
        self.assertEqual(got["zero_shot"].q50, raw.q50)
        margin = next(c["margin"] for c in checks if (c["site"], c["horizon"], c["variant"]) == ("a", 6, "zero_shot"))
        self.assertAlmostEqual(got["zero_shot"].q90, raw.q90 + margin)
        self.assertAlmostEqual(got["moyenne_zero_shot"].q50, (got["service"].q50 + raw.q50) / 2)

    def test_reference_mismatch_stops_the_study(self):
        wrong = {"results": [{"site": site, "versus_champion": [
            {"model": "lightgbm", "horizon": h, "n": 1, "champion": "persistence-v1", "model_mae": 0}
            for h in (1, 6)]} for site in self.own]}
        with patch.object(lora, "predict", rule), self.assertRaises(ValueError):
            adaptation.measure(self.own, PIPELINES, (1, 6), CONTEXT, expected={"toutes_origines": wrong}, **FAST)


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class Rule(unittest.TestCase):
    @staticmethod
    def report(ratio, verdict, variants):
        cases = [{"variant": v, "site": "a", "horizon": 1, "ratio": ratio, "verdict": verdict, "coverage": .8,
                  "full_coverage": .8, "persistence_ratio": .9, "full_persistence_ratio": .9} for v in variants]
        return {"metric": "patients_waiting", "validation": cases,
                "cases": [{**c, "mode": m} for c in cases for m in ("fenetres_completes", "toutes_origines")]}

    def decide(self, ratio, verdict, replayed, names=("adapte",)):
        everyone = (*names, adaptation.TWIN)
        return adaptation.summarize([self.report(ratio, verdict, everyone)],
                                    [self.report(*replayed, everyone)] if replayed else [], names, everyone)

    def test_rule(self):
        self.assertEqual(self.decide(.97, "mieux", (.99, "égal"))["decision"], "oui")
        self.assertEqual(self.decide(.99, "mieux", (.99, "égal"))["decision"], "non")
        self.assertEqual(self.decide(.97, "égal", (.99, "égal"))["decision"], "non")
        self.assertEqual(self.decide(.97, "mieux", (1.01, "égal"))["decision"], "non")
        self.assertEqual(self.decide(.97, "mieux", None)["decision"], "BLOCKED")

    def test_control_is_never_chosen(self):
        self.assertNotIn(adaptation.TWIN, adaptation.CANDIDATES)
        self.assertIn(self.decide(.97, "mieux", (.99, "égal"), adaptation.CANDIDATES)["chosen"], adaptation.CANDIDATES)

    def test_changed_adapter_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            weights = root / "un" / "finetuned-ckpt" / "adapter_model.safetensors"
            weights.parent.mkdir(parents=True)
            weights.write_bytes(b"poids")
            report = {"adapted": {"adapte": "un"}, "runs": [{"name": "un", "adapter": lora.fingerprint(weights.parent)}]}
            (root / "adaptation_archives.json").write_text(json.dumps(report), encoding="utf-8")
            args = SimpleNamespace(out=root, adapters=root, checkpoint=root, device="cpu")
            with patch.object(adaptation, "base_pipeline", lambda *_: 0), \
                    patch.object(lora, "load_adapted", lambda *_: 1):
                self.assertEqual(adaptation.pipelines(args, "archives"), {"zero_shot": 0, "adapte": 1})
                weights.write_bytes(b"autres")
                with self.assertRaises(ValueError):
                    adaptation.pipelines(args, "archives")


if __name__ == "__main__":
    unittest.main()
