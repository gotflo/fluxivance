"""Bilan des prévisions scellées à 30, 60 ou 90 jours (F19), selon la règle fixée d'avance par l'ADR 0011.

  python -m ml.evaluation.prospective --days 30 --copy data/local/copies_vm/20270120T0317Z --out reports/prospectif/30_jours

La copie rapportée par scripts.cloud.fetch_backup est restaurée dans une base jetable. Sans --copy, le registre est lu
par la connexion PG* de l'environnement, en lecture seule. Le bilan ne change ni le registre ni les modèles affichés.
"""
import argparse
import json
import math
import re
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import median

import psycopg
from psycopg.rows import dict_row

from ml.evaluation.backtest import block_bootstrap_ci
from ml.evaluation.scores import summarize
from packages.features.hospital import as_utc, digest

SOURCE = "patient_quebec"
GRACE = timedelta(hours=24)
DAYS = (30, 60, 90)
# Verrouillé avant le premier bilan : toute modification se date et se justifie (ADR 0011).
RULE = {"draws": 2000, "block": 24, "level": 0.9, "min_pairs": 240, "min_match_rate": 0.95,
        "coverage": [0.70, 0.90], "goal": {"metric": "patients_waiting", "horizon": 3, "gain": 0.10}}
SHORT = "effectif insuffisant"
METRICS = {"patients_waiting": "attente", "patients_present": "présents", "occupancy_pct": "occupation"}


def read(db, start, end, as_of):
    """Émissions de la période et leur dernière évaluation connue à la date du bilan."""
    return db.execute("""
        SELECT f.site_id,f.metric,f.horizon_h,f.model_version,f.origin_at,f.target_at,f.lead_min,f.point,f.q10,f.q90,
               f.status,f.abstention_reason,f.sha256,m.family,coalesce(m.configuration->>'role','')='shadow' AS shadow,
               e.status AS state,e.actual,e.sha256 AS evaluation_sha256
        FROM forecast f JOIN model_registry m ON m.version=f.model_version
        LEFT JOIN LATERAL (SELECT status,actual,sha256 FROM evaluation WHERE forecast_id=f.id AND matched_at<=%s
                           ORDER BY revision DESC LIMIT 1) e ON true
        WHERE f.source_id=%s AND f.generated_at>=%s AND f.generated_at<%s AND f.generated_at<=%s
        ORDER BY f.origin_at,f.id""", (as_of, SOURCE, start, end, as_of)).fetchall()


def pairs(own, other):
    """Erreurs absolues des deux modèles sur leurs échéances communes, dans l'ordre du temps."""
    theirs = {row["origin_at"]: row for row in other if row["state"] == "verified"}
    return [(abs(row["point"] - row["actual"]), abs(theirs[row["origin_at"]]["point"] - row["actual"]))
            for row in own if row["state"] == "verified" and row["origin_at"] in theirs]


def versus(name, couples, rule=RULE):
    own, other = (math.fsum(c[i] for c in couples) / len(couples) for i in (0, 1))
    interval = None
    if len(couples) >= rule["min_pairs"]:
        interval = block_bootstrap_ci([a - b for a, b in couples], block=rule["block"], draws=rule["draws"],
                                      level=rule["level"])
    return {"model": name, "n": len(couples), "mae": own, "reference_mae": other,
            "gain": 1 - own / other if other else None, "difference_ci": interval, "verdict": verdict(interval)}


def verdict(interval):
    if interval is None:
        return SHORT
    return "mieux" if interval[1] < 0 else "moins bien" if interval[0] > 0 else "égal"


def judge(candidate, references, rule=RULE):
    """Compare un modèle en ombre au modèle simple qui lui résiste le mieux, puis vérifie les trois conditions."""
    found = [versus(name, couples, rule) for name, rows in sorted(references.items())
             if (couples := pairs(candidate["rows"], rows))]
    if not found:
        return None
    # Un modèle simple qui n'a presque jamais répondu ne sert pas d'adversaire.
    solid = [f for f in found if f["n"] >= rule["min_pairs"]] or found
    best = min(solid, key=lambda f: (-math.inf if f["gain"] is None else f["gain"], f["model"]))
    summary, (low, high) = candidate["summary"], rule["coverage"]
    conditions = {"mieux": best["verdict"] == "mieux", "effectif": best["n"] >= rule["min_pairs"],
                  "couverture": summary["interval_coverage"] is not None
                  and low <= summary["interval_coverage"] <= high}
    return {**best, "conditions": conditions, "proven": all(conditions.values()), "against_all": found}


