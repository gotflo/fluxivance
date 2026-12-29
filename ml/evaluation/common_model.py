"""Apprendre de toutes les urgences des archives aide-t-il à prévoir les hôpitaux suivis ?

  python -m ml.evaluation.common_model run --archives boussole=A.csv github=B.csv --metric patients_waiting \
      --reference reports/backtest/apprentissage_classique_20261212 --allow-real-data --out DOSSIER
  python -m ml.evaluation.common_model replay --archives boussole=A.csv github=B.csv --metric patients_waiting \
      --copy data/local/copies_vm/DATE --start 2026-12-13T08:00:00+00:00 --end 2026-12-23T03:00:00+00:00 \
      --allow-real-data --out DOSSIER
  python -m ml.evaluation.common_model summary --out DOSSIER

`run` compare les recettes de `ml/classical/common.py` au modèle de service sur les archives, mêmes origines et même
découpage que le comparatif du 12 décembre, que la référence doit d'abord retrouver. `replay` refait l'exercice sur
les relevés réellement reçus : apprentissage arrêté à `--start`, puis prévisions sur les lots suivants, avec les
seules révisions connues à chaque instant. Les autres urgences ne servent qu'à apprendre, jamais à juger.

Règle fixée avant le calcul, aux horizons du service (1, 3 et 6 heures) :
1. la recette retenue est celle dont l'erreur est la plus basse sur la seconde moitié de la validation ;
2. elle doit réduire l'erreur d'au moins 2 % sur la validation et sur le test, fenêtres complètes, avec plus de cas
   « mieux » que de cas « moins bien » ;
3. au rejeu, elle doit se tromper moins que le modèle de service, sans plus de cas « moins bien » que de « mieux ».
Si une condition manque, le modèle de service ne change pas.

Le témoin `deux_locaux` a été ajouté après la première lecture des archives, pour interpréter le résultat. Il ne peut
pas être retenu et ne change ni la règle ni les trois recettes.

Les archives n'ont pas d'heure de première disponibilité : résultats étiquetés `availability=reconstructed`.
"""
import argparse
import csv
import hashlib
import json
import math
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from functools import partial
from importlib.metadata import version
from pathlib import Path
from zoneinfo import ZoneInfo

from ml.baselines.hospital import predict as reference
from ml.classical.boosting import design, features
from ml.classical.common import COMMON_PARAMS, CONTROL, LOCAL, RECIPES, CommonBoosting, Stages, site_rows
from ml.classical.train import PUBLICATION, real_series, splits
from ml.evaluation.ablations import (CONTEXT, FULL, MIN_GAIN, MODES, SERVICE_HORIZONS, TOLERANCE, VERDICTS, compare,
                                     geometric, reference_gap, verdict)
from ml.evaluation.backtest import (BASELINES, HOUR, block_bootstrap_ci, by_origin, hourly_grid, rolling_origin,
                                    temporal_split)
from ml.evaluation.replay import DRAWS, mean, replay
from ml.evaluation.run_backtest import (FORMATS, SITES, champions, complete_origins, load_archives, pair_by_horizon,
                                        parse_archive, versus_champion)
from packages.features.hospital import as_utc

ZONE = ZoneInfo("America/Toronto")
# Le découpage du comparatif du 12 décembre retire 24 heures aux frontières, pour son horizon le plus long.
PURGE = 24
COMPARED = (*RECIPES, CONTROL)


def archive_sites(sources):
    """Toutes les urgences présentes dans les archives."""
    found = set()
    for fmt, path in sources:
        with open(path, newline="", encoding="utf-8") as stream:
            found.update(row[FORMATS[fmt]["site"]] for row in csv.DictReader(stream))
    return tuple(sorted(found))


def known_at(series, until):
    """Série limitée aux heures publiées à `until`, ou None si rien ne l'était."""
    points = [(series.at(i), v) for i, v in enumerate(series.values) if series.at(i) + PUBLICATION <= until]
    return hourly_grid(points, site=series.site, metric=series.metric) if points else None


