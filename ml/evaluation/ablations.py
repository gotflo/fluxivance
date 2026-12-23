"""Ablations de LightGBM : ce qu'apporte chaque groupe de variables, sur les mêmes origines (F18, T09).

Exemples :
  python -m ml.evaluation.ablations weather --out reports/data_audit/meteo/raw/ablations_20261223
  python -m ml.evaluation.ablations run --archives boussole=A.csv github=B.csv --metric patients_waiting \
      --weather reports/data_audit/meteo/raw/ablations_20261223 \
      --reference reports/backtest/apprentissage_classique_20261212 \
      --allow-real-data --out reports/backtest/ablations_20261223
  python -m ml.evaluation.ablations summary --out reports/backtest/ablations_20261223

Chaque variante suit la recette de `ml/classical/boosting.py` sans rien y changer : mêmes hyperparamètres, même
découpage, mêmes origines. Seules les colonnes diffèrent. Le modèle complet doit d'abord retrouver les chiffres du
comparatif de référence, sinon le calcul s'arrête avant toute ablation. Trois modèles complets appris avec une autre
graine donnent la part du hasard : un écart plus petit que le leur ne prouve rien.

Météo : observations horaires d'ECCC à une seule station. Une observation n'est lisible que deux heures au moins
après son heure ; plus récente ou future, elle est refusée. L'heure réelle de diffusion de ces relevés n'est pas
prouvée : comme les archives hospitalières, ils sont étiquetés `availability=reconstructed`.

Règle fixée avant le calcul : la météo ne mérite un connecteur en service que si, aux horizons du service, elle
réduit l'erreur moyenne d'au moins 2 % sur la validation et sur le test, avec plus de cas « mieux » que de cas
« moins bien ». Le bruit des graines mesuré le 12 décembre atteignait 0,7 %.
"""
import argparse
import hashlib
import json
import math
import time
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from importlib.metadata import version
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

from ml.classical import boosting
from ml.classical.boosting import FEATURES, PARAMS, QuantileBoosting
from ml.evaluation.backtest import BASELINES, HOUR, by_origin, rolling_origin, temporal_split
from ml.evaluation.run_backtest import (FORMATS, SITES, champions, complete_origins, load_archives, pair_by_horizon,
                                        parse_archive, versus_champion)

FULL = "complet"
HORIZONS = (1, 3, 6, 12, 24)
SERVICE_HORIZONS = (1, 3, 6)
CONTEXT = 168
MODES = ("fenetres_completes", "toutes_origines")
VERDICTS = ("mieux", "égal", "moins bien")
MIN_GAIN = 0.02
TOLERANCE = 1e-9

CALENDAR = ("target_hour", "target_weekday", "target_weekend", "origin_hour")
LONG_LAGS = ("target_minus_24", "target_minus_168", "origin_minus_24")
LONG_STATS = ("mean_24", "mean_168", "std_24", "min_24", "max_24", "missing_24")
SITE_FEATURES = ("last", "lag_3", "mean_24")
WEATHER_FEATURES = ("weather_temp", "weather_temp_change_24", "weather_temp_mean_24", "weather_humidity",
                    "weather_precip_6", "weather_precip_24", "weather_wind")

STATION = "7060390"
COLLECTION = "https://api.weather.gc.ca/collections/climate-hourly/items"
USER_AGENT = "public-data-audit/1.0"
MONTHS = tuple((2026, month) for month in range(8, 13))
JOURNAL = "journal.jsonl"
DELAY = timedelta(hours=2)
# Dernière valeur connue : au-delà de six heures, elle est tenue pour absente.
MAX_AGE = 6
# Bornes plausibles, en °C, %, mm et km/h : une valeur hors bornes trahit une autre unité et fait rejeter le fichier.
FIELDS = {"TEMP": (-60, 45), "RELATIVE_HUMIDITY": (0, 100), "PRECIP_AMOUNT": (0, 150), "WIND_SPEED": (0, 200)}


class SecureRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != "https":
            raise ValueError("Redirection hors HTTPS")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_weather(folder, months=MONTHS, *, opener=None, pause=1.0):
    """Télécharge un mois par appel, garde la réponse brute et son empreinte, s'arrête au premier refus."""
    opener = opener or build_opener(SecureRedirect())
    folder.mkdir(parents=True, exist_ok=True)
    entries = []
    for index, (year, month) in enumerate(months):
        if index:
            time.sleep(pause)
        url = COLLECTION + "?" + urlencode({"f": "json", "CLIMATE_IDENTIFIER": STATION, "LOCAL_YEAR": year,
                                            "LOCAL_MONTH": month, "limit": 1000})
        entry = {"name": f"climate_mbe_{year}_{month:02d}", "url": url, "requested_at": datetime.now(UTC).isoformat()}
        try:
            with opener.open(Request(url, headers={"User-Agent": USER_AGENT}), timeout=60) as response:
                body = response.read()
                entry.update(status=response.status, content_type=response.headers.get("Content-Type"),
                             http_date=response.headers.get("Date"))
            page = json.loads(body)
            digest = hashlib.sha256(body).hexdigest()
            entry.update(path=f"{entry['name']}_{digest[:16]}.json", bytes=len(body), sha256=digest,
                         number_matched=page.get("numberMatched"), number_returned=page.get("numberReturned"))
            (folder / entry["path"]).write_bytes(body)
        except HTTPError as error:
            entry.update(status=error.code, detail=str(error))
        except (URLError, ValueError, OSError) as error:
            entry.update(detail=str(error))
        with (folder / JOURNAL).open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")
        entries.append(entry)
        if "sha256" not in entry:
            break
    return entries


class Weather:
    """Relevés horaires d'une station, par champ puis par heure UTC. Toute lecture passe par le contrôle du délai."""

    def __init__(self, readings, delay=DELAY):
        self.readings, self.delay = readings, delay

    def read(self, field, observed_at, origin_at):
        if observed_at + self.delay > origin_at:
            raise ValueError("Observation météo trop récente ou future pour cette origine.")
        return self.readings.get(field, {}).get(observed_at)


def read_weather(folder):
    """Relit les réponses brutes citées au journal, après contrôle de l'empreinte, de la page et de la station."""
    readings, files, flags = {field: {} for field in FIELDS}, [], Counter()
    entries = [json.loads(line) for line in (folder / JOURNAL).read_text(encoding="utf-8").splitlines() if line]
    for entry in entries:
        if "sha256" not in entry:
            continue
        body = (folder / entry["path"]).read_bytes()
        if hashlib.sha256(body).hexdigest() != entry["sha256"]:
            raise ValueError(f"Empreinte différente du journal : {entry['path']}")
        page = json.loads(body)
        if page["numberMatched"] != len(page["features"]):
            raise ValueError(f"Page incomplète : {entry['path']}")
        files.append({name: entry[name] for name in ("path", "sha256", "bytes")})
        for feature in page["features"]:
            row = feature["properties"]
            if row["CLIMATE_IDENTIFIER"] != STATION:
                raise ValueError(f"Station inattendue : {row['CLIMATE_IDENTIFIER']}")
            # UTC_DATE arrive sans suffixe ; LOCAL_DATE est en heure normale et ne sert pas aux jointures.
            stamp = datetime.fromisoformat(row["UTC_DATE"]).replace(tzinfo=UTC)
            for field, (low, high) in FIELDS.items():
                value = row[field]
                if row.get(field + "_FLAG"):
                    flags[f"{field} {row[field + '_FLAG']}"] += 1
                if value is None:
                    continue
                if not low <= value <= high:
                    raise ValueError(f"Valeur hors bornes, unité douteuse : {field} {value} à {stamp.isoformat()}")
                if readings[field].setdefault(stamp, float(value)) != value:
                    raise ValueError(f"Deux valeurs différentes pour {field} à {stamp.isoformat()}")
    if not files:
        raise ValueError("Aucune réponse météo exploitable au journal.")
    return Weather(readings), {"station": STATION, "files": files, "flags": dict(flags)}


