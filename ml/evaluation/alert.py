"""Alerte expérimentale de dépassement (F21) : probabilité que l'occupation des civières dépasse 100 %.

  python -m ml.evaluation.alert choose --archives boussole=A.csv github=B.csv --allow-real-data --out DOSSIER
  python -m ml.evaluation.alert judge --archives boussole=A.csv github=B.csv --allow-real-data --out DOSSIER
  python -m ml.evaluation.alert noise

`choose` ne reçoit que les heures antérieures au test. Il écrit `choix.json` : la règle de décision, la méthode simple
de référence, l'approche LightGBM et le seuil de chaque combinaison. `judge` relit ces choix, refuse de continuer si la
règle ou les archives ont changé, puis lit le test et écrit `resultats.json`. `noise` mesure sur des séries simulées
ce que la règle de fiabilité laisse passer quand la probabilité est parfaitement calibrée.

Quatre méthodes, sur les mêmes couples (origine, horizon), apprises sur les mêmes heures :
- `frequency` : fréquence historique des dépassements, par heure de Toronto de la cible ;
- `persistence` : 1 si le dépassement est en cours à l'origine, 0 sinon ;
- `persistence-calibrated` : fréquence historique des dépassements selon qu'il y en a un ou non à l'origine ;
- LightGBM, sous l'une de deux formes départagées sur la validation : un classifieur binaire (`classifier`) ou la
  probabilité tirée des quantiles q10, q50 et q90 du modèle en ombre (`quantiles`).

L'évaluation porte sur des archives : elle ne peut qu'écarter l'alerte ou la rendre candidate. Elle n'active rien. Une
candidate devrait encore faire ses preuves sur des prévisions scellées avant leur échéance.
"""
import argparse
import hashlib
import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from ml.classical.boosting import (FEATURES, MAX_ROUNDS, PARAMS, PATIENCE, QuantileBoosting, assemble,
                                   conformal_margin, design, widen)
from ml.evaluation.backtest import QUANTILES, Series, block_bootstrap_ci, temporal_split

ZONE = ZoneInfo("America/Toronto")
METRIC = "occupancy_pct"
LIMIT = 100.0
HORIZONS = (1, 3, 6)
CONTEXT = 168
# Même purge que le comparatif de référence : les origines de test sont donc les mêmes.
PURGE = 24
# Effectif minimal pour estimer une fréquence par groupe, et nombre minimal de cas par classe pour apprendre.
MIN_GROUP = 30
MIN_CLASS = 20
SIMPLE = ("frequency", "persistence", "persistence-calibrated")
APPROACHES = ("classifier", "quantiles")
GRID = tuple(round(0.05 * i, 2) for i in range(1, 20))
BINS = 10
Z90 = 1.2815515655446004

# Règle de décision, fixée avant toute lecture du test. Les quatre conditions sont exigées ensemble.
# - Écart : intervalle bootstrap à 90 %, par blocs de 24 h, de la différence de Brier entièrement sous zéro.
# - Effectif : 100 heures de chaque classe, soit une erreur type d'au plus 5 points sur un rappel ou un taux de fausses
#   alertes si les heures étaient indépendantes. Elles ne le sont pas : il faut donc aussi 10 journées distinctes.
# - Fiabilité : écart moyen entre probabilité annoncée et fréquence observée, et total annoncé rapporté au total observé.
# - Seuil : il doit exister, donc la validation doit contenir des dépassements que le modèle a su signaler.
RULE = {"draws": 2000, "block_hours": 24, "level": 0.9, "min_hours_per_class": 100, "min_days_per_class": 10,
        "max_reliability_gap": 0.06, "announced_over_observed": [0.75, 1.33]}


def exceeds(value):
    """Dépassement strict : 100 % juste n'en est pas un. Une valeur absente reste inconnue, jamais « non »."""
    return None if value is None else value > LIMIT


@dataclass(frozen=True)
class Cases:
    """Couples dont l'origine et la cible sont toutes deux observées."""

    rows: np.ndarray
    origins: np.ndarray
    lasts: np.ndarray
    current: np.ndarray
    outcomes: np.ndarray
    hours: np.ndarray
    days: tuple

    def __len__(self):
        return len(self.origins)

    def where(self, mask):
        return Cases(self.rows[mask], self.origins[mask], self.lasts[mask], self.current[mask], self.outcomes[mask],
                     self.hours[mask], tuple(day for day, kept in zip(self.days, mask) if kept))


