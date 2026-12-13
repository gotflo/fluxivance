"""Backtest rolling-origin des baselines sur une archive horaire qualifiée (CSV), ou sur une série synthétique.

Exemples :
  python -m ml.evaluation.run_backtest --synthetic --out reports/backtest/synthetique
  python -m ml.evaluation.run_backtest --csv ARCHIVE.csv --format github --allow-real-data --out reports/backtest/...
  python -m ml.evaluation.run_backtest --archives boussole=A.csv github=B.csv --models chronos2,timesfm25 \
      --device cuda --allow-real-data --out reports/backtest/...
  python -m ml.evaluation.run_backtest --archives boussole=A.csv github=B.csv --models lightgbm \
      --allow-real-data --out reports/backtest/...

Plusieurs archives d'une même origine sont réunies heure par heure : le recouvrement n'est compté qu'une fois et
deux valeurs renseignées qui diffèrent sont écartées. Les challengers neuronaux (`--models`) sont chargés depuis
`--checkpoints`, après contrôle des empreintes, et prévoient sur les mêmes origines que les baselines. Le modèle
d'apprentissage classique (`lightgbm`) est entraîné sur chaque série, sans jamais lire le test.
`--complete-windows` limite le test aux origines dont la fenêtre de contexte est complète : c'est la règle
d'abstention de TimesFM 2.5, qui permet de retrouver les couples du comparatif neuronal sans recharger ses poids.

Les archives historiques n'ont pas d'heure de première disponibilité vérifiable : leurs résultats sont
étiquetés `availability=reconstructed` et restent séparés de la validation prospective. L'option
`--allow-real-data` matérialise la décision humaine requise avant tout calcul sur données réelles.
"""
import argparse
import csv
import json
import math
import time
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from ml.evaluation.backtest import (BASELINES, Prediction, block_bootstrap_ci, by_origin, conformal_intervals,
                                    context_window, hourly_grid, paired, precomputed, reachable, rolling_origin,
                                    score, seasonal_scale, temporal_split)

FORMATS = {
    "github": {"time": "ts_local", "site": "facility_id",
               "metrics": {"patients_waiting": "waiting", "patients_present": "present",
                           "occupancy_pct": "stretcher_occupancy_pct"}},
    "boussole": {"time": "ts", "site": "facility_id",
                 "metrics": {"patients_waiting": "waiting", "patients_present": "present",
                             "occupancy_pct": "occ_pct"}},
}
SITES = ("51218394", "51224541", "51221364")
LEARNERS = ("lightgbm",)
CHAMPION_DRAWS = 2000


def local_to_utc(text, zone):
    """Heure locale sans décalage : les heures ambiguës (repli) et inexistantes (avance) sont exclues."""
    naive = datetime.fromisoformat(text)
    first = naive.replace(tzinfo=zone, fold=0)
    second = naive.replace(tzinfo=zone, fold=1)
    if first.utcoffset() != second.utcoffset():
        return None
    stamp = first.astimezone(UTC)
    if stamp.astimezone(zone).replace(tzinfo=None) != naive:
        return None
    return stamp