def _mean(values):
    known = [v for v in values if v is not None]
    return math.fsum(known) / len(known) if known else math.nan


def _latest(values):
    """Première valeur connue d'une liste allant de la plus récente à la plus ancienne."""
    return next((float(v) for v in values if v is not None), math.nan)


def weather_features(weather, origin_at):
    """Variables météo connues à l'origine ; une heure manquante laisse la variable vide, sans remplissage."""
    newest = (origin_at - weather.delay).replace(minute=0, second=0, microsecond=0)

    def back(field, hours, skip=0):
        return [weather.read(field, newest - i * HOUR, origin_at) for i in range(skip, skip + hours)]

    def total(hours):
        values = back("PRECIP_AMOUNT", hours)
        return math.nan if None in values else math.fsum(values)

    temperature = _latest(back("TEMP", MAX_AGE))
    return [temperature, temperature - _latest(back("TEMP", MAX_AGE, skip=24)), _mean(back("TEMP", 24)),
            _latest(back("RELATIVE_HUMIDITY", MAX_AGE)), total(6), total(24), _latest(back("WIND_SPEED", MAX_AGE))]


def site_features(others, origin_at):
    """Dernière valeur connue, valeur trois heures plus tôt et moyenne sur 24 heures des autres hôpitaux.

    Les hôpitaux paraissent dans le même lot : la valeur de l'heure d'origine y est connue en même temps que celle de
    la série prévue. Aucune heure postérieure à l'origine n'est lue.
    """
    row = []
    for series in others:
        newest = (origin_at - series.start) // HOUR
        past = [series.values[i] if 0 <= i < len(series.values) else None for i in range(newest, newest - 24, -1)]
        row += [_latest(past[:MAX_AGE]), _latest(past[3:4]), _mean(past)]
    return row


class Ablation(QuantileBoosting):
    """La recette de service avec d'autres colonnes : `drop` en retire, `extra(origine)` en ajoute sous `names`.

    Le module `boosting` lit `features` et `FEATURES` à chaque appel. Les remplacer le temps du calcul garantit que
    tout le reste (découpage, arrêt anticipé, calibration, réapprentissage) est le code du service. Ne pas lancer
    deux variantes en même temps dans un même processus.
    """

    def __init__(self, drop=(), names=(), extra=None, **options):
        super().__init__(**options)
        if unknown := set(drop) - set(FEATURES):
            raise ValueError("Variables inconnues : " + ", ".join(sorted(unknown)))
        self.kept = [i for i, name in enumerate(FEATURES) if name not in drop]
        self.names = tuple(FEATURES[i] for i in self.kept) + tuple(names)
        self.extra = extra

    def fit_predict(self, *args, **options):
        base, names = boosting.features, boosting.FEATURES

        def columns(window, horizon, origin_at):
            row = base(window, horizon, origin_at)
            return [row[i] for i in self.kept] + (self.extra(origin_at) if self.extra else [])

        boosting.features, boosting.FEATURES = columns, self.names
        try:
            return super().fit_predict(*args, **options)
        finally:
            boosting.features, boosting.FEATURES = base, names


@dataclass(frozen=True)
class Variant:
    key: str
    label: str
    drop: tuple = ()
    adds: str | None = None
    seed: int | None = None


VARIANTS = (
    Variant("sans_calendrier", "Sans calendrier", drop=CALENDAR),
    Variant("sans_retards_longs", "Sans retards longs (veille, semaine)", drop=LONG_LAGS),
    Variant("sans_memoire_longue", "Sans retards longs ni statistiques de 24 et 168 heures",
            drop=LONG_LAGS + LONG_STATS),
    Variant("multisite", "Avec les deux autres hôpitaux", adds="sites"),
    Variant("meteo", "Avec la météo de Bagotville", adds="weather"),
    Variant("graine_1", "Complet, autre graine (1)", seed=20261213),
    Variant("graine_2", "Complet, autre graine (2)", seed=20261214),
    Variant("graine_3", "Complet, autre graine (3)", seed=20261215),
)