def cases(series, origins, horizon):
    rows, deltas, kept = design(series, origins, horizon, CONTEXT)
    known = ~np.isnan(deltas)
    kept = kept[known]
    targets = [series.at(int(o) + horizon).astimezone(ZONE) for o in kept]
    lasts = [series.values[o] for o in kept]
    return Cases(rows[known], kept, np.array(lasts, dtype=float), np.array([exceeds(v) for v in lasts], dtype=bool),
                 np.array([exceeds(series.values[o + horizon]) for o in kept], dtype=int),
                 np.array([t.hour for t in targets], dtype=int), tuple(t.date().isoformat() for t in targets))


def frequencies(groups, outcomes):
    """Fréquence de chaque groupe assez fourni ; les autres reçoivent la fréquence d'ensemble."""
    overall = float(np.mean(outcomes))
    table = {}
    for group in np.unique(groups):
        found = outcomes[groups == group]
        if len(found) >= MIN_GROUP:
            table[int(group)] = float(np.mean(found))
    return lambda asked: np.array([table.get(int(g), overall) for g in asked], dtype=float)


def simple_probabilities(learn, asked):
    """Probabilité de chaque méthode simple, apprise sur `learn` seulement."""
    return {"frequency": frequencies(learn.hours, learn.outcomes)(asked.hours),
            "persistence": asked.current.astype(float),
            "persistence-calibrated": frequencies(learn.current, learn.outcomes)(asked.current)}


def learnable(learn):
    events = int(learn.outcomes.sum())
    return min(events, len(learn) - events) >= MIN_CLASS


def train_classifier(learn, *, stop=None, rounds=MAX_ROUNDS):
    """Classifieur binaire aux mêmes variables et réglages que le modèle en ombre."""
    import lightgbm as lgb

    params = {**PARAMS, "objective": "binary"}
    train = lgb.Dataset(learn.rows, learn.outcomes, feature_name=list(FEATURES))
    if stop is None:
        return lgb.train(params, train, num_boost_round=rounds)
    check = lgb.Dataset(stop.rows, stop.outcomes, reference=train)
    return lgb.train(params, train, num_boost_round=rounds, valid_sets=[check],
                     callbacks=[lgb.early_stopping(PATIENCE, verbose=False)])


def probability_above(prediction, limit=LIMIT):
    """P(valeur > limite) d'après q10, q50 et q90 : une demi-loi normale de chaque côté de la médiane.

    La limite posée sur q10, q50 ou q90 donne exactement 0,9, 0,5 ou 0,1.
    """
    spread = prediction.q90 - prediction.q50 if limit >= prediction.q50 else prediction.q50 - prediction.q10
    if spread <= 0:
        return float(prediction.q50 > limit)
    return 0.5 * math.erfc((limit - prediction.q50) * Z90 / spread / math.sqrt(2))


def quantile_check(series, splits, horizon):
    """Probabilités tirées des quantiles sur la seconde moitié de la validation, et couples correspondants.

    La marge de calibration du service est apprise sur cette même moitié : c'est un léger avantage pour `quantiles`.
    """
    model = QuantileBoosting()
    middle = middle_of(splits["validation"])
    learn, stop, check = (design(series, part, horizon, CONTEXT) for part in (
        splits["train"], range(splits["validation"].start, middle), range(middle, splits["validation"].stop)))
    outputs = []
    for q in QUANTILES:
        booster = model._train(learn[0], learn[1], q, MAX_ROUNDS, valid=(stop[0], stop[1]))
        outputs.append(booster.predict(check[0], num_iteration=max(1, booster.best_iteration or MAX_ROUNDS)))
    known = [i for i, delta in enumerate(check[1]) if not math.isnan(delta)]
    raw = [(assemble(series.values[check[2][i]], [out[i] for out in outputs]),
            series.values[check[2][i]] + check[1][i]) for i in known]
    margin = conformal_margin([max(p.q10 - actual, actual - p.q90) for p, actual in raw])
    return np.array([probability_above(widen(p, margin)) for p, _ in raw])


def middle_of(validation):
    """Même frontière que `fit_horizon` : arrêt anticipé avant, choix après."""
    return validation.start + len(validation) // 2


def brier(probabilities, outcomes):
    return math.fsum((float(p) - int(y)) ** 2 for p, y in zip(probabilities, outcomes)) / len(outcomes)


def average_precision(probabilities, outcomes):
    """Aire sous la courbe précision-rappel, en escalier ; les probabilités égales forment un seul palier."""
    events = int(sum(outcomes))
    if not events:
        return None
    area, found, seen = 0.0, 0, 0
    for level in sorted(set(map(float, probabilities)), reverse=True):
        group = [int(y) for p, y in zip(probabilities, outcomes) if float(p) == level]
        found, seen = found + sum(group), seen + len(group)
        area += sum(group) / events * found / seen
    return area