def review(rows, *, start, days, as_of, rule=RULE):
    end = start + timedelta(days=days)
    groups = defaultdict(list)
    for row in rows:
        groups[row["site_id"], row["metric"], row["horizon_h"],
               row["family"] if row["shadow"] else row["model_version"]].append(row)
    last = max(row["horizon_h"] for row in rows)
    models, blocks = [], defaultdict(dict)
    for (site, metric, horizon, name), group in sorted(groups.items()):
        due = [row for row in group if row["target_at"] <= as_of]
        summary = summarize([(r["status"], r["state"], r["point"], r["actual"], r["q10"], r["q90"]) for r in due])
        entry = {"site": site, "metric": metric, "horizon": horizon, "model": name, "shadow": group[0]["shadow"],
                 "issued": len(group), "not_due": len(group) - len(due), **summary,
                 "abstentions": dict(sorted(Counter(r["abstention_reason"] for r in due
                                                    if r["status"] == "abstained").items())),
                 "versions": len({r["model_version"] for r in group}),
                 "median_lead_min": median(r["lead_min"] for r in group)}
        models.append(entry)
        blocks[site, metric, horizon][name] = {"summary": summary, "shadow": group[0]["shadow"], "rows": due}
    comparisons = []
    for (site, metric, horizon), named in blocks.items():
        simple = {name: found["rows"] for name, found in named.items() if not found["shadow"]}
        for name, found in named.items():
            if found["shadow"] and (result := judge(found, simple, rule)):
                comparisons.append({"site": site, "metric": metric, "horizon": horizon, "candidate": name, **result})
    goal = rule["goal"]
    waiting = [{"site": c["site"], "candidate": c["candidate"], "reference": c["model"], "n": c["n"], "gain": c["gain"],
                "verdict": c["verdict"],
                "reached": c["verdict"] == "mieux" and c["gain"] is not None and c["gain"] >= goal["gain"]}
               for c in comparisons if (c["metric"], c["horizon"]) == (goal["metric"], goal["horizon"])]
    eligible = sum(m["eligible"] for m in models)
    origins = {site: len({r["origin_at"] for r in rows if r["site_id"] == site})
               for site in sorted({r["site_id"] for r in rows})}
    first = min(r["origin_at"] for r in rows)
    matched = {metric: sum(m["verified"] for m in models if m["metric"] == metric) / asked for metric in METRICS
               if (asked := sum(m["eligible"] for m in models if m["metric"] == metric))}
    return {"days": days, "start": start.isoformat(), "end": end.isoformat(), "as_of": as_of.isoformat(),
            "final": as_of >= end + timedelta(hours=last) + GRACE, "rule": rule,
            "ledger": {"forecasts": len(rows), "forecasts_sha256": digest([r["sha256"] for r in rows]),
                       "evaluations_sha256": digest([r["evaluation_sha256"] for r in rows])},
            "coverage": {"hours": (min(as_of, end) - first) // timedelta(hours=1) + 1, "origins": origins},
            "match_rate": sum(m["verified"] for m in models) / eligible if eligible else None,
            "match_rate_by_metric": matched,
            "goal": waiting, "comparisons": comparisons, "models": models}


def short(name):
    """« HÔPITAL DE LA BAIE » devient « La Baie », comme sur le site."""
    place = re.sub(r"^(H[ÔO]PITAL|CENTRE|ET|DE|D'|R[ÉE]ADAPTATION|\s)+(?=\S)", "", name, flags=re.IGNORECASE)
    return place.title()


def number(value, digits=2):
    return "non calculé" if value is None else f"{value:.{digits}f}".replace(".", ",")


def count(value):
    return f"{value:,}".replace(",", " ")


def percent(value, signed=False):
    if value is None:
        return "non calculé"
    return f"{100 * value:{'+' if signed else ''}.1f} %".replace(".", ",")


def markdown(report, names):
    final, rule = report["final"], report["rule"]
    verdicts = Counter(c["verdict"] for c in report["comparisons"])
    total = Counter()
    for m in report["models"]:
        total.update({k: m[k] for k in ("issued", "not_due", "eligible", "verified", "pending", "missing", "invalid",
                                        "conflict", "abstained")})
    lines = [f"# Bilan à {report['days']} jours" + ("" if final else " (provisoire)"), "",
             f"Prévisions émises du {report['start'][:16]} au {report['end'][:16]} UTC, état du registre au "
             f"{report['as_of'][:16]} UTC. Règle fixée d'avance par l'"
             "[ADR 0011](../../../docs/decisions/0011-regle-des-bilans.md).", ""]
    if not final:
        lines += ["**Provisoire : la période n'est pas terminée. Ces chiffres ne servent à aucune décision.**", ""]
    lines += ["## En bref", "",
              f"- Prévisions scellées : {count(total['issued'])}, dont {count(total['verified'])} vérifiées par un "
              "relevé reçu après leur émission.",
              f"- Prévisions rapprochées : {percent(report['match_rate'])} des échéances éligibles, pour un objectif de "
              f"{percent(rule['min_match_rate'])}. Par mesure : " + ", ".join(
                  f"{METRICS[metric]} {percent(value)}" for metric, value in report["match_rate_by_metric"].items()) + ".",
              "- Modèle en ombre contre le meilleur modèle simple : " + ", ".join(
                  f"{verdicts[name]} {name}" for name in ("mieux", "égal", "moins bien", SHORT)) + ".",
              f"- Gain démontré, les trois conditions réunies : {sum(c['proven'] for c in report['comparisons'])} "
              f"combinaisons sur {len(report['comparisons'])}.", "",
              "## Objectif : attente à 3 heures", "",
              "| Hôpital | Adversaire | Échéances | Gain | Verdict | Objectif de "
              f"{percent(rule['goal']['gain'])} |", "| --- | --- | ---: | ---: | --- | --- |"]
    for g in report["goal"]:
        reached = "à venir" if g["verdict"] == SHORT else "atteint" if g["reached"] else "non atteint"
        lines.append(f"| {names.get(g['site'], g['site'])} | {g['reference']} | {g['n']} | "
                     f"{percent(g['gain'], signed=True)} | {g['verdict']} | {reached} |")
    lines += ["", "## Modèle en ombre contre le meilleur modèle simple", "",
              "Erreurs absolues moyennes sur les mêmes échéances. Écart négatif : le modèle en ombre se trompe moins.", "",
              "| Hôpital | Mesure | Horizon | Adversaire | Échéances | Ombre | Simple | Écart, intervalle à 90 % | "
              "Verdict | Gain démontré |", "| --- | --- | ---: | --- | ---: | ---: | ---: | --- | --- | --- |"]
    for c in report["comparisons"]:
        interval = c["difference_ci"]
        spread = "non calculé" if interval is None else f"de {number(interval[0])} à {number(interval[1])}"
        lines.append(f"| {names.get(c['site'], c['site'])} | {METRICS[c['metric']]} | {c['horizon']} h | {c['model']} | "
                     f"{c['n']} | {number(c['mae'])} | {number(c['reference_mae'])} | {spread} | {c['verdict']} | "
                     f"{'oui' if c['proven'] else 'non'} |")
    lines += ["", f"Avec {len(report['comparisons'])} comparaisons et des intervalles à 90 %, une ou deux peuvent "
              "paraître favorables par hasard.", "", "## Tous les modèles", "",
              "| Hôpital | Mesure | Horizon | Modèle | Vérifiées | Rapprochées | Erreur moyenne | RMSE | Biais | "
              "Couverture | Largeur |", "| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for m in report["models"]:
        bounds = (("sans intervalle", "sans intervalle") if not m["interval_n"]
                  else (percent(m["interval_coverage"]), number(m["interval_mean_width"], 1)))
        lines.append(f"| {names.get(m['site'], m['site'])} | {METRICS[m['metric']]} | {m['horizon']} h | {m['model']} | "
                     f"{m['n']} | {percent(m['match_rate'])} | {number(m['mae'])} | {number(m['rmse'])} | "
                     f"{number(m['bias'])} | {bounds[0]} | {bounds[1]} |")
    lines += ["", "## Ce qui manque", "", "| Cas | Nombre |", "| --- | ---: |"]
    lines += [f"| {label} | {count(total[key])} |" for key, label in (
        ("not_due", "Échéance pas encore arrivée"), ("abstained", "Abstentions, échéance passée"),
        ("pending", "En attente d'un relevé"), ("missing", "Aucun relevé reçu"),
        ("invalid", "Relevé sans valeur utilisable"), ("conflict", "Relevé ambigu"))]
    reasons = Counter()
    for m in report["models"]:
        for reason, found in m["abstentions"].items():
            reasons[m["model"], reason] += found
    lines += ["", "| Modèle | Motif d'abstention | Nombre |", "| --- | --- | ---: |"]
    lines += [f"| {model} | `{reason}` | {count(found)} |" for (model, reason), found in sorted(reasons.items())]
    lines += ["", f"Lots horaires qui ont donné des prévisions, sur {count(report['coverage']['hours'])} heures : "
              + ", ".join(f"{names.get(site, site)} {count(found)}"
                          for site, found in report["coverage"]["origins"].items()) + ".", "",
        "## Délai réel", "",
        "L'horizon se compte depuis le relevé, qui arrive déjà vieux de quelques dizaines de minutes. Le délai réel va "
        "de l'émission à l'échéance.", "", "| Horizon | Délai réel médian |", "| ---: | ---: |"]
    for horizon in sorted({m["horizon"] for m in report["models"]}):
        lead = median(m["median_lead_min"] for m in report["models"] if m["horizon"] == horizon)
        lines.append(f"| {horizon} h | {number(lead, 0)} min |")
    ledger = report["ledger"]
    lines += ["", "## Preuve", "",
              f"Empreinte des {count(ledger['forecasts'])} prévisions : `{ledger['forecasts_sha256']}`. Empreinte de leurs "
              f"évaluations : `{ledger['evaluations_sha256']}`. La vérité de référence est le relevé public du "
              "ministère, pas une mesure indépendante."]
    return "\n".join(lines) + "\n"


@contextmanager
def opened(copy):
    if copy is None:
        with psycopg.connect(options="-c default_transaction_read_only=on -c timezone=UTC") as db:
            yield db
        return
    from scripts.check_archive_restore import restored

    with restored(copy / "bundle" / "fluxivance.dump") as db:
        yield db


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, choices=DAYS, required=True)
    parser.add_argument("--copy", type=Path, help="Copie de la VM à restaurer. Par défaut : connexion PG*.")
    parser.add_argument("--as-of", type=datetime.fromisoformat, help="Date du bilan. Par défaut : dernière évaluation.")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    with opened(args.copy) as db, db.cursor(row_factory=dict_row) as cursor:
        bounds = cursor.execute("""SELECT min(f.generated_at) AS start,
            greatest(max(f.generated_at),(SELECT max(matched_at) FROM evaluation)) AS last
            FROM forecast f WHERE f.source_id=%s""", (SOURCE,)).fetchone()
        if bounds["start"] is None:
            parser.error("Aucune prévision au registre.")
        start = as_utc(bounds["start"])
        as_of = as_utc(args.as_of or bounds["last"])
        if as_of > as_utc(bounds["last"]):
            parser.error("Le registre fourni s'arrête avant la date demandée.")
        rows = read(cursor, start, start + timedelta(days=args.days), as_of)
        names = {r["id"]: short(r["name"]) for r in
                 cursor.execute("SELECT id,name FROM site WHERE source_id=%s", (SOURCE,))}
    report = review(rows, start=start, days=args.days, as_of=as_of)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "bilan.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                         newline="\n")
    (args.out / "README.md").write_text(markdown(report, names), encoding="utf-8", newline="\n")
    print(json.dumps({"définitif": report["final"], "prévisions": len(rows), "du": report["start"],
                      "au": report["as_of"], "verdicts": Counter(c["verdict"] for c in report["comparisons"])},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