def learner(variant, others, weather, **options):
    names, extra = (), None
    if variant.adds == "sites":
        names = tuple(f"{s.site}_{name}" for s in others for name in SITE_FEATURES)
        extra = partial(site_features, others)
    elif variant.adds == "weather":
        names, extra = WEATHER_FEATURES, partial(weather_features, weather)
    params = {} if variant.seed is None else {"seed": variant.seed}
    return Ablation(variant.drop, names, extra, params=params, **options)


def verdict(interval):
    low, high = interval or (0, 0)
    return "mieux" if high < 0 else "moins bien" if low > 0 else "égal"


def compare(rows, models, horizons, context):
    """Chaque variante contre le modèle complet, sur les seuls couples où tous les modèles ont prévu."""
    common = pair_by_horizon(rows, models, horizons, context)
    variants = [name for name in models if name not in BASELINES and name != FULL]
    return [{"variant": e["model"], "horizon": e["horizon"], "n": e["n"], "mae": e["model_mae"],
             "full_mae": e["champion_mae"], "mae_diff": e["model_mae"] - e["champion_mae"], "ratio": e["ratio"],
             "mae_diff_ci": e["mae_diff_ci"], "verdict": verdict(e["mae_diff_ci"])}
            for e in versus_champion(dict.fromkeys(horizons, FULL), common, variants, horizons)]


def reference_gap(found, expected):
    """Plus grand écart de MAE avec le comparatif de référence, qui doit porter sur les mêmes couples."""
    published = {(r["site"], v["horizon"]): v for r in expected["results"] for v in r["versus_champion"]}
    if set(found) != set(published):
        raise ValueError("Le comparatif de référence ne porte pas sur les mêmes séries et horizons.")
    if any(found[key]["n"] != v["n"] or found[key]["champion"] != v["champion"] for key, v in published.items()):
        raise ValueError("Couples ou champion simple différents du comparatif de référence.")
    return max(abs(found[key]["model_mae"] - v["model_mae"]) for key, v in published.items())