def reliability(probabilities, outcomes):
    """Tranches de largeur 0,1 avec effectif, probabilité moyenne annoncée et fréquence observée."""
    places = [min(BINS - 1, int(float(p) * BINS + 1e-9)) for p in probabilities]
    table = []
    for place in range(BINS):
        inside = [i for i, found in enumerate(places) if found == place]
        if inside:
            table.append({"from": place / BINS, "to": (place + 1) / BINS, "n": len(inside),
                          "announced": math.fsum(float(probabilities[i]) for i in inside) / len(inside),
                          "observed": sum(int(outcomes[i]) for i in inside) / len(inside)})
    return table


def reliability_summary(probabilities, outcomes):
    table = reliability(probabilities, outcomes)
    events = int(sum(outcomes))
    return {"gap": math.fsum(b["n"] * abs(b["announced"] - b["observed"]) for b in table) / len(outcomes),
            "announced_over_observed": math.fsum(map(float, probabilities)) / events if events else None,
            "bins": table}


def alert_counts(alerts, outcomes, current):
    """Décompte d'une alerte. `onsets` : dépassements alors que l'occupation ne dépassait pas 100 % à l'origine."""
    pairs = [(bool(a), bool(y), bool(c)) for a, y, c in zip(alerts, outcomes, current)]
    hits = sum(a and y for a, y, _ in pairs)
    false = sum(a and not y for a, y, _ in pairs)
    events = sum(y for _, y, _ in pairs)
    calm = len(pairs) - events
    onsets = [a for a, y, c in pairs if y and not c]
    return {"alerts": hits + false, "hits": hits, "false_positives": false, "missed": events - hits,
            "recall": hits / events if events else None,
            "precision": hits / (hits + false) if hits + false else None,
            "false_positive_rate": false / calm if calm else None,
            "onsets": len(onsets), "onsets_detected": sum(onsets)}


def choose_threshold(probabilities, outcomes):
    """Seuil de meilleur F1 sur les couples reçus ; à égalité, le plus haut, qui alerte moins. None si aucun ne sert.

    F1 pèse autant une fausse alerte qu'un dépassement manqué : aucun autre arbitrage n'a été fixé pour le projet.
    """
    best = (0.0, None)
    for threshold in GRID:
        counts = alert_counts([p >= threshold for p in probabilities], outcomes, outcomes)
        total = 2 * counts["hits"] + counts["false_positives"] + counts["missed"]
        score = 2 * counts["hits"] / total if total else 0.0
        if score > 0 and score >= best[0]:
            best = (score, threshold)
    return best[1]


def before_test(series, splits):
    """Série coupée au début du test : aucune fonction de choix ne reçoit une valeur du test."""
    return Series(series.site, series.metric, series.start, series.values[:splits["test"].start])


def choose(all_series):
    """Référence simple, approche et seuils, à partir des seules heures antérieures au test."""
    entries, scores = [], {name: [] for name in APPROACHES}
    for full in all_series:
        splits = temporal_split(len(full.values), purge=PURGE)
        series, validation = before_test(full, splits), splits["validation"]
        for horizon in HORIZONS:
            learn, checked = cases(series, splits["train"], horizon), cases(series, validation, horizon)
            half = checked.origins >= middle_of(validation)
            stop, second = checked.where(~half), checked.where(half)
            entry = {"site": full.site, "horizon": horizon, "champion": None, "threshold": None, "rounds": None,
                     "train": {"n": len(learn), "exceedances": int(learn.outcomes.sum())},
                     "validation": {"n": len(checked), "exceedances": int(checked.outcomes.sum())},
                     "second_half": {"n": len(second), "exceedances": int(second.outcomes.sum())}}
            entries.append((entry, second, {}))
            if not learnable(learn) or not len(stop) or not len(second):
                continue
            simple = {name: brier(p, checked.outcomes) for name, p in simple_probabilities(learn, checked).items()}
            entry["champion"] = min(SIMPLE, key=simple.get)
            entry["validation"]["brier"] = simple
            first = train_classifier(learn, stop=stop)
            entry["rounds"] = max(1, first.best_iteration or MAX_ROUNDS)
            found = {"classifier": first.predict(second.rows, num_iteration=entry["rounds"]),
                     "quantiles": quantile_check(series, splits, horizon)}
            entries[-1][2].update(found)
            entry["second_half"]["brier"] = {
                **{name: brier(p, second.outcomes) for name, p in simple_probabilities(learn, second).items()},
                **{name: brier(p, second.outcomes) for name, p in found.items()}}
            for name in APPROACHES:
                scores[name].append(entry["second_half"]["brier"][name])
    if not scores[APPROACHES[0]]:
        raise ValueError("Aucune combinaison n'a assez de dépassements pour apprendre.")
    means = {name: math.fsum(found) / len(found) for name, found in scores.items()}
    approach = min(APPROACHES, key=means.get)
    for entry, second, found in entries:
        if found:
            entry["threshold"] = choose_threshold(found[approach], second.outcomes)
    return {"rule": RULE, "approach": approach, "mean_brier_second_half": means, "entries": [e for e, _, _ in entries]}