def learn(own, others, ranges, horizons, context=CONTEXT, workers=1, **options):
    """Recettes apprises par (hôpital, horizon), et relevé du modèle commun.

    `own` et `others` : séries d'une même mesure, par urgence. `ranges` : plages d'entraînement et de validation,
    les mêmes pour chaque hôpital suivi.
    """
    start = {s.start for s in own.values()}
    if len(start) != 1 or len({len(s.values) for s in own.values()}) != 1:
        raise ValueError("Les hôpitaux suivis n'ont pas la même période.")
    start, stages, learner = start.pop(), Stages.of(*ranges), CommonBoosting(**options)
    everyone = [*own.values(), *(s for name, s in sorted(others.items()) if name not in own)]
    fitted, info = {}, {}
    with ProcessPoolExecutor(workers) if workers > 1 else _Here() as pool:
        for horizon in horizons:
            build = partial(site_rows, start=start, stop=stages.stop, horizon=horizon, context=context)
            rows = list(pool.map(build, everyone))
            *common, info[horizon] = learner.fit_common(rows, stages)
            for site, mine in zip(own, rows):
                recipes = learner.fit_site(mine, stages, common)
                if recipes:
                    fitted[site, horizon] = recipes
    return fitted, info


class _Here:
    """Même interface qu'un groupe de processus, sans en ouvrir : pour les tests et les petits calculs."""

    map = staticmethod(map)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def forecasts(series, fitted, origins, horizons, name, context=CONTEXT):
    """Prévisions d'une recette pour chaque (origine, horizon)."""
    table = {}
    for horizon in horizons:
        if (series.site, horizon) not in fitted:
            continue
        rows, _, kept = design(series, origins, horizon, context)
        predictions = fitted[series.site, horizon][name].predict(rows, [series.values[o] for o in kept])
        table.update({(int(origin), horizon): p for origin, p in zip(kept, predictions)})
    return table


def validation_checks(fitted):
    """Erreur de chaque recette sur la seconde moitié de la validation, rapportée à celle du service."""
    return [{"site": site, "horizon": horizon, "variant": name, "n": recipes[name].validation["n"],
             "mae": recipes[name].validation["mae"], "full_mae": recipes[LOCAL].validation["mae"],
             "ratio": recipes[name].validation["mae"] / recipes[LOCAL].validation["mae"]
             if recipes[LOCAL].validation["mae"] else None,
             "raw_coverage": recipes[name].validation["raw_coverage"], "margin": recipes[name].validation["margin"]}
            for (site, horizon), recipes in sorted(fitted.items()) for name in (LOCAL, *COMPARED)]


def coverage(rows, models):
    """Part des valeurs réelles dans l'intervalle prévu à 80 %, par modèle et horizon."""
    groups = {}
    for r in rows:
        if r.model in models:
            groups.setdefault((r.model, r.horizon), []).append(r.prediction.q10 <= r.actual <= r.prediction.q90)
    return [{"model": m, "horizon": h, "n": len(hits), "coverage": mean(hits)} for (m, h), hits in
            sorted(groups.items())]