def measure(series, weather, horizons=HORIZONS, context=CONTEXT, reference=None, variants=VARIANTS, **options):
    """Résultats d'une mesure, tous hôpitaux. `reference` donne, par mode, le comparatif à retrouver d'abord."""
    prepared, control = {}, {mode: {} for mode in MODES}
    for site, own in series.items():
        splits = temporal_split(len(own.values), purge=max(horizons))
        origins = {"toutes_origines": set(splits["test"]),
                   "fenetres_completes": set(complete_origins(own, splits["test"], context))}
        validation, _ = rolling_origin(own, BASELINES, horizons, splits["validation"], context=context)
        chosen = champions(validation, horizons, context)
        table, info = Ablation(**options).fit_predict(own, splits, horizons, context)
        prepared[site] = splits, origins, {**BASELINES, FULL: by_origin(table)}, {FULL: info}
        rows, _ = rolling_origin(own, prepared[site][2], horizons, splits["test"], context=context)
        for mode in MODES:
            common = pair_by_horizon([r for r in rows if r.origin in origins[mode]], prepared[site][2], horizons,
                                     context)
            control[mode].update({(site, v["horizon"]): v
                                  for v in versus_champion(chosen, common, [FULL], horizons)})
    gaps = {mode: reference_gap(control[mode], expected) for mode, expected in (reference or {}).items()}
    if any(gap > TOLERANCE for gap in gaps.values()):
        raise ValueError(f"Le modèle complet ne retrouve pas le comparatif de référence : {gaps}")

    cases, checks = [], []
    for site, own in series.items():
        splits, origins, models, infos = prepared[site]
        others = [other for name, other in sorted(series.items()) if name != site]
        for variant in variants:
            if variant.adds == "weather" and weather is None:
                continue
            table, infos[variant.key] = learner(variant, others, weather, **options).fit_predict(
                own, splits, horizons, context)
            models[variant.key] = by_origin(table)
        rows, _ = rolling_origin(own, models, horizons, splits["test"], context=context)
        for mode in MODES:
            cases += [{"site": site, "mode": mode, **case}
                      for case in compare([r for r in rows if r.origin in origins[mode]], models, horizons, context)]
        # Seconde moitié de la validation, que l'arrêt anticipé n'a pas vue.
        for key, info in infos.items():
            for horizon in horizons:
                own_check, full_check = info["validation"][horizon], infos[FULL]["validation"][horizon]
                if key != FULL and own_check and full_check:
                    checks.append({"site": site, "variant": key, "horizon": horizon, "n": own_check["n"],
                                   "mae": own_check["mae"], "full_mae": full_check["mae"],
                                   "ratio": own_check["mae"] / full_check["mae"] if full_check["mae"] else None})
    return {"reference_gap": gaps, "splits": {site: {k: [v.start, v.stop] for k, v in p[0].items()}
                                              for site, p in prepared.items()},
            "full": [{"site": site, "mode": mode, **{k: v[k] for k in ("horizon", "n", "model_mae", "champion",
                                                                       "champion_mae", "mae_diff_ci")}}
                     for mode in MODES for (site, _), v in sorted(control[mode].items())],
            "cases": cases, "validation": checks}


def geometric(ratios):
    known = [r for r in ratios if r]
    return math.exp(math.fsum(math.log(r) for r in known) / len(known)) if known else None


def summarize(reports, horizons, mode):
    """Par variante : verdicts, rapport moyen au test et sur la validation, écart moyen par mesure."""
    summary = {}
    for variant in VARIANTS:
        cases = [{"metric": r["metric"], **c} for r in reports for c in r["cases"]
                 if c["variant"] == variant.key and c["mode"] == mode and c["horizon"] in horizons]
        if not cases:
            continue
        checks = [c["ratio"] for r in reports for c in r["validation"]
                  if c["variant"] == variant.key and c["horizon"] in horizons]
        counts = Counter(c["verdict"] for c in cases)
        summary[variant.key] = {
            "label": variant.label, "cases": len(cases), **{name: counts[name] for name in VERDICTS},
            "lower_mae": sum(c["mae_diff"] < 0 for c in cases),
            "test_ratio": geometric(c["ratio"] for c in cases), "validation_ratio": geometric(checks),
            "by_horizon": {h: geometric(c["ratio"] for c in cases if c["horizon"] == h) for h in horizons},
            "by_metric": {m: {"ratio": geometric(c["ratio"] for c in cases if c["metric"] == m),
                              "mae_diff": _mean([c["mae_diff"] for c in cases if c["metric"] == m])}
                          for m in sorted({c["metric"] for c in cases})}}
    return summary


def weather_verdict(entry):
    """Applique la règle fixée avant le calcul (voir l'en-tête du module)."""
    enough = all(entry[name] is not None and entry[name] <= 1 - MIN_GAIN for name in ("validation_ratio", "test_ratio"))
    return "oui" if enough and entry["mieux"] > entry["moins bien"] else "non"


def tables(summary):
    lines = []
    for scope, modes in summary["scopes"].items():
        for mode, variants in modes.items():
            lines += [f"{scope}, {mode}", "",
                      "| Variante | Mieux | Égal | Moins bien | Erreur au test | Erreur en validation |",
                      "| --- | ---: | ---: | ---: | ---: | ---: |"]
            lines += [f"| {v['label']} | {v['mieux']} | {v['égal']} | {v['moins bien']} | {v['test_ratio']:.3f} | "
                      f"{v['validation_ratio']:.3f} |" for v in variants.values()] + [""]
    return "\n".join(lines)


