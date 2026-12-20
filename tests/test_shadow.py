"""Mode ombre : paquet de modèles vérifié, émission isolée des modèles simples, sur données synthétiques."""
import json
import math
import os
import random
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

try:
    import lightgbm  # noqa: F401
except ImportError as exc:
    raise unittest.SkipTest("lightgbm absent : installer ml/classical/requirements.txt") from exc

from ml.classical import bundle, train
from ml.classical.boosting import QuantileBoosting
from ml.evaluation.backtest import context_window, hourly_grid
from packages.features.hospital import FEATURE_VERSION
from services.forecasting.synthetic_demo import SITE, SOURCE, add_observation, isolated_schema
from services.forecasting.worker import emit_cycle, reconcile_cycle, shadow_cycle

HOUR, MIN = timedelta(hours=1), timedelta(minutes=1)
START = datetime(2026, 1, 5, 0, 50, tzinfo=UTC)
METRIC = "patients_waiting"
HOURS = 30 * 24


def level(h, rng):
    return max(0, round(20 + 9 * math.sin(2 * math.pi * ((h % 24) - 8) / 24) + rng.gauss(0, 2)))


def values(hours=HOURS, seed=5):
    rng = random.Random(seed)
    return [None if rng.random() < 0.03 else level(h, rng) for h in range(hours)]


def synthetic_grid(sequence, site=SITE):
    return hourly_grid([(START.replace(minute=0) + h * HOUR, v) for h, v in enumerate(sequence)], site=site,
                       metric=METRIC)


def context(sequence, origin, *, cutoff=None, stale=False, site=SITE):
    """Contexte au format de `packages.features.hospital.build`."""
    at = START + origin * HOUR
    return {"version": FEATURE_VERSION, "source": SOURCE, "site": site, "metric": METRIC, "origin_at": at.isoformat(),
            "cutoff_at": (cutoff or at + 5 * MIN).isoformat(), "current_stale": stale,
            "hourly_lags": [sequence[origin - k] if origin >= k else None for k in range(169)]}