def measure(own, others, horizons=SERVICE_HORIZONS, context=CONTEXT, expected=None, workers=1, **options):
    """Résultats d'une mesure sur les archives. `expected` : comparatif de référence par lecture."""
    cut = {site: temporal_split(len(s.values), purge=PURGE) for site, s in own.items()}
    parts = next(iter(cut.values()))
    fitted, info = learn(own, others, (parts["train"], parts["validation"]), horizons, context, workers, **options)
    cases, covered, control = [], [], {mode: {} for mode in MODES}
    for site, series in own.items():
        test = cut[site]["test"]
        models = {**BASELINES, **{FULL if name == LOCAL else name: by_origin(
            forecasts(series, fitted, test, horizons, name, context)) for name in (LOCAL, *COMPARED)}}
        validation, _ = rolling_origin(series, BASELINES, horizons, cut[site]["validation"], context=context)
        chosen = champions(validation, horizons, context)
        every, _ = rolling_origin(series, models, horizons, test, context=context)
        whole = set(complete_origins(series, test, context))
        for mode in MODES:
            rows = [r for r in every if mode == "toutes_origines" or r.origin in whole]
            cases += [{"site": site, "mode": mode, **case} for case in compare(rows, models, horizons, context)]
            covered += [{"site": site, "mode": mode, **c} for c in coverage(rows, (FULL, *COMPARED))]
            alone = {**BASELINES, FULL: models[FULL]}
            common = pair_by_horizon([r for r in rows if r.model in alone], alone, horizons, context)
            control[mode].update({(site, v["horizon"]): v for v in versus_champion(chosen, common, [FULL], horizons)})
    gaps = {}
    for mode, report in (expected or {}).items():
        kept = {"results": [{**r, "versus_champion": [v for v in r["versus_champion"] if v["horizon"] in horizons]}
                            for r in report["results"]]}
        gaps[mode] = reference_gap(control[mode], kept)
    if any(gap > TOLERANCE for gap in gaps.values()):
        raise ValueError(f"Le modèle de service ne retrouve pas le comparatif de référence : {gaps}")
    return {"reference_gap": gaps, "splits": {k: [v.start, v.stop] for k, v in parts.items()},
            "common": info, "cases": cases, "coverage": covered, "validation": validation_checks(fitted)}


class Replayed:
    """Une recette présentée au rejeu comme un paquet de service : mêmes contextes, mêmes abstentions."""

    def __init__(self, fitted, metric, name, data_until, context=CONTEXT):
        self.fitted, self.metric, self.name = fitted, metric, name
        self.data_until, self.context = data_until, context

    def predict(self, snapshot, generated_at, horizon):
        _, reason = reference(snapshot, generated_at, horizon, "persistence-v1")
        if reason:
            return None, reason
        recipes = self.fitted.get((snapshot["site"], horizon))
        if recipes is None or snapshot["metric"] != self.metric:
            return None, "model_not_trained"
        window = tuple(reversed(snapshot["hourly_lags"][:self.context]))
        row = features(window, horizon, datetime.fromisoformat(snapshot["origin_at"]))
        return recipes[self.name].predict([row], [window[-1]])[0], None


def share(errors, others):
    """Erreur moyenne rapportée à une autre, ou None si cette autre est nulle."""
    return mean(errors) / mean(others) if any(others) else None


def replayed_cases(cases, metric, compared=COMPARED, against="lightgbm"):
    """Chaque recette contre `against` et contre le dernier relevé connu, sur les mêmes échéances."""
    results = []
    for (site, measured, horizon), rows in sorted(cases.items()):
        if measured != metric:
            continue
        for name in compared:
            kept = [(actual, a) for actual, a in rows if a[against] and a[name] and a["persistence-v1"]]
            if not kept:
                continue
            own, full, simple = ([abs(a[key][0] - actual) for actual, a in kept]
                                 for key in (name, against, "persistence-v1"))
            interval = block_bootstrap_ci([a - b for a, b in zip(own, full)], draws=DRAWS)
            results.append({
                "site": site, "horizon": horizon, "variant": name, "n": len(kept), "mae": mean(own),
                "full_mae": mean(full), "persistence_mae": mean(simple), "ratio": share(own, full),
                "persistence_ratio": share(own, simple), "full_persistence_ratio": share(full, simple),
                "mae_diff_ci": interval, "verdict": verdict(interval),
                "coverage": mean([a[name][1] <= actual <= a[name][2] for actual, a in kept]),
                "full_coverage": mean([a[against][1] <= actual <= a[against][2] for actual, a in kept])})
    return results


def tally(cases):
    counts = Counter(c["verdict"] for c in cases)
    return {"cases": len(cases), **{name: counts[name] for name in VERDICTS},
            "ratio": geometric(c["ratio"] for c in cases)}


