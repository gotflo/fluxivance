"""Rejeu d'un paquet LightGBM sur les relevés réellement reçus, avec leurs heures de réception.

  python -m ml.evaluation.replay --bundle data/models/lightgbm/VERSION --start 2026-12-13T08:00:00+00:00 \
      --end 2026-12-20T08:00:00+00:00 --allow-real-data --out reports/backtest/...

Pour chaque lot, le contexte est construit comme le fait le service de prévision, une minute après sa première
réception : seules les révisions connues à cet instant y entrent. Le paquet doit avoir été appris sur des données
antérieures à `--start` ; sinon le rejeu s'arrête. La base est lue en lecture seule et rien n'est inscrit au registre :
un rejeu reste un résultat rétrospectif, il ne vaut pas une prévision scellée avant son échéance.
"""
import argparse
import json
import math
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
from psycopg import sql

from ml.baselines.hospital import CURRENT, MODELS, predict
from ml.classical import bundle
from ml.evaluation.backtest import block_bootstrap_ci
from packages.features.hospital import METRICS, as_utc, build, valid_value

SOURCE = "patient_quebec"
REFERENCE = "persistence-v1"
DELAY = timedelta(minutes=1)
DRAWS = 2000


def truths(db, site, metric):
    """Dernière révision de chaque lot, avec les mêmes refus que le registre pour une valeur incohérente."""
    rows = db.execute(sql.SQL("""SELECT DISTINCT ON (observed_at) observed_at,{metric},quality_flags
                                 FROM ed_observation WHERE source_id=%s AND site_id=%s
                                 ORDER BY observed_at,revision DESC""").format(
        metric=sql.Identifier(metric)), (SOURCE, site))
    return {as_utc(at): float(value) for at, value, flags in rows if valid_value(value, flags, metric)}


def replay(db, model, sites, horizons, start, end, others=None):
    """Prévisions de chaque modèle par (site, mesure, horizon), et décompte des abstentions.

    `others` : autres modèles appris, par nom, qui prévoient sur les mêmes contextes.
    """
    learned = {"lightgbm": model, **(others or {})}
    if any(m.data_until > start for m in learned.values()):
        raise ValueError("Le paquet a été appris sur une partie de la période à rejouer.")
    cases, abstentions = defaultdict(list), Counter()
    for site in sites:
        lots = db.execute("""SELECT observed_at,min(known_at) FROM ed_observation WHERE source_id=%s AND site_id=%s
                             AND observed_at>=%s AND observed_at<%s GROUP BY 1 ORDER BY 1""",
                          (SOURCE, site, start, end)).fetchall()
        for metric in sorted(METRICS):
            actuals = truths(db, site, metric)
            for observed, known in lots:
                origin, now = as_utc(observed), as_utc(known) + DELAY
                snapshot = build(db, SOURCE, site, metric, now)
                if datetime.fromisoformat(snapshot["origin_at"]) != origin:
                    continue
                for horizon in horizons:
                    target = origin + timedelta(hours=horizon)
                    if target <= now:
                        continue
                    answers = {}
                    for name in MODELS:
                        point, reason = predict(snapshot, now, horizon, name)
                        answers[name] = None if reason else (point, None, None)
                        abstentions[metric, name, reason or "prévision"] += 1
                    for name, one in learned.items():
                        quantiles, reason = one.predict(snapshot, now, horizon)
                        answers[name] = None if reason else (quantiles.q50, quantiles.q10, quantiles.q90)
                        abstentions[metric, name, reason or "prévision"] += 1
                    if actuals.get(target) is not None:
                        cases[site, metric, horizon].append((actuals[target], answers))
    return cases, abstentions


def mean(values):
    return math.fsum(values) / len(values)


def versus(rows, name):
    """LightGBM contre un modèle simple, sur les couples où les deux ont répondu."""
    pairs = [(abs(a["lightgbm"][0] - actual), abs(a[name][0] - actual)) for actual, a in rows
             if a["lightgbm"] and a[name]]
    if not pairs:
        return None
    own, other = mean([p[0] for p in pairs]), mean([p[1] for p in pairs])
    return {"model": name, "n": len(pairs), "lightgbm_mae": own, "mae": other, "ratio": own / other if other else None,
            "mae_diff_ci": block_bootstrap_ci([a - b for a, b in pairs], draws=DRAWS)}


def compare(cases):
    """LightGBM contre la persistance, puis contre le modèle simple qui lui résiste le mieux.

    Ce dernier est choisi après coup sur la période rejouée : la comparaison est donc sévère pour LightGBM.
    """
    results = []
    for (site, metric, horizon), rows in sorted(cases.items()):
        pairs = [(actual, a["lightgbm"], a[REFERENCE][0]) for actual, a in rows if a["lightgbm"] and a[REFERENCE]]
        if not pairs:
            continue
        errors = [abs(p[0] - actual) for actual, p, _ in pairs]
        reference = [abs(point - actual) for actual, _, point in pairs]
        interval = block_bootstrap_ci([e - r for e, r in zip(errors, reference)], draws=DRAWS)
        simples = [found for found in (versus(rows, name) for name in CURRENT) if found]
        best = max(simples, key=lambda found: found["ratio"] or 0)
        results.append({
            "site": site, "metric": metric, "horizon": horizon, "n": len(pairs), "mae": mean(errors),
            "persistence_mae": mean(reference), "ratio": mean(errors) / mean(reference) if any(reference) else None,
            "bias": mean([p[0] - actual for actual, p, _ in pairs]), "mae_diff_ci": interval,
            "coverage": mean([p[1] <= actual <= p[2] for actual, p, _ in pairs]), "simples": simples, "best_simple": best,
        })
    return results