def read_points(path, fmt, metric, sites, zone):
    spec = FORMATS[fmt]
    column = spec["metrics"][metric]
    points = {site: {} for site in sites}
    excluded = 0
    with open(path, newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            site = row[spec["site"]]
            if site not in points:
                continue
            stamp = local_to_utc(row[spec["time"]], zone)
            if stamp is None:
                excluded += 1
                continue
            raw = (row.get(column) or "").strip()
            points[site][stamp] = float(raw) if raw else None
    return points, excluded


def merge_points(parts, sites):
    """Réunit des archives de la même origine : une heure présente dans plusieurs archives n'est gardée qu'une fois.

    Une valeur renseignée complète une heure vide. Deux valeurs renseignées et différentes s'écartent l'une l'autre :
    l'heure devient un trou et le conflit est compté.
    """
    merged = {site: {} for site in sites}
    stats = {site: {"overlap_hours": 0, "conflicts": 0} for site in sites}
    for points in parts:
        for site, values in points.items():
            target, conflicted = merged[site], set()
            for stamp, value in values.items():
                if stamp not in target:
                    target[stamp] = value
                    continue
                stats[site]["overlap_hours"] += 1
                if stamp in conflicted or value is None:
                    continue
                if target[stamp] is None:
                    target[stamp] = value
                elif target[stamp] != value:
                    target[stamp] = None
                    conflicted.add(stamp)
                    stats[site]["conflicts"] += 1
    return merged, stats


def load_archives(sources, metric, sites, zone):
    parts, excluded = [], 0
    for fmt, path in sources:
        points, skipped = read_points(path, fmt, metric, sites, zone)
        parts.append(points)
        excluded += skipped
    merged, stats = merge_points(parts, sites)
    series = {site: hourly_grid(values.items(), site=site, metric=metric)
              for site, values in merged.items() if values}
    return series, excluded, stats


class NeuralBatch:
    """Relie un challenger au banc d'essai et mesure son temps de calcul et sa mémoire GPU."""

    def __init__(self, challenger, torch=None):
        self.challenger, self.torch = challenger, torch
        self.windows, self.seconds, self.peak_extra_mb = 0, 0.0, 0.0

    def __call__(self, windows, horizon):
        cuda = self.torch is not None and self.torch.cuda.is_available()
        if cuda:
            self.torch.cuda.synchronize()
            before = self.torch.cuda.memory_allocated()
            self.torch.cuda.reset_peak_memory_stats()
        started = time.perf_counter()
        quantiles = self.challenger.quantiles(windows, horizon)
        if cuda:
            self.torch.cuda.synchronize()
            extra = (self.torch.cuda.max_memory_allocated() - before) / 2**20
            self.peak_extra_mb = max(self.peak_extra_mb, extra)
        self.seconds += time.perf_counter() - started
        self.windows += len(windows)
        return [None if q is None else Prediction(q[1], q[0], q[2]) for q in quantiles]


def load_challengers(keys, root, device):
    from importlib.metadata import version

    import torch

    from ml.deep.challengers import CHECKPOINTS, Challenger

    manifest = json.loads(CHECKPOINTS.read_text(encoding="utf-8"))
    loaded, resources = {}, {}
    for key in keys:
        if device == "cuda":
            torch.cuda.synchronize()
        before = torch.cuda.memory_allocated() if device == "cuda" else 0
        started = time.perf_counter()
        challenger = Challenger.load(key, root / key, device=device)
        resources[key] = {
            "repository": manifest[key]["repository"], "revision": challenger.revision,
            "package": f"{manifest[key]['package']} {version(manifest[key]['package'])}",
            "device": device, "load_seconds": round(time.perf_counter() - started, 2),
            "weights_gpu_mb": round((torch.cuda.memory_allocated() - before) / 2**20, 1) if device == "cuda" else None,
        }
        loaded[key] = NeuralBatch(challenger, torch if device == "cuda" else None)
    resources["environment"] = {
        "torch": torch.__version__, "cuda": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(0) if device == "cuda" else None,
    }
    return loaded, resources


def synthetic_series(days=60, seed=7):
    """Série explicitement synthétique : cycle quotidien, effet week-end, bruit et trous."""
    import random

    rng = random.Random(seed)
    start = datetime(2026, 1, 5, tzinfo=UTC)
    points = []
    for h in range(days * 24):
        stamp = start + timedelta(hours=h)
        base = 18 + 10 * math.sin(2 * math.pi * ((h % 24) - 9) / 24) + (4 if stamp.weekday() >= 5 else 0)
        value = max(0.0, round(base + rng.gauss(0, 2.5)))
        points.append((stamp, None if rng.random() < 0.03 else value))
    return {"synthetic-site": hourly_grid(points, site="synthetic-site", metric="patients_waiting")}


def load_learners(keys):
    from ml.classical.boosting import QuantileBoosting

    return {key: QuantileBoosting() for key in keys}


def complete_origins(series, origins, context):
    """Origines dont la fenêtre compte `context` heures, toutes observées."""
    complete = []
    for origin in origins:
        window = context_window(series.values, origin, context)
        if window is not None and len(window) == context and None not in window:
            complete.append(origin)
    return complete


def evaluate(series, horizons, context, challengers=None, learners=None, complete_windows=False):
    splits = temporal_split(len(series.values), purge=max(horizons))
    test = complete_origins(series, splits["test"], context) if complete_windows else splits["test"]
    validation, _ = rolling_origin(series, BASELINES, horizons, splits["validation"], context=context)
    models = dict(BASELINES)
    for name in list(BASELINES):
        models[name + "+conformal80"] = conformal_intervals(
            BASELINES[name], [r for r in validation if r.model == name], coverage=0.8)
    # Zéro-shot : les challengers ne voient ni l'entraînement ni la validation, seulement les fenêtres de test.
    for name, predict_batch in (challengers or {}).items():
        models[name] = precomputed(predict_batch, series, test, horizons, context=context)
    # Apprentissage sur l'entraînement et la validation, jamais sur le test (voir ml/classical/boosting.py).
    learned = {}
    for name, learner in (learners or {}).items():
        table, learned[name] = learner.fit_predict(series, splits, horizons, context, test_origins=test)
        models[name] = by_origin(table)
    rows, abstentions = rolling_origin(series, models, horizons, test, context=context)
    common = pair_by_horizon(rows, models, horizons, context)
    train_values = series.values[:splits["train"].stop]
    scores = score(common, scale=seasonal_scale(train_values))
    chosen = champions(validation, horizons, context)
    second_half = splits["validation"].start + len(splits["validation"]) // 2
    return {
        "versus_champion": versus_champion(chosen, common, [*(challengers or {}), *(learners or {})], horizons),
        "champion_validation": champion_validation(validation, chosen, second_half),
        "learners": learned,
        "complete_windows": complete_windows,
        "site": series.site, "metric": series.metric,
        "start_utc": series.start.isoformat(), "hours": len(series.values), "coverage": series.coverage,
        "splits": {k: [v.start, v.stop] for k, v in splits.items()},
        "test_origins_paired": len({(r.origin, r.horizon) for r in common}),
        "abstentions": abstentions,
        "scores": [asdict(s) for s in scores],
    }


def pair_by_horizon(rows, models, horizons, context):
    """Appariement horizon par horizon, entre les modèles qui peuvent y prévoir.

    Une méthode saisonnière hors de portée (contexte trop court, horizon au-delà de sa période) est écartée de cet
    horizon, au lieu d'en vider tous les couples.
    """
    return [row for horizon in horizons
            for row in paired([r for r in rows if r.horizon == horizon],
                              [name for name, model in models.items() if reachable(model, horizon, context)])]


def champions(validation_rows, horizons, context):
    """Méthode simple de plus faible MAE pour chaque horizon, choisie sur la seule validation."""
    best = {}
    for s in score(pair_by_horizon(validation_rows, BASELINES, horizons, context)):
        if s.horizon not in best or s.mae < best[s.horizon][1]:
            best[s.horizon] = (s.model, s.mae)
    return {horizon: name for horizon, (name, _) in best.items()}


def champion_validation(validation_rows, chosen, since):
    """MAE du champion sur la seconde moitié de la validation (origines >= since), là où le modèle appris est jugé
    sans avoir servi à l'arrêt anticipé. Permet de comparer une variante sans regarder le test."""
    result = {}
    for horizon, name in chosen.items():
        errors = [abs(r.prediction.q50 - r.actual) for r in validation_rows
                  if r.model == name and r.horizon == horizon and r.origin >= since]
        if errors:
            result[horizon] = {"model": name, "n": len(errors), "mae": math.fsum(errors) / len(errors)}
    return result


def versus_champion(chosen, test_rows, challengers, horizons):
    """Compare chaque challenger au champion simple de l'horizon (`champions`, choisi sur la seule validation).

    L'écart de MAE est apparié origine par origine ; son intervalle bootstrap par blocs tient compte de
    l'autocorrélation horaire, avec assez de tirages pour qu'un verdict proche de la limite ne dépende pas du hasard.
    """
    rows = {(r.model, r.horizon, r.origin): r for r in test_rows}
    entries = []
    for name in challengers:
        for horizon in horizons:
            if horizon not in chosen:
                continue
            champion = chosen[horizon]
            pairs = [(row, rows[(champion, horizon, origin)]) for (model, h, origin), row in sorted(rows.items())
                     if model == name and h == horizon and (champion, horizon, origin) in rows]
            if not pairs:
                continue
            errors = [abs(a.prediction.q50 - a.actual) for a, _ in pairs]
            reference = [abs(b.prediction.q50 - b.actual) for _, b in pairs]
            model_mae, champion_mae = math.fsum(errors) / len(pairs), math.fsum(reference) / len(pairs)
            entries.append({
                "model": name, "horizon": horizon, "champion": champion, "n": len(pairs),
                "model_mae": model_mae, "champion_mae": champion_mae,
                "ratio": model_mae / champion_mae if champion_mae else None,
                "mae_diff_ci": block_bootstrap_ci([e - r for e, r in zip(errors, reference)], draws=CHAMPION_DRAWS),
            })
    return entries


def markdown(report):
    lines = [f"# Backtest rolling-origin : {report['label']}", "",
             f"Disponibilité : **{report['availability']}**. Généré le {report['generated_at']}. "
             "Résultats rétrospectifs : ils ne valident aucune prévision prospective.", ""]
    if report.get("merge"):
        lines += ["Archives réunies heure par heure : " + ", ".join(
            f"{site} ({stats['overlap_hours']} heures en double, {stats['conflicts']} conflit(s))"
            for site, stats in report["merge"].items()) + ".", ""]
    for key, info in (report.get("challengers") or {}).items():
        if key == "environment":
            continue
        gpu = "" if info["weights_gpu_mb"] is None else (
            f", poids {info['weights_gpu_mb']:.0f} Mo en mémoire GPU, pic de calcul {info['peak_extra_mb']:.0f} Mo")
        lines.append(f"- {key} : {info['repository']} à la révision `{info['revision'][:12]}`, {info['package']}, "
                     f"{info['device']}, chargement {info['load_seconds']:.1f} s, "
                     f"{info['ms_per_window']:.1f} ms par fenêtre sur {info['windows']} fenêtres{gpu}.")
    if report.get("challengers"):
        lines.append("")
    if report.get("complete_windows"):
        lines += ["Test limité aux origines dont la fenêtre de contexte est complète (règle d'abstention de "
                  "TimesFM 2.5).", ""]
    for result in report["results"]:
        lines += [f"## {result['site']}, {result['metric']}", "",
                  f"{result['hours']} heures, couverture {result['coverage']:.1%}, "
                  f"{result['test_origins_paired']} couples (origine, horizon) appariés en test.", ""]
        for name, info in (result.get("learners") or {}).items():
            lines.append(f"- {name} : apprentissage {info['fit_seconds']:.1f} s, prévision en lot "
                         f"{1000 * info['predict_seconds'] / max(1, info['windows']):.2f} ms par fenêtre, "
                         f"modèles {info['model_bytes'] / 1024:.0f} Ko. Seconde moitié de la validation :")
            champion = result.get("champion_validation") or {}
            for horizon, check in (info.get("validation") or {}).items():
                if check is None:
                    lines.append(f"  - h={horizon} : historique insuffisant, abstention.")
                    continue
                best = champion.get(horizon) or champion.get(str(horizon))
                reference = "" if best is None else f" (champion simple {best['model']} : {best['mae']:.2f})"
                rounds = info["rounds"].get(horizon) or info["rounds"].get(str(horizon)) or {}
                lines.append(f"  - h={horizon} : MAE {check['mae']:.2f}{reference}, couverture brute "
                             f"{check['raw_coverage']:.1%}, marge de calibration {check['margin']:+.2f} ; itérations "
                             + ", ".join(f"q{float(q) * 100:.0f} {r}" for q, r in rounds.items()) + ".")
        if result.get("learners"):
            lines.append("")
        lines += [
                  "| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for s in result["scores"]:
            cov = "s.o." if s["coverage"] is None else f"{s['coverage']:.1%}"
            rel = "s.o." if s["relative_mae"] is None else f"{s['relative_mae']:.3f}"
            lines.append(f"| {s['model']} | {s['horizon']} | {s['n']} | {s['mae']:.2f} | {s['rmse']:.2f} | "
                         f"{s['bias']:+.2f} | {s['pinball']:.2f} | {cov} | {rel} |")
        lines.append("")
        if result.get("versus_champion"):
            lines += ["Challengers contre le champion simple de chaque horizon, choisi sur la validation :", "",
                      "| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |",
                      "| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |"]
            for v in result["versus_champion"]:
                ci = "non calculé" if v["mae_diff_ci"] is None else (
                    f"[{v['mae_diff_ci'][0]:+.2f} ; {v['mae_diff_ci'][1]:+.2f}]")
                ratio = "non calculé" if v["ratio"] is None else f"{v['ratio']:.3f}"
                lines.append(f"| {v['model']} | {v['horizon']} | {v['champion']} | {v['n']} | {v['model_mae']:.2f} | "
                             f"{v['champion_mae']:.2f} | {ratio} | {ci} |")
            lines.append("")
    return "\n".join(lines)


def parse_archive(text):
    fmt, sep, path = text.partition("=")
    if not sep or fmt not in FORMATS or not path:
        raise argparse.ArgumentTypeError("Format attendu : FORMAT=CHEMIN, FORMAT parmi " + ", ".join(sorted(FORMATS)))
    return fmt, Path(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--csv", type=Path)
    source.add_argument("--archives", nargs="+", type=parse_archive, metavar="FORMAT=CHEMIN")
    source.add_argument("--synthetic", action="store_true")
    parser.add_argument("--format", choices=sorted(FORMATS), default="github")
    parser.add_argument("--metric", choices=sorted(FORMATS["github"]["metrics"]), default="patients_waiting")
    parser.add_argument("--horizons", default="1,3,6")
    parser.add_argument("--context", type=int, default=168, choices=(24, 72, 168))
    parser.add_argument("--models", default="",
                        help="Challengers, par exemple chronos2,timesfm25 (neuronaux) ou lightgbm (classique)")
    parser.add_argument("--complete-windows", action="store_true",
                        help="Tester seulement les origines dont la fenêtre de contexte est complète")
    parser.add_argument("--checkpoints", type=Path, default=Path("data/models"))
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--allow-real-data", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    horizons = tuple(int(h) for h in args.horizons.split(","))
    keys = [key for key in args.models.split(",") if key]
    known = set(LEARNERS) | set(json.loads(Path(__file__).parents[1].joinpath("deep", "checkpoints.json")
                                           .read_text(encoding="utf-8")))
    if unknown := sorted(set(keys) - known):
        parser.error("Modèle inconnu : " + ", ".join(unknown) + ". Choix : " + ", ".join(sorted(known)))
    neural = [key for key in keys if key not in LEARNERS]
    learners = load_learners([key for key in keys if key in LEARNERS])
    if (args.csv or args.archives) and not args.allow_real_data:
        parser.error("Le calcul sur archive réelle exige --allow-real-data (décision documentée).")
    merge = None
    if args.synthetic:
        series, excluded, label, availability = synthetic_series(), 0, "série synthétique", "synthetic"
    else:
        sources = args.archives or [(args.format, args.csv)]
        series, excluded, merge = load_archives(sources, args.metric, SITES, ZoneInfo("America/Toronto"))
        label = " + ".join(f"{path.name} ({fmt})" for fmt, path in sources)
        availability = "reconstructed"
        if len(sources) == 1:
            merge = None
    challengers, resources = load_challengers(neural, args.checkpoints, args.device) if neural else ({}, None)
    report = {"label": label, "availability": availability, "generated_at": datetime.now(UTC).isoformat(),
              "excluded_ambiguous_local_hours": excluded, "horizons": horizons, "context_hours": args.context,
              "merge": merge, "complete_windows": args.complete_windows,
              "results": [evaluate(s, horizons, args.context, challengers, learners, args.complete_windows)
                          for s in series.values()]}
    if learners:
        from importlib.metadata import version

        from ml.classical.boosting import PARAMS

        report["learners"] = {key: {"package": f"lightgbm {version('lightgbm')}", "params": PARAMS}
                              for key in learners}
    if resources:
        for key, batch in challengers.items():
            resources[key].update(windows=batch.windows, seconds=round(batch.seconds, 2),
                                  ms_per_window=1000 * batch.seconds / batch.windows if batch.windows else 0.0,
                                  peak_extra_mb=round(batch.peak_extra_mb, 1))
        try:
            import psutil

            resources["environment"]["process_peak_ram_mb"] = round(psutil.Process().memory_info().peak_wset / 2**20)
        except (ImportError, AttributeError):
            resources["environment"]["process_peak_ram_mb"] = None
        report["challengers"] = resources
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "backtest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "backtest.md").write_text(markdown(report), encoding="utf-8")
    print(json.dumps({"out": str(args.out), "series": len(report["results"]), "availability": availability}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