def summarize(archives, replays, candidates=RECIPES, compared=COMPARED):
    """Applique la règle de l'en-tête. `archives` et `replays` : un rapport par mesure."""
    recipes = {}
    for name in compared:
        checks = [c for r in archives for c in r["validation"] if c["variant"] == name]
        entry = {"validation_ratio": geometric(c["ratio"] for c in checks), "validation_cases": len(checks)}
        for mode in MODES:
            cases = [{"metric": r["metric"], **c} for r in archives for c in r["cases"]
                     if c["variant"] == name and c["mode"] == mode]
            entry[mode] = {**tally(cases),
                           "by_horizon": {h: tally([c for c in cases if c["horizon"] == h]) for h in
                                          sorted({c["horizon"] for c in cases})},
                           "by_metric": {m: tally([c for c in cases if c["metric"] == m]) for m in
                                         sorted({c["metric"] for c in cases})}}
        cases = [{"metric": r["metric"], **c} for r in replays for c in r["cases"] if c["variant"] == name]
        if cases:
            entry["rejeu"] = {**tally(cases), "by_horizon": {
                h: {**tally(group), "persistence_ratio": geometric(c["persistence_ratio"] for c in group),
                    "full_persistence_ratio": geometric(c["full_persistence_ratio"] for c in group),
                    "coverage": mean([c["coverage"] for c in group]),
                    "full_coverage": mean([c["full_coverage"] for c in group])}
                for h in sorted({c["horizon"] for c in cases}) for group in [[c for c in cases if c["horizon"] == h]]}}
        recipes[name] = entry
    chosen = min(candidates, key=lambda name: recipes[name]["validation_ratio"])
    entry, test = recipes[chosen], recipes[chosen][MODES[0]]
    conditions = {
        "validation": entry["validation_ratio"] <= 1 - MIN_GAIN,
        "test": test["ratio"] <= 1 - MIN_GAIN,
        "plus_de_mieux_au_test": test["mieux"] > test["moins bien"],
        "rejeu": (entry["rejeu"]["ratio"] < 1 and entry["rejeu"]["moins bien"] <= entry["rejeu"]["mieux"])
        if "rejeu" in entry else None}
    decision = "BLOCKED" if None in conditions.values() else "oui" if all(conditions.values()) else "non"
    return {"availability": "reconstructed", "min_gain": MIN_GAIN, "recipes": recipes, "chosen": chosen,
            "conditions": conditions, "decision": decision}


def tables(summary):
    lines = []
    for title, key in (("Test sur les archives, fenêtres complètes", MODES[0]),
                       ("Test sur les archives, toutes les origines", MODES[1]),
                       ("Rejeu sur les relevés reçus", "rejeu")):
        found = {name: e for name, e in summary["recipes"].items() if key in e}
        if not found:
            continue
        lines += [title, "", "| Recette | Mieux | Égal | Moins bien | Erreur / service | Erreur / service en validation |",
                  "| --- | ---: | ---: | ---: | ---: | ---: |"]
        lines += [f"| {name} | {e[key]['mieux']} | {e[key]['égal']} | {e[key]['moins bien']} | {e[key]['ratio']:.3f} | "
                  f"{e['validation_ratio']:.3f} |" for name, e in found.items()]
        lines += ["", "| Recette | " + " | ".join(f"{h} h" for h in next(iter(found.values()))[key]["by_horizon"]) +
                  " |", "| --- | " + " | ".join("---:" for _ in next(iter(found.values()))[key]["by_horizon"]) + " |"]
        lines += [f"| {name} | " + " | ".join(f"{v['ratio']:.3f}" for v in e[key]["by_horizon"].values()) + " |"
                  for name, e in found.items()] + [""]
    return "\n".join(lines)


def provenance(args, **extra):
    files = [{"format": fmt, "file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
             for fmt, path in args.archives]
    return {"metric": args.metric, "availability": "reconstructed", "generated_at": datetime.now(UTC).isoformat(),
            "archives": files, "context_hours": CONTEXT, "horizons": SERVICE_HORIZONS,
            "lightgbm": version("lightgbm"), "common_params": COMMON_PARAMS, **extra}


def save(args, name, report, started):
    report["seconds"] = round(time.perf_counter() - started, 1)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / name).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"fichier": name, "secondes": report["seconds"]}))