def model_probabilities(series, splits, horizon, approach, rounds, learn, asked):
    """Réapprentissage sur l'entraînement et la validation, puis probabilités aux origines demandées."""
    if approach == "classifier":
        return train_classifier(learn, rounds=rounds).predict(asked.rows)
    fitted = QuantileBoosting().fit_horizon(series, splits["train"], splits["validation"], horizon, CONTEXT)
    return np.array([probability_above(p) for p in fitted.predict(asked.rows, asked.lasts)])


def decide(result, rule=RULE):
    """Motifs de refus ; une liste vide rend l'alerte candidate pour cette combinaison, sans l'activer."""
    refusals = []
    ci = result["brier_diff_ci"]
    if ci is None or ci[1] >= 0:
        refusals.append("Brier : pas de gain démontré sur la meilleure méthode simple")
    if (min(result["exceedances"], result["n"] - result["exceedances"]) < rule["min_hours_per_class"]
            or min(result["exceedance_days"], result["calm_days"]) < rule["min_days_per_class"]):
        refusals.append("effectif insuffisant")
    low, high = rule["announced_over_observed"]
    ratio = result["reliability"]["announced_over_observed"]
    if result["reliability"]["gap"] > rule["max_reliability_gap"] or ratio is None or not low <= ratio <= high:
        refusals.append("fiabilité insuffisante")
    if result["threshold"] is None:
        refusals.append("aucun seuil utilisable sur la validation")
    return refusals


def judge(all_series, choices):
    """Mesures du test avec les choix gelés, puis décision pour chaque combinaison."""
    if choices["rule"] != RULE:
        raise ValueError("La règle a changé depuis les choix : refaire `choose` avant de lire le test.")
    frozen = {(e["site"], e["horizon"]): e for e in choices["entries"]}
    results = []
    for series in all_series:
        splits = temporal_split(len(series.values), purge=PURGE)
        past = before_test(series, splits)
        for horizon in HORIZONS:
            entry = frozen[(series.site, horizon)]
            if entry["champion"] is None:
                results.append({"site": series.site, "horizon": horizon, "candidate": False,
                                "refusals": ["trop peu de dépassements pour apprendre"]})
                continue
            learn = cases(past, range(0, splits["validation"].stop), horizon)
            test = cases(series, splits["test"], horizon)
            found = simple_probabilities(learn, test)
            found["lightgbm"] = model_probabilities(past, splits, horizon, choices["approach"], entry["rounds"], learn,
                                                    test)
            results.append(measure(test, found, entry))
    return results


def measure(test, found, entry):
    y, champion, threshold = test.outcomes, entry["champion"], entry["threshold"]
    scores = {name: brier(p, y) for name, p in found.items()}
    losses = {name: (np.asarray(p) - y) ** 2 for name, p in found.items()}

    def interval(name, block=RULE["block_hours"]):
        return block_bootstrap_ci([float(d) for d in losses["lightgbm"] - losses[name]], block=block,
                                  draws=RULE["draws"], level=RULE["level"])

    result = {
        "site": entry["site"], "horizon": entry["horizon"], "n": len(test), "exceedances": int(y.sum()),
        "exceedance_days": len({d for d, out in zip(test.days, y) if out}),
        "calm_days": len({d for d, out in zip(test.days, y) if not out}),
        "champion": champion, "threshold": threshold, "brier": scores,
        "skill_vs_frequency": {name: 1 - s / scores["frequency"] if scores["frequency"] else None
                               for name, s in scores.items()},
        "average_precision": {name: average_precision(p, y) for name, p in found.items()},
        "brier_diff": scores["lightgbm"] - scores[champion], "brier_diff_ci": interval(champion),
        "brier_diff_ci_48h": interval(champion, 48),
        "brier_diff_ci_by_simple": {name: interval(name) for name in SIMPLE},
        "reliability": reliability_summary(found["lightgbm"], y),
        "reliability_champion": reliability_summary(found[champion], y),
        "alert": None if threshold is None else alert_counts(found["lightgbm"] >= threshold, y, test.current),
        "alert_persistence": alert_counts(test.current, y, test.current),
    }
    result["refusals"] = decide(result)
    result["candidate"] = not result["refusals"]
    return result


