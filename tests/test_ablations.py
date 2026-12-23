"""F18, T05 et T09 : ablations de LightGBM, appariement et délai météo, sur séries synthétiques et sans réseau."""
import hashlib
import io
import json
import math
import random
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError

from ml.evaluation.backtest import BASELINES, Prediction, Row, hourly_grid, temporal_split

try:
    import lightgbm
except ImportError:
    lightgbm = None
else:
    from ml.classical import boosting
    from ml.evaluation import ablations

START = datetime(2026, 1, 5, tzinfo=UTC)
HOUR = timedelta(hours=1)
FAST = {"max_rounds": 40, "patience": 10}


def cycle(site="a", days=40, seed=11, start=START):
    rng = random.Random(seed)
    points = [(start + h * HOUR, max(0.0, round(20 + 9 * math.sin(2 * math.pi * (h % 24) / 24) + rng.gauss(0, 2))))
              for h in range(days * 24)]
    return hourly_grid(points, site=site, metric="patients_waiting")


def sky(days=40, seed=5):
    """Météo synthétique complète, à partir de deux jours avant la série."""
    rng = random.Random(seed)
    hours = [START + h * HOUR for h in range(-48, days * 24)]
    return ablations.Weather({"TEMP": {h: rng.uniform(-20, 20) for h in hours},
                              "RELATIVE_HUMIDITY": {h: rng.uniform(30, 99) for h in hours},
                              "PRECIP_AMOUNT": {h: rng.choice((0.0, 0.0, 1.5)) for h in hours},
                              "WIND_SPEED": {h: rng.uniform(0, 40) for h in hours}})