def run(args, parser):
    started = time.perf_counter()
    everyone, excluded, _ = load_archives(args.archives, args.metric, archive_sites(args.archives), ZONE)
    expected = {mode: json.loads((args.reference / mode / args.metric / "backtest.json").read_text(encoding="utf-8"))
                for mode in MODES} if args.reference else None
    own = {site: everyone.pop(site) for site in SITES}
    result = measure(own, everyone, expected=expected, workers=args.workers)
    save(args, f"{args.metric}.json", provenance(args, excluded_ambiguous_local_hours=excluded, **result), started)
    return 0


def run_replay(args, parser):
    from ml.evaluation.prospective import opened

    started = time.perf_counter()
    start, end = as_utc(args.start), as_utc(args.end)
    everyone, _, _ = load_archives(args.archives, args.metric, archive_sites(args.archives), ZONE)
    others = {site: known for site, s in everyone.items() if site not in SITES and (known := known_at(s, start))}
    with opened(args.copy) as db:
        found, _ = real_series(args.archives, db, start)
        own = {site: s for (site, metric), s in found.items() if metric == args.metric}
        ranges = splits(len(next(iter(own.values())).values), max(SERVICE_HORIZONS))
        fitted, info = learn(own, others, ranges, SERVICE_HORIZONS, workers=args.workers)
        models = {name: Replayed(fitted, args.metric, name, start) for name in (LOCAL, *COMPARED)}
        cases, _ = replay(db, models.pop(LOCAL), SITES, SERVICE_HORIZONS, start, end, others=models)
    save(args, f"rejeu_{args.metric}.json", provenance(
        args, start=start.isoformat(), end=end.isoformat(), copy=args.copy.name if args.copy else None, common=info,
        validation=validation_checks(fitted), cases=replayed_cases(cases, args.metric)), started)
    return 0


def summarize_folder(args, parser):
    metrics = sorted(FORMATS["github"]["metrics"])
    if missing := [m for m in metrics if not (args.out / f"{m}.json").exists()]:
        parser.error("Mesures manquantes : " + ", ".join(missing))
    archives = [json.loads((args.out / f"{m}.json").read_text(encoding="utf-8")) for m in metrics]
    paths = [args.out / f"rejeu_{m}.json" for m in metrics]
    replays = [json.loads(p.read_text(encoding="utf-8")) for p in paths] if all(p.exists() for p in paths) else []
    summary = summarize(archives, replays)
    (args.out / "synthese.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(tables(summary))
    print("Recette retenue :", summary["chosen"], "; conditions :", summary["conditions"])
    print("Place en ombre :", summary["decision"])
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, action, text in (("run", run, "Comparer sur les archives"),
                               ("replay", run_replay, "Rejouer sur les relevés reçus")):
        command = commands.add_parser(name, help=text)
        command.add_argument("--archives", nargs="+", type=parse_archive, required=True, metavar="FORMAT=CHEMIN")
        command.add_argument("--metric", choices=sorted(FORMATS["github"]["metrics"]), required=True)
        command.add_argument("--workers", type=int, default=4, help="Processus qui préparent les variables")
        command.add_argument("--allow-real-data", action="store_true")
        command.add_argument("--out", type=Path, required=True)
        command.set_defaults(action=action)
        if action is run:
            command.add_argument("--reference", type=Path, help="Comparatif que le modèle de service doit retrouver")
        else:
            command.add_argument("--copy", type=Path, help="Copie de la VM à restaurer. Par défaut : connexion PG*.")
            command.add_argument("--start", type=datetime.fromisoformat, required=True)
            command.add_argument("--end", type=datetime.fromisoformat, required=True)
    summary = commands.add_parser("summary", help="Réunir les trois mesures et appliquer la règle")
    summary.add_argument("--out", type=Path, required=True)
    summary.set_defaults(action=summarize_folder)
    args = parser.parse_args(argv)
    if args.command != "summary" and not args.allow_real_data:
        parser.error("Données réelles : ajouter --allow-real-data après décision explicite.")
    return args.action(args, parser)


if __name__ == "__main__":
    raise SystemExit(main())
