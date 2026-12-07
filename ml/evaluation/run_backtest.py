"""Backtest rolling-origin des baselines sur une archive horaire qualifiée (CSV), ou sur une série synthétique.

Exemples :
  python -m ml.evaluation.run_backtest --synthetic --out reports/backtest/synthetique
  python -m ml.evaluation.run_backtest --csv ARCHIVE.csv --format github --allow-real-data --out reports/backtest/...

Les archives historiques n'ont pas d'heure de première disponibilité vérifiable : leurs résultats sont
étiquetés `availability=reconstructed` et restent séparés de la validation prospective. L'option
`--allow-real-data` matérialise la décision humaine requise avant tout calcul sur données réelles.
"""
import argparse
import csv
import json
import math
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from ml.evaluation.backtest import (BASELINES, conformal_intervals, hourly_grid, paired, rolling_origin, score,
                                    seasonal_scale, temporal_split)

FORMATS = {
    "github": {"time": "ts_local", "site": "facility_id",
               "metrics": {"patients_waiting": "waiting", "patients_present": "present",
                           "occupancy_pct": "stretcher_occupancy_pct"}},
    "boussole": {"time": "ts", "site": "facility_id",
                 "metrics": {"patients_waiting": "waiting", "patients_present": "present",
                             "occupancy_pct": "occ_pct"}},
}
SITES = ("51218394", "51224541", "51221364")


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


def load_csv(path, fmt, metric, sites, zone):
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
    return {site: hourly_grid(values.items(), site=site, metric=metric)
            for site, values in points.items() if values}, excluded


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


def evaluate(series, horizons, context):
    splits = temporal_split(len(series.values), purge=max(horizons))
    validation, _ = rolling_origin(series, BASELINES, horizons, splits["validation"], context=context)
    models = dict(BASELINES)
    for name in list(BASELINES):
        models[name + "+conformal80"] = conformal_intervals(
            BASELINES[name], [r for r in validation if r.model == name], coverage=0.8)
    rows, abstentions = rolling_origin(series, models, horizons, splits["test"], context=context)
    common = paired(rows, list(models))
    train_values = series.values[:splits["train"].stop]
    scores = score(common, scale=seasonal_scale(train_values))
    return {
        "site": series.site, "metric": series.metric,
        "start_utc": series.start.isoformat(), "hours": len(series.values), "coverage": series.coverage,
        "splits": {k: [v.start, v.stop] for k, v in splits.items()},
        "test_origins_paired": len({(r.origin, r.horizon) for r in common}),
        "abstentions": abstentions,
        "scores": [asdict(s) for s in scores],
    }


def markdown(report):
    lines = [f"# Backtest rolling-origin : {report['label']}", "",
             f"Disponibilité : **{report['availability']}**. Généré le {report['generated_at']}. "
             "Résultats rétrospectifs : ils ne valident aucune prévision prospective.", ""]
    for result in report["results"]:
        lines += [f"## {result['site']} · {result['metric']}", "",
                  f"{result['hours']} heures, couverture {result['coverage']:.1%}, "
                  f"{result['test_origins_paired']} couples origine×horizon appariés en test.", "",
                  "| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for s in result["scores"]:
            cov = "—" if s["coverage"] is None else f"{s['coverage']:.1%}"
            rel = "—" if s["relative_mae"] is None else f"{s['relative_mae']:.3f}"
            lines.append(f"| {s['model']} | {s['horizon']} | {s['n']} | {s['mae']:.2f} | {s['rmse']:.2f} | "
                         f"{s['bias']:+.2f} | {s['pinball']:.2f} | {cov} | {rel} |")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--csv", type=Path)
    source.add_argument("--synthetic", action="store_true")
    parser.add_argument("--format", choices=sorted(FORMATS), default="github")
    parser.add_argument("--metric", choices=sorted(FORMATS["github"]["metrics"]), default="patients_waiting")
    parser.add_argument("--horizons", default="1,3,6")
    parser.add_argument("--context", type=int, default=168, choices=(24, 72, 168))
    parser.add_argument("--allow-real-data", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    horizons = tuple(int(h) for h in args.horizons.split(","))
    if args.csv and not args.allow_real_data:
        parser.error("Le calcul sur archive réelle exige --allow-real-data (décision documentée).")
    if args.synthetic:
        series, excluded, label, availability = synthetic_series(), 0, "série synthétique", "synthetic"
    else:
        series, excluded = load_csv(args.csv, args.format, args.metric, SITES, ZoneInfo("America/Toronto"))
        label, availability = f"{args.csv.name} ({args.format})", "reconstructed"
    report = {"label": label, "availability": availability, "generated_at": datetime.now(UTC).isoformat(),
              "excluded_ambiguous_local_hours": excluded, "horizons": horizons, "context_hours": args.context,
              "results": [evaluate(s, horizons, args.context) for s in series.values()]}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "backtest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "backtest.md").write_text(markdown(report), encoding="utf-8")
    print(json.dumps({"out": str(args.out), "series": len(report["results"]), "availability": availability}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