class Packaged(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name)
        cls.values = values()
        cls.series = {(SITE, METRIC): synthetic_grid(cls.values)}
        cls.fitted = train.fit(cls.series, (1, 3), QuantileBoosting(max_rounds=60, patience=20))
        cls.until = START + HOURS * HOUR
        cls.path = bundle.write(cls.root, cls.fitted, data_until=cls.until, context=168,
                                provenance={"kind": "synthetic"})

    def copy(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        target = Path(folder.name) / self.path.name
        target.mkdir()
        for item in self.path.iterdir():
            (target / item.name).write_bytes(item.read_bytes())
        return target

    def future(self):
        """Suite de la série, postérieure à l'apprentissage."""
        rng = random.Random(9)
        return self.values + [level(HOURS + h, rng) for h in range(30)]


class BundleRules(Packaged):
    def test_bundle_is_complete_and_names_its_own_fingerprint(self):
        opened = bundle.latest(self.root)
        self.assertEqual(opened.path, self.path)
        self.assertRegex(opened.version, bundle.VERSION)
        self.assertEqual([p.name for p in self.root.iterdir()], [self.path.name])
        self.assertEqual(opened.configuration["role"], "shadow")
        self.assertEqual(opened.configuration["horizons"], [1, 3])
        train.check(self.path, self.series, self.fitted)

    def test_forecast_from_the_ledger_context_matches_the_backtest_window(self):
        sequence = self.future()
        origin = HOURS + 10
        opened = bundle.load(self.path)
        snapshot = context(sequence, origin)
        found, reason = opened.predict(snapshot, START + origin * HOUR + 6 * MIN, 3)
        self.assertIsNone(reason)
        grid = synthetic_grid(sequence)
        window = context_window(grid.values, origin, 168)
        expected = opened.compute(opened.entries[SITE, METRIC, 3], window, grid.at(origin))
        self.assertEqual(found, expected)
        self.assertTrue(0 <= found.q10 <= found.q50 <= found.q90)

    def test_refusals_match_the_reference_models(self):
        sequence = self.future()
        origin = HOURS + 10
        opened = bundle.load(self.path)
        now = START + origin * HOUR + 6 * MIN
        self.assertEqual(opened.predict(context(sequence, origin, stale=True), now, 3), (None, "stale_input"))
        sequence[origin] = None
        self.assertEqual(opened.predict(context(sequence, origin), now, 3), (None, "missing_or_invalid_origin"))
        sequence[origin] = 12
        self.assertEqual(opened.predict(context(sequence, origin), now, 6), (None, "model_not_trained"))
        self.assertEqual(opened.predict(context(sequence, origin, site="autre"), now, 3), (None, "model_not_trained"))
        early = HOURS - 50
        with self.assertRaisesRegex(bundle.BundleError, "model_trained_after_cutoff"):
            opened.predict(context(sequence, early), START + early * HOUR + 6 * MIN, 3)
        other = {**context(sequence, origin), "version": "autre"}
        with self.assertRaisesRegex(bundle.BundleError, "feature_version_mismatch"):
            opened.predict(other, now, 3)

    def test_any_altered_byte_is_refused(self):
        sequence, origin = self.future(), HOURS + 10
        now = START + origin * HOUR + 6 * MIN
        target = self.copy()
        model = target / f"{SITE}_{METRIC}_3h_q50.txt"
        body = model.read_bytes()
        model.write_bytes(body.replace(b"leaf_value=", b"leaf_value=9", 1))
        with self.assertRaisesRegex(bundle.BundleError, "model_hash_mismatch"):
            bundle.load(target).predict(context(sequence, origin), now, 3)
        model.write_bytes(body)
        self.assertIsNone(bundle.load(target).predict(context(sequence, origin), now, 3)[1])

        manifest = json.loads((target / bundle.MANIFEST).read_text(encoding="utf-8"))
        manifest["models"][0]["margin"] += 1
        (target / bundle.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(bundle.BundleError, "manifest_hash_mismatch"):
            bundle.load(target)
        (target / bundle.MANIFEST).write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(bundle.BundleError, "manifest_unreadable"):
            bundle.load(target)

    def test_file_names_cannot_leave_the_bundle(self):
        target = self.copy()
        manifest = json.loads((target / bundle.MANIFEST).read_text(encoding="utf-8"))
        manifest["models"][0]["files"][0]["name"] = "../ailleurs.txt"
        (target / bundle.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
        renamed = target.with_name(bundle._version(manifest))
        target.rename(renamed)
        with self.assertRaisesRegex(bundle.BundleError, "invalid_file_name"):
            bundle.load(renamed)

    def test_missing_bundle_has_a_stable_reason(self):
        with tempfile.TemporaryDirectory() as empty, self.assertRaisesRegex(bundle.BundleError, "no_bundle"):
            bundle.latest(empty)
        with self.assertRaisesRegex(bundle.BundleError, "no_bundle"):
            bundle.latest(self.root / "absent")


class Training(unittest.TestCase):
    def test_splits_leave_a_purge_and_use_the_whole_history(self):
        learn, validation = train.splits(1000, 6)
        self.assertEqual((learn.start, validation.start - learn.stop, validation.stop), (0, 6, 1000))

    def test_command_line_packages_a_labelled_synthetic_bundle(self):
        with tempfile.TemporaryDirectory() as out:
            self.assertEqual(train.main(["--synthetic", "--horizons", "1", "--out", out]), 0)
            opened = bundle.latest(out)
            self.assertEqual(opened.manifest["provenance"]["kind"], "synthetic")
            self.assertEqual(len(opened.manifest["models"]), 1)

    def test_real_data_and_future_dates_need_an_explicit_choice(self):
        for argv in (["--database"], ["--synthetic", "--database", "--allow-real-data"], [],
                     ["--synthetic", "--until", "2999-01-01T00:00:00+00:00"], ["--synthetic", "--horizons", "2"]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit):
                train.main([*argv, "--out", "inutile"])

    def test_service_folder_receives_neither_synthetic_nor_unversioned_bundles(self):
        with self.assertRaises(SystemExit):
            train.main(["--synthetic"])
        with patch.object(train, "_code", return_value={"commit": "a" * 40, "modified": True}), \
                patch.object(train, "real_series", side_effect=AssertionError("lecture inattendue")), \
                self.assertRaises(SystemExit):
            train.main(["--archives", "github=absent.csv", "--allow-real-data"])


@unittest.skipUnless(os.getenv("PGDATABASE") == "fluxivance_synthetic", "Base de recette synthétique requise.")
class ShadowPostgres(Packaged):
    def setUp(self):
        self.db, _ = self.enterContext(isolated_schema())
        self.sequence = self.future()
        self.origin = HOURS + 4
        for h in range(HOURS - 200, self.origin + 1):
            if self.sequence[h] is not None:
                at = START + h * HOUR
                add_observation(self.db, at, at + 14 * MIN, self.sequence[h])
        self.now = START + self.origin * HOUR + 20 * MIN
        models = tempfile.TemporaryDirectory()
        self.addCleanup(models.cleanup)
        self.models = Path(models.name)
        (self.models / "lightgbm").mkdir()
        self.settings = {"shadow_models": ["lightgbm"]}

    def install(self):
        target = self.models / "lightgbm" / self.path.name
        target.mkdir()
        for item in self.path.iterdir():
            (target / item.name).write_bytes(item.read_bytes())
        return target

    def shadow(self, now=None, settings=None):
        return shadow_cycle(self.db, settings or self.settings, source=SOURCE, sites=[SITE], now=now or self.now,
                            horizons=[1, 3], root=self.models)

    def test_shadow_seals_quantiles_once_and_is_verified_like_the_others(self):
        self.install()
        report = self.shadow()["lightgbm"]
        # Deux mesures sans modèle appris s'abstiennent : jamais de valeur de remplacement.
        self.assertEqual((report["status"], report["issued"], report["abstained"]), ("ok", 2, 4))
        rows = self.db.execute("""SELECT f.point,f.q10,f.q90,f.baseline,f.status,m.family,m.configuration->>'role'
                                  FROM forecast f JOIN model_registry m ON m.version=f.model_version
                                  WHERE f.metric=%s ORDER BY f.horizon_h""", (METRIC,)).fetchall()
        self.assertEqual(len(rows), 2)
        for point, lower, upper, baseline, status, family, role in rows:
            self.assertTrue(lower <= point <= upper)
            self.assertEqual((baseline, status, family, role),
                             (self.sequence[self.origin], "experimental", "lightgbm", "shadow"))
        self.assertEqual(self.db.execute("""SELECT DISTINCT abstention_reason FROM forecast
                                            WHERE metric<>%s""", (METRIC,)).fetchall(), [("model_not_trained",)])
        again = self.shadow(self.now + 5 * MIN)["lightgbm"]
        self.assertEqual((again["issued"], again["abstained"], again["existing"]), (0, 0, 6))

        target = START + (self.origin + 1) * HOUR
        add_observation(self.db, target, target + 14 * MIN, self.sequence[self.origin + 1])
        checked = reconcile_cycle(self.db, source=SOURCE, now=target + 15 * MIN)
        self.assertEqual((checked["checked"], checked["verified"]), (1, 1))
        actual, covered = self.db.execute("SELECT actual,covered FROM evaluation").fetchone()
        self.assertEqual(covered, rows[0][1] <= actual <= rows[0][2])

        # Rien de nouveau : la prévision vérifiée n'est pas relue. Une révision tardive la fait revoir, une seule fois.
        self.assertEqual(reconcile_cycle(self.db, source=SOURCE, now=target + 20 * MIN)["checked"], 0)
        add_observation(self.db, target, target + 30 * MIN, actual + 4, revision=2)
        self.assertEqual(reconcile_cycle(self.db, source=SOURCE, now=target + 35 * MIN)["verified"], 1)
        self.assertEqual(reconcile_cycle(self.db, source=SOURCE, now=target + 40 * MIN)["checked"], 0)
        self.assertEqual(self.db.execute("SELECT actual FROM evaluation ORDER BY revision").fetchall(),
                         [(actual,), (actual + 4,)])
        # Retirée par le fournisseur, l'échéance redevient en attente.
        add_observation(self.db, target, target + 50 * MIN, None, revision=3)
        self.assertEqual(reconcile_cycle(self.db, source=SOURCE, now=target + 55 * MIN), {"checked": 1, "pending": 1})

    def test_a_replaced_bundle_does_not_emit_twice_at_the_same_origin(self):
        self.install()
        self.assertEqual(self.shadow()["lightgbm"]["issued"], 2)
        newer = bundle.write(self.models / "lightgbm", self.fitted, data_until=self.until + MIN, context=168,
                             provenance={"kind": "synthetic"})
        report = self.shadow(self.now + 5 * MIN)["lightgbm"]
        self.assertEqual((report["version"], report["issued"], report["abstained"], report["existing"]),
                         (newer.name, 0, 0, 6))
        later = START + (self.origin + 1) * HOUR
        add_observation(self.db, later, later + 14 * MIN, self.sequence[self.origin + 1])
        self.assertEqual(self.shadow(later + 20 * MIN)["lightgbm"]["issued"], 2)

    def test_service_refuses_a_synthetic_bundle(self):
        self.install()
        report = shadow_cycle(self.db, self.settings, source=SOURCE, sites=[SITE], now=self.now, horizons=[1],
                              production=True, root=self.models)
        self.assertEqual(report["lightgbm"], {"status": "unavailable", "reason": "not_trained_on_real_data"})

    def test_interruption_keeps_the_count_of_what_was_sealed(self):
        self.install()
        compute, calls = bundle.Bundle.compute, []

        def once(*args):
            calls.append(args)
            if len(calls) > 1:
                raise MemoryError
            return compute(*args)

        with patch.object(bundle.Bundle, "compute", once):
            report = self.shadow()["lightgbm"]
        self.assertEqual((report["status"], report["reason"], report["issued"]), ("unavailable", "MemoryError", 1))
        self.assertEqual(self.shadow(self.now + 5 * MIN)["lightgbm"]["issued"], 1)

    def test_failures_stay_in_the_shadow_report(self):
        self.assertEqual(self.shadow()["lightgbm"], {"status": "unavailable", "reason": "no_bundle"})
        self.assertEqual(self.shadow(settings={"shadow_models": 5}),
                         {"shadow_models": {"status": "unavailable", "reason": "invalid_setting"}})
        self.assertEqual(self.shadow(settings={"shadow_models": ["inconnu"]})["inconnu"]["reason"],
                         "unsupported_shadow_model")
        self.assertEqual(shadow_cycle(self.db, {}, source=SOURCE, sites=[SITE], now=self.now, horizons=[1]), {})
        target = self.install()
        # Le dernier fichier seulement : le paquet est refusé avant la première émission.
        (target / f"{SITE}_{METRIC}_3h_q90.txt").write_bytes(b"tree")
        self.assertEqual(self.shadow()["lightgbm"], {"status": "unavailable", "reason": "model_hash_mismatch"})
        self.assertEqual(self.db.execute("SELECT count(*) FROM forecast").fetchone()[0], 0)
        references = emit_cycle(self.db, source=SOURCE, sites=[SITE], now=self.now, models=["persistence-v1"],
                                horizons=[1, 3], metrics=[METRIC])
        self.assertEqual(references["issued"], 2)

    def test_training_reads_only_what_was_known_at_the_chosen_instant(self):
        at = START + self.origin * HOUR
        known = self.sequence[self.origin]
        add_observation(self.db, at, at + 50 * MIN, None, revision=2)
        hour = train.floor_hour(at)
        read = lambda until: train.database_points(self.db, SITE, METRIC, until, source=SOURCE)
        self.assertNotIn(hour, read(at + 10 * MIN))
        self.assertEqual(read(at + 20 * MIN)[hour], known)
        # Valeur retirée après coup par le fournisseur : la dernière révision fait foi.
        self.assertIsNone(read(at + 60 * MIN)[hour])


if __name__ == "__main__":
    unittest.main()