def run(args, parser):
    if not args.allow_real_data:
        parser.error("Le calcul sur archive réelle exige --allow-real-data (décision documentée).")
    series, excluded, _ = load_archives(args.archives, args.metric, SITES, ZoneInfo("America/Toronto"))
    weather, source = read_weather(args.weather) if args.weather else (None, None)
    if weather:
        start, end = min(s.start for s in series.values()), max(s.at(len(s.values) - 1) for s in series.values())
        hours = [start + i * HOUR for i in range((end - start) // HOUR + 1)]
        source["missing_hours"] = {field: sum(h not in weather.readings[field] for h in hours) for field in FIELDS}
        source["hours"] = len(hours)
    reference = {mode: json.loads((args.reference / mode / args.metric / "backtest.json").read_text(encoding="utf-8"))
                 for mode in MODES} if args.reference else None
    started = time.perf_counter()
    result = measure(series, weather, reference=reference)
    files = [{"format": fmt, "file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
             for fmt, path in args.archives]
    report = {"metric": args.metric, "availability": "reconstructed", "generated_at": datetime.now(UTC).isoformat(),
              "archives": files, "excluded_ambiguous_local_hours": excluded, "context_hours": CONTEXT,
              "lightgbm": version("lightgbm"), "params": PARAMS, "weather": source,
              "weather_delay_hours": DELAY / HOUR, "seconds": round(time.perf_counter() - started, 1), **result}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"{args.metric}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("metric", "seconds", "reference_gap")}))
    return 0


def summarize_folder(args, parser):
    paths = [args.out / f"{metric}.json" for metric in FORMATS["github"]["metrics"]]
    if missing := [p.name for p in paths if not p.exists()]:
        parser.error("Mesures manquantes : " + ", ".join(missing))
    reports = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
    summary = {"availability": "reconstructed", "min_gain": MIN_GAIN, "scopes": {
        name: {mode: summarize(reports, horizons, mode) for mode in MODES}
        for name, horizons in (("horizons_service", SERVICE_HORIZONS), ("tous_horizons", HORIZONS))}}
    entry = summary["scopes"]["horizons_service"][MODES[0]].get("meteo")
    summary["weather_connector"] = weather_verdict(entry) if entry else "BLOCKED"
    (args.out / "synthese.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(tables(summary))
    print("Connecteur météo en service :", summary["weather_connector"])
    return 0


def download(args, parser):
    entries = fetch_weather(args.out)
    for entry in entries:
        print(json.dumps(entry, ensure_ascii=False))
    return 0 if len(entries) == len(MONTHS) and all("sha256" in e for e in entries) else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    weather = commands.add_parser("weather", help="Télécharger les observations horaires, un mois par appel")
    weather.add_argument("--out", type=Path, required=True)
    weather.set_defaults(action=download)
    measured = commands.add_parser("run", help="Mesurer les variantes sur une mesure hospitalière")
    measured.add_argument("--archives", nargs="+", type=parse_archive, required=True, metavar="FORMAT=CHEMIN")
    measured.add_argument("--metric", choices=sorted(FORMATS["github"]["metrics"]), required=True)
    measured.add_argument("--weather", type=Path, help="Dossier rempli par la commande weather")
    measured.add_argument("--reference", type=Path, help="Comparatif que le modèle complet doit retrouver")
    measured.add_argument("--allow-real-data", action="store_true")
    measured.add_argument("--out", type=Path, required=True)
    measured.set_defaults(action=run)
    summary = commands.add_parser("summary", help="Réunir les trois mesures et trancher sur la météo")
    summary.add_argument("--out", type=Path, required=True)
    summary.set_defaults(action=summarize_folder)
    args = parser.parse_args(argv)
    return args.action(args, parser)


if __name__ == "__main__":
    raise SystemExit(main())