def altered(weather, since, value=999.0):
    return ablations.Weather({field: {h: value if h >= since else v for h, v in values.items()}
                              for field, values in weather.readings.items()})


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class WeatherDelay(unittest.TestCase):
    def test_recent_or_future_observations_are_refused(self):
        weather, origin = sky(), START + 100 * HOUR
        self.assertIsNotNone(weather.read("TEMP", origin - 2 * HOUR, origin))
        for hours in (1.99, 1, 0, -1, -24):
            with self.assertRaises(ValueError):
                weather.read("TEMP", origin - hours * HOUR, origin)

    def test_features_only_change_with_observations_two_hours_old_or_more(self):
        weather, origin = sky(), START + 100 * HOUR
        known = ablations.weather_features(weather, origin)
        self.assertEqual(ablations.weather_features(altered(weather, origin - 1 * HOUR), origin), known)
        self.assertNotEqual(ablations.weather_features(altered(weather, origin - 2 * HOUR), origin), known)
        # Une origine à 04 h 50 ne lit pas l'observation de 03 h 00, vieille d'une heure cinquante seulement.
        late = origin + timedelta(minutes=50)
        self.assertEqual(ablations.weather_features(altered(weather, origin - 1 * HOUR), late), known)

    def test_values_come_from_the_last_known_hours(self):
        weather, origin = sky(), START + 100 * HOUR
        named = dict(zip(ablations.WEATHER_FEATURES, ablations.weather_features(weather, origin)))
        temperature = weather.readings["TEMP"]
        self.assertEqual(named["weather_temp"], temperature[origin - 2 * HOUR])
        self.assertAlmostEqual(named["weather_temp_change_24"],
                               temperature[origin - 2 * HOUR] - temperature[origin - 26 * HOUR])
        self.assertAlmostEqual(named["weather_precip_6"], sum(weather.readings["PRECIP_AMOUNT"][origin - h * HOUR]
                                                             for h in range(2, 8)))

    def test_missing_hours_stay_missing(self):
        weather, origin = sky(), START + 100 * HOUR
        del weather.readings["PRECIP_AMOUNT"][origin - 5 * HOUR]
        for hours in range(2, 8):
            del weather.readings["WIND_SPEED"][origin - hours * HOUR]
        named = dict(zip(ablations.WEATHER_FEATURES, ablations.weather_features(weather, origin)))
        for name in ("weather_precip_6", "weather_precip_24", "weather_wind"):
            self.assertTrue(math.isnan(named[name]))
        self.assertFalse(math.isnan(named["weather_temp"]))


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class WeatherFiles(unittest.TestCase):
    def folder(self, tmp, **changes):
        row = {"CLIMATE_IDENTIFIER": ablations.STATION, "UTC_DATE": "2026-11-01T05:00:00", "TEMP": 3.1,
               "RELATIVE_HUMIDITY": 72, "PRECIP_AMOUNT": 0, "WIND_SPEED": None, **changes.get("row", {})}
        body = json.dumps({"numberMatched": changes.get("matched", 1), "features": [{"properties": row}]}).encode()
        Path(tmp, "page.json").write_bytes(body)
        entry = {"path": "page.json", "bytes": len(body), "sha256": changes.get("sha256",
                                                                               hashlib.sha256(body).hexdigest())}
        Path(tmp, ablations.JOURNAL).write_text(json.dumps(entry) + "\n", encoding="utf-8")
        return Path(tmp)

    def test_utc_column_is_read_and_absent_values_stay_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            weather, source = ablations.read_weather(self.folder(tmp))
            stamp = datetime(2026, 11, 1, 5, tzinfo=UTC)
            self.assertEqual(weather.read("TEMP", stamp, stamp + 2 * HOUR), 3.1)
            self.assertIsNone(weather.read("WIND_SPEED", stamp, stamp + 2 * HOUR))
            self.assertEqual(source["station"], ablations.STATION)

    def test_wrong_station_unit_page_or_digest_is_rejected(self):
        for changes in ({"row": {"CLIMATE_IDENTIFIER": "7060400"}}, {"row": {"TEMP": 276.2}}, {"matched": 2},
                        {"sha256": "0" * 64}):
            with self.subTest(changes), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(ValueError):
                    ablations.read_weather(self.folder(tmp, **changes))

    def test_download_stops_at_the_first_refusal_and_names_nobody(self):
        requests = []

        class Reply(io.BytesIO):
            status, headers = 200, {"Content-Type": "application/json"}

        class Opener:
            def open(self, request, timeout):
                requests.append(request)
                if len(requests) == 2:
                    raise HTTPError(request.full_url, 403, "refus", {}, None)
                return Reply(b'{"numberMatched": 0, "numberReturned": 0, "features": []}')

        with tempfile.TemporaryDirectory() as tmp:
            entries = ablations.fetch_weather(Path(tmp), ((2026, 8), (2026, 9), (2026, 10)), opener=Opener(), pause=0)
            journal = Path(tmp, ablations.JOURNAL).read_text(encoding="utf-8").splitlines()
        self.assertEqual([e.get("status") for e in entries], [200, 403])
        self.assertEqual(len(requests), 2)
        self.assertEqual(len(journal), 2)
        self.assertEqual({r.get_header("User-agent") for r in requests}, {"public-data-audit/1.0"})


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class OtherSites(unittest.TestCase):
    def test_neighbours_are_aligned_on_time_and_never_read_after_the_origin(self):
        other = hourly_grid([(START + (5 + i) * HOUR, float(i)) for i in range(60)], site="b", metric="m")
        origin = START + 45 * HOUR
        self.assertEqual(ablations.site_features([other], origin), [40.0, 37.0, sum(range(17, 41)) / 24])
        values = list(other.values)
        values[41:] = [999.0] * (len(values) - 41)
        changed = type(other)(other.site, other.metric, other.start, tuple(values))
        self.assertEqual(ablations.site_features([changed], origin), ablations.site_features([other], origin))
        self.assertTrue(all(math.isnan(v) for v in ablations.site_features([other], START)))


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class Variants(unittest.TestCase):
    def setUp(self):
        self.series = cycle()
        self.others = [cycle("b", seed=12), cycle("c", seed=13)]
        self.weather = sky()
        self.splits = temporal_split(len(self.series.values), purge=24)

    def variant(self, key):
        return next(v for v in ablations.VARIANTS if v.key == key)

    def predict(self, key, series=None, others=None, weather=None):
        model = ablations.learner(self.variant(key), others or self.others, weather or self.weather, **FAST)
        return model.fit_predict(series or self.series, self.splits, (1, 6), 168)[0]

    def test_full_variant_is_the_service_model_and_the_module_is_restored(self):
        service, _ = boosting.QuantileBoosting(**FAST).fit_predict(self.series, self.splits, (1, 6), 168)
        found, _ = ablations.Ablation(**FAST).fit_predict(self.series, self.splits, (1, 6), 168)
        self.assertEqual(found, service)
        columns, names = boosting.features, boosting.FEATURES

        def broken(origin_at):
            raise RuntimeError

        with self.assertRaises(RuntimeError):
            ablations.Ablation(names=("x",), extra=broken, **FAST).fit_predict(self.series, self.splits, (1,), 168)
        self.assertIs(boosting.features, columns)
        self.assertIs(boosting.FEATURES, names)

    def test_removed_groups_leave_the_other_columns(self):
        names = ablations.learner(self.variant("sans_calendrier"), self.others, None).names
        self.assertEqual(set(boosting.FEATURES) - set(names), set(ablations.CALENDAR))
        names = ablations.learner(self.variant("sans_memoire_longue"), self.others, None).names
        self.assertFalse([n for n in names if "24" in n or "168" in n])
        self.assertEqual(len(ablations.learner(self.variant("multisite"), self.others, None).names),
                         len(boosting.FEATURES) + 2 * len(ablations.SITE_FEATURES))
        with self.assertRaises(ValueError):
            ablations.Ablation(drop=("inconnue",))

    def test_later_weather_never_changes_a_test_forecast(self):
        table = self.predict("meteo")
        cut = self.splits["test"].start + 40
        since = self.series.at(cut) - 1 * HOUR
        other = self.predict("meteo", weather=altered(self.weather, since))
        early = {key: p for key, p in table.items() if key[0] <= cut}
        self.assertTrue(early)
        self.assertEqual({key: other[key] for key in early}, early)
        self.assertNotEqual(other, table)

    def test_later_values_of_the_other_sites_never_change_a_test_forecast(self):
        table = self.predict("multisite")
        cut = self.splits["test"].start + 40
        changed = [type(s)(s.site, s.metric, s.start, s.values[:cut + 1] + (999.0,) * (len(s.values) - cut - 1))
                   for s in self.others]
        other = self.predict("multisite", others=changed)
        early = {key: p for key, p in table.items() if key[0] <= cut}
        self.assertEqual({key: other[key] for key in early}, early)
        self.assertNotEqual(other, table)

    def test_model_still_forecasts_without_any_weather(self):
        table = self.predict("meteo", weather=ablations.Weather({}))
        self.assertEqual(set(table), set(self.predict("sans_calendrier")))


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class Pairing(unittest.TestCase):
    def rows(self, name, errors):
        return [Row(o, 1, name, Prediction(10.0 + e), 10.0) for o, e in errors.items()]

    def compare(self, full, **variants):
        rows = [row for name in BASELINES for row in self.rows(name, dict.fromkeys(range(200), 5.0))]
        for name, errors in {ablations.FULL: full, **variants}.items():
            rows += self.rows(name, errors)
        return ablations.compare(rows, {**BASELINES, ablations.FULL: None, **variants}, (1,), 168)

    def test_only_origins_shared_by_every_model_count(self):
        full = {o: 1.0 for o in range(100)}
        # Hors des origines communes, l'erreur de chacun est énorme : elle ne doit entrer nulle part.
        full.update({o: 500.0 for o in range(100, 120)})
        variant = {o: 3.0 for o in range(50, 100)}
        variant.update({o: 700.0 for o in range(130, 150)})
        (case,) = self.compare(full, essai=variant)
        self.assertEqual((case["n"], case["full_mae"], case["mae"], case["mae_diff"]), (50, 1.0, 3.0, 2.0))
        self.assertEqual(case["verdict"], "moins bien")
        # Une abstention d'une seule variante retire l'origine à toutes les autres.
        cases = self.compare(full, essai=variant, autre={o: 1.0 for o in range(90)})
        self.assertEqual([(c["variant"], c["n"]) for c in cases], [("essai", 40), ("autre", 40)])

    def test_verdicts_keep_gains_losses_and_ties(self):
        full = {o: 2.0 for o in range(100)}
        self.assertEqual(self.compare(full, essai={o: 1.0 for o in range(100)})[0]["verdict"], "mieux")
        self.assertEqual(self.compare(full, essai={o: 1.0 + 2 * (o % 2) for o in range(100)})[0]["verdict"], "égal")
        self.assertEqual(self.compare(full, essai={o: 1.0 for o in range(20)})[0]["verdict"], "égal")

    def test_reference_must_cover_the_same_pairs(self):
        found = {("a", 1): {"n": 5, "champion": "persistence-v1", "model_mae": 2.5}}

        def published(**changes):
            entry = {"horizon": 1, "n": 5, "champion": "persistence-v1", "model_mae": 2.0, **changes}
            return {"results": [{"site": "a", "versus_champion": [entry]}]}

        self.assertEqual(ablations.reference_gap(found, published()), 0.5)
        for changes in ({"n": 4}, {"horizon": 3}, {"champion": "daily-naive-v1"}):
            with self.subTest(changes), self.assertRaises(ValueError):
                ablations.reference_gap(found, published(**changes))

    def test_weather_rule_needs_both_periods_and_more_wins_than_losses(self):
        good = {"validation_ratio": 0.97, "test_ratio": 0.96, "mieux": 5, "moins bien": 1}
        self.assertEqual(ablations.weather_verdict(good), "oui")
        for change in ({"validation_ratio": 0.99}, {"test_ratio": 1.01}, {"moins bien": 5}, {"test_ratio": None}):
            with self.subTest(change):
                self.assertEqual(ablations.weather_verdict({**good, **change}), "non")