def verdict(result):
    low, high = result["mae_diff_ci"] or (0, 0)
    return "mieux" if high < 0 else "moins bien" if low > 0 else "égal"


def by_horizon(results):
    rows = []
    for horizon in sorted({r["horizon"] for r in results}):
        group = [r for r in results if r["horizon"] == horizon]
        counts = Counter(verdict(r) for r in group)
        rows.append({"horizon": horizon, "ratio": math.exp(mean([math.log(r["ratio"]) for r in group if r["ratio"]])),
                     "coverage": mean([r["coverage"] for r in group]),
                     "best_simple": {
                         "ratio": math.exp(mean([math.log(r["best_simple"]["ratio"]) for r in group
                                                 if r["best_simple"]["ratio"]])),
                         **Counter(verdict(r["best_simple"]) for r in group)},
                     **{name: counts[name] for name in ("mieux", "égal", "moins bien")}})
    return rows


def markdown(report):
    lines = ["# Rejeu sur les relevés reçus", "",
             f"Paquet `{report['bundle']}`, lots du {report['start']} au {report['end']}. Résultat rétrospectif : aucune "
             "prévision n'a été scellée avant son échéance.", "",
             "| Horizon | MAE LightGBM / persistance | Mieux | Égal | Moins bien | Couverture à 80 % |",
             "| ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in report["horizons"]:
        lines.append(f"| {r['horizon']} h | {r['ratio']:.3f} | {r['mieux']} | {r['égal']} | {r['moins bien']} | "
                     f"{r['coverage']:.1%} |")
    lines += ["", "Contre le modèle simple qui résiste le mieux, choisi après coup pour chaque combinaison :", "",
              "| Horizon | MAE LightGBM / meilleur simple | Mieux | Égal | Moins bien |",
              "| ---: | ---: | ---: | ---: | ---: |"]
    for r in report["horizons"]:
        best = r["best_simple"]
        lines.append(f"| {r['horizon']} h | {best['ratio']:.3f} | " + " | ".join(
            str(best.get(name, 0)) for name in ("mieux", "égal", "moins bien")) + " |")
    lines += ["", "| Site | Mesure | Horizon | Meilleur simple | n | MAE LightGBM | MAE simple | Verdict |",
              "| --- | --- | ---: | --- | ---: | ---: | ---: | --- |"]
    for r in report["results"]:
        best = r["best_simple"]
        lines.append(f"| {r['site']} | {r['metric']} | {r['horizon']} h | {best['model']} | {best['n']} | "
                     f"{best['lightgbm_mae']:.2f} | {best['mae']:.2f} | {verdict(best)} |")
    lines += ["", "Contre le dernier relevé connu (persistance) :", "",
              "| Site | Mesure | Horizon | n | MAE LightGBM | MAE persistance | Écart IC 90 % | Biais | "
              "Couverture | Verdict |", "| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- |"]
    for r in report["results"]:
        ci = "non calculé" if r["mae_diff_ci"] is None else f"[{r['mae_diff_ci'][0]:+.2f} ; {r['mae_diff_ci'][1]:+.2f}]"
        lines.append(f"| {r['site']} | {r['metric']} | {r['horizon']} h | {r['n']} | {r['mae']:.2f} | "
                     f"{r['persistence_mae']:.2f} | {ci} | {r['bias']:+.2f} | {r['coverage']:.1%} | {verdict(r)} |")
    lines += ["", "| Mesure | Modèle | Résultat | Nombre |", "| --- | --- | --- | ---: |"]
    lines += [f"| {a['metric']} | {a['model']} | {a['outcome']} | {a['n']} |" for a in report["outcomes"]]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--start", type=datetime.fromisoformat, required=True)
    parser.add_argument("--end", type=datetime.fromisoformat, required=True)
    parser.add_argument("--allow-real-data", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if not args.allow_real_data:
        parser.error("Données réelles : ajouter --allow-real-data après décision explicite.")
    start, end = as_utc(args.start), as_utc(args.end)
    model = bundle.load(args.bundle)
    sites = sorted({entry["site"] for entry in model.manifest["models"]})
    horizons = sorted({entry["horizon"] for entry in model.manifest["models"]})
    with psycopg.connect(options="-c default_transaction_read_only=on -c timezone=UTC") as db:
        cases, outcomes = replay(db, model, sites, horizons, start, end)
    results = compare(cases)
    report = {"bundle": model.version, "generated_at": datetime.now(UTC).isoformat(), "start": start.isoformat(),
              "end": end.isoformat(), "horizons": by_horizon(results), "results": results,
              "outcomes": [{"metric": m, "model": n, "outcome": o, "n": c} for (m, n, o), c in sorted(outcomes.items())]}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "rejeu.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    (args.out / "rejeu.md").write_text(markdown(report), encoding="utf-8")
    print(json.dumps(report["horizons"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