def calibration_noise(rate, horizon, *, memory=0.92, hours=516, draws=600, seed=20261223):
    """Part des tirages où une probabilité parfaitement calibrée respecte la règle de fiabilité.

    Série gaussienne autorégressive : `memory` est la corrélation d'une heure à l'autre, voisine de celle de
    l'occupation à l'entraînement (0,87 à 0,92 selon l'hôpital). La vraie probabilité y est connue exactement.
    """
    from statistics import NormalDist

    rng, normal = np.random.default_rng(seed), NormalDist()
    limit = normal.inv_cdf(1 - rate)
    kept, spread = memory ** horizon, math.sqrt(1 - memory ** (2 * horizon))
    low, high = RULE["announced_over_observed"]
    passed = 0
    for _ in range(draws):
        shocks = rng.standard_normal(hours + horizon)
        level = [float(shocks[0])]
        for shock in shocks[1:]:
            level.append(memory * level[-1] + math.sqrt(1 - memory ** 2) * float(shock))
        probabilities = [normal.cdf((kept * v - limit) / spread) for v in level[:hours]]
        summary = reliability_summary(probabilities, [int(v > limit) for v in level[horizon:]])
        ratio = summary["announced_over_observed"]
        passed += summary["gap"] <= RULE["max_reliability_gap"] and ratio is not None and low <= ratio <= high
    return passed / draws


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text_digest(path):
    """Empreinte d'un fichier texte avec des fins de ligne LF : la même sous Windows, sous Linux et dans Git."""
    return hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def rounded(value):
    if isinstance(value, dict):
        return {key: rounded(found) for key, found in value.items()}
    if isinstance(value, (list, tuple)):
        return [rounded(found) for found in value]
    return round(value, 5) if isinstance(value, float) else value


def write(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rounded(report), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def main(argv=None):
    from ml.evaluation.run_backtest import SITES, load_archives, parse_archive

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("choose", "judge", "noise"))
    parser.add_argument("--archives", nargs="+", type=parse_archive, metavar="FORMAT=CHEMIN")
    parser.add_argument("--allow-real-data", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.step == "noise":
        print(json.dumps([{"rate": rate, "horizon": horizon, "accepted": round(calibration_noise(rate, horizon), 3)}
                          for rate in (0.1, 0.2, 0.3) for horizon in HORIZONS], indent=1))
        return 0
    if not args.archives or not args.out:
        parser.error("Préciser --archives et --out.")
    if not args.allow_real_data:
        parser.error("Le calcul sur archive réelle exige --allow-real-data (décision documentée).")
    chosen = args.out / "choix.json"
    if args.step == "judge" and not chosen.exists():
        parser.error("choix.json manque : lancer `choose` avant de lire le test.")
    loaded, _, _ = load_archives(args.archives, METRIC, SITES, ZONE)
    all_series = [loaded[site] for site in SITES if site in loaded]
    header = {"availability": "reconstructed", "metric": METRIC, "limit": LIMIT,
              "archives": {path.name: digest(path) for _, path in args.archives}}
    if args.step == "choose":
        if (args.out / "resultats.json").exists():
            parser.error("Le test a déjà été lu dans ce dossier : les choix ne se refont plus.")
        write(chosen, {**header, "frozen_at": datetime.now(UTC).isoformat(), **choose(all_series)})
        print(chosen)
        return 0
    choices = json.loads(chosen.read_text(encoding="utf-8"))
    if choices["archives"] != header["archives"]:
        parser.error("Les archives ne sont pas celles des choix.")
    splits = temporal_split(len(all_series[0].values), purge=PURGE)
    period = [(all_series[0].at(splits["test"].start + min(HORIZONS))).isoformat(),
              (all_series[0].at(splits["test"].stop - 1) + timedelta(hours=max(HORIZONS))).isoformat()]
    results = judge(all_series, choices)
    write(args.out / "resultats.json", {
        **header, "generated_at": datetime.now(UTC).isoformat(), "choices_frozen_at": choices["frozen_at"],
        "choices_sha256": text_digest(chosen), "rule": RULE, "approach": choices["approach"], "test_targets_utc": period,
        "activated": False, "candidates": sum(r["candidate"] for r in results), "results": results})
    print(args.out / "resultats.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