@unittest.skipIf(lightgbm is None, "lightgbm absent : installer ml/classical/requirements.txt")
class Measure(unittest.TestCase):
    def test_every_variant_is_scored_on_the_same_pairs_and_losses_are_kept(self):
        series = {name: cycle(name, seed=seed) for name, seed in (("a", 11), ("b", 12), ("c", 13))}
        result = ablations.measure(series, sky(), horizons=(1, 6), **FAST)
        keys = {v.key for v in ablations.VARIANTS}
        for mode in ablations.MODES:
            for site in series:
                for horizon in (1, 6):
                    group = [c for c in result["cases"]
                             if (c["mode"], c["site"], c["horizon"]) == (mode, site, horizon)]
                    self.assertEqual({c["variant"] for c in group}, keys)
                    self.assertEqual(len({(c["n"], c["full_mae"]) for c in group}), 1)
        summary = ablations.summarize([{"metric": "patients_waiting", **result}], (1, 6), ablations.MODES[0])
        for entry in summary.values():
            self.assertEqual(sum(entry[name] for name in ablations.VERDICTS), entry["cases"])
            self.assertEqual(entry["cases"], 6)
        self.assertGreater(summary["sans_calendrier"]["validation_ratio"], 0)
        self.assertIn("Moins bien", ablations.tables({"scopes": {"essai": {ablations.MODES[0]: summary}}}))

    def test_blocked_weather_leaves_the_other_variants(self):
        series = {name: cycle(name, seed=seed) for name, seed in (("a", 11), ("b", 12))}
        result = ablations.measure(series, None, horizons=(1,), **FAST)
        found = {c["variant"] for c in result["cases"]}
        self.assertEqual(found, {v.key for v in ablations.VARIANTS} - {"meteo"})

    def test_a_different_full_model_stops_the_ablation(self):
        series = {"a": cycle()}
        first = ablations.measure(series, None, horizons=(1,), variants=(), **FAST)
        entry = next(e for e in first["full"] if e["mode"] == "toutes_origines")
        expected = {"results": [{"site": "a", "versus_champion": [entry]}]}
        same = ablations.measure(series, None, horizons=(1,), variants=(), reference={"toutes_origines": expected},
                                 **FAST)
        self.assertEqual(same["reference_gap"], {"toutes_origines": 0.0})
        entry["model_mae"] += 0.01
        with self.assertRaises(ValueError):
            ablations.measure(series, None, horizons=(1,), variants=(), reference={"toutes_origines": expected},
                              **FAST)

    def test_real_archives_need_the_explicit_option(self):
        with self.assertRaises(SystemExit):
            ablations.main(["run", "--archives", "github=absent.csv", "--metric", "patients_waiting", "--out", "x"])


if __name__ == "__main__":
    unittest.main()
