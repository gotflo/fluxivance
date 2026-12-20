"""Modèle d'apprentissage classique de G6 : LightGBM en régression quantile directe.

Pour chaque horizon, trois modèles (q10, q50, q90) apprennent l'écart entre la valeur cible et la dernière valeur
connue. Leurs variables viennent de la seule fenêtre de contexte et du calendrier de Toronto : un retard qui
tomberait après l'origine reste vide, si bien qu'aucune valeur future n'entre dans une prévision.

L'apprentissage ne lit jamais le test :
1. entraînement sur les origines d'entraînement, arrêt anticipé sur la première moitié de la validation ;
2. sur la seconde moitié, que l'étape 1 n'a pas vue : erreur de validation et marge de calibration conforme (CQR)
   qui élargit, ou resserre, l'intervalle q10-q90 pour viser 80 % ;
3. réapprentissage sur l'entraînement et toute la validation avec les itérations retenues, puis prévision du test,
   à laquelle la marge de l'étape 2 s'applique.

Les trois quantiles sont remis dans l'ordre (réarrangement) puis ramenés à zéro s'ils sont négatifs : les trois
cibles sont des comptes ou des taux, et un taux supérieur à 100 % reste permis.

En service, limiter numpy et LightGBM à un fil (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`) : sur un petit
serveur, plusieurs fils ralentissent une prévision isolée et réservent de la mémoire inutilement.
"""
import math
import time
from dataclasses import dataclass
from datetime import timedelta
from zoneinfo import ZoneInfo

import numpy as np

from ml.evaluation.backtest import QUANTILES, Prediction, context_window, pinball

ZONE = ZoneInfo("America/Toronto")
FEATURES = (
    "last", "lag_1", "lag_2", "lag_3", "lag_6", "lag_12", "target_minus_24", "target_minus_168", "origin_minus_24",
    "mean_3", "mean_6", "mean_24", "mean_168", "std_24", "min_24", "max_24", "missing_24",
    "target_hour", "target_weekday", "target_weekend", "origin_hour",
)
PARAMS = {
    "objective": "quantile", "learning_rate": 0.05, "num_leaves": 15, "min_data_in_leaf": 20,
    "feature_fraction": 0.9, "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 1.0,
    "deterministic": True, "force_row_wise": True, "num_threads": 1, "seed": 20261212, "verbosity": -1,
}
MAX_ROUNDS = 2000
PATIENCE = 100
COVERAGE = 0.8


def _stat(function, values):
    return float(function(values)) if len(values) else math.nan


def features(window, horizon, origin_at):
    """Variables connues à l'origine. `window` finit sur la valeur de l'origine ; un trou vaut None."""
    values = np.array([math.nan if v is None else v for v in window], dtype=float)
    size = len(values)

    def back(hours):
        # Valeur observée `hours` heures avant l'origine ; une heure postérieure à l'origine n'est jamais lue.
        return float(values[size - 1 - hours]) if 0 <= hours < size else math.nan

    def tail(hours):
        part = values[max(0, size - hours):]
        return part[~np.isnan(part)]

    last_day = tail(24)
    target = (origin_at + timedelta(hours=horizon)).astimezone(ZONE)
    origin = origin_at.astimezone(ZONE)
    return [
        back(0), back(1), back(2), back(3), back(6), back(12), back(24 - horizon), back(168 - horizon), back(24),
        _stat(np.mean, tail(3)), _stat(np.mean, tail(6)), _stat(np.mean, last_day), _stat(np.mean, tail(168)),
        _stat(np.std, last_day), _stat(np.min, last_day), _stat(np.max, last_day), 24 - len(last_day),
        target.hour, target.weekday(), int(target.weekday() >= 5), origin.hour,
    ]


def design(series, origins, horizon, context):
    """Matrice des variables, écarts cibles (NaN si la cible manque) et origines retenues (origine observée)."""
    rows, deltas, kept = [], [], []
    values = series.values
    for origin in origins:
        window = context_window(values, origin, context)
        if window is None:
            continue
        target = origin + horizon
        actual = values[target] if target < len(values) else None
        rows.append(features(window, horizon, series.at(origin)))
        deltas.append(math.nan if actual is None else actual - window[-1])
        kept.append(origin)
    matrix = np.array(rows, dtype=float).reshape(len(rows), len(FEATURES))
    return matrix, np.array(deltas, dtype=float), np.array(kept, dtype=int)


def assemble(last, deltas):
    """q10, q50, q90 en niveau : dernière valeur plus écarts prévus, remis dans l'ordre, sans valeur négative."""
    low, mid, high = sorted(max(0.0, last + float(d)) for d in deltas)
    return Prediction(mid, low, high)


def conformal_margin(scores, coverage=COVERAGE):
    """Marge CQR : quantile de rang ceil(coverage (n + 1)) des écarts max(q10 - y, y - q90)."""
    ordered = sorted(scores)
    rank = math.ceil(coverage * (len(ordered) + 1))
    return ordered[min(rank, len(ordered)) - 1]


def widen(prediction, margin):
    """Applique la marge aux bornes ; la médiane ne bouge pas et reste entre les bornes, q10 reste positif."""
    low = min(prediction.q50, max(0.0, prediction.q10 - margin))
    high = max(prediction.q50, prediction.q90 + margin)
    return Prediction(prediction.q50, low, high)


@dataclass(frozen=True)
class FittedHorizon:
    """Trois modèles appris pour un horizon (q10, q50, q90), avec leur marge de calibration."""

    boosters: tuple
    margin: float | None
    threads: int
    rounds: dict
    train_rows: int
    validation: dict

    def predict(self, rows, lasts):
        """Une prévision par ligne de variables ; `lasts` donne la valeur observée à chaque origine."""
        if len(rows) == 0:
            return []
        outputs = [booster.predict(rows, num_threads=self.threads) for booster in self.boosters]
        raw = [assemble(last, [out[i] for out in outputs]) for i, last in enumerate(lasts)]
        return raw if self.margin is None else [widen(p, self.margin) for p in raw]


class QuantileBoosting:
    """Trois régressions quantiles LightGBM par horizon, entraînées sur une seule série."""

    def __init__(self, params=None, *, max_rounds=MAX_ROUNDS, patience=PATIENCE, calibrate=True):
        self.params = {**PARAMS, **(params or {})}
        self.max_rounds, self.patience, self.calibrate = max_rounds, patience, calibrate

    def _train(self, x, y, q, rounds, valid=None):
        import lightgbm as lgb

        keep = ~np.isnan(y)
        train = lgb.Dataset(x[keep], y[keep], feature_name=list(FEATURES), free_raw_data=True)
        params = {**self.params, "alpha": q}
        if valid is None:
            return lgb.train(params, train, num_boost_round=rounds)
        vx, vy = valid
        mask = ~np.isnan(vy)
        check = lgb.Dataset(vx[mask], vy[mask], reference=train)
        return lgb.train(params, train, num_boost_round=rounds, valid_sets=[check],
                         callbacks=[lgb.early_stopping(self.patience, verbose=False)])

    def fit_horizon(self, series, train, validation, horizon, context):
        """Apprend les trois quantiles d'un horizon sur les origines antérieures à `validation.stop`.

        Retourne None si l'historique ne suffit pas : l'horizon s'abstiendra.
        """
        middle = validation.start + len(validation) // 2
        threads = self.params["num_threads"]
        x, y, origins = design(series, range(0, validation.stop), horizon, context)
        observed = ~np.isnan(y)
        learn = origins < train.stop
        stop = (origins >= validation.start) & (origins < middle)
        check = origins >= middle
        if (np.count_nonzero(learn & observed) < 2 * self.params["min_data_in_leaf"]
                or not np.any(stop & observed) or not np.any(check & observed)):
            return None
        checks, boosters, rounds = [], [], {}
        for q in QUANTILES:
            first = self._train(x[learn], y[learn], q, self.max_rounds, valid=(x[stop], y[stop]))
            rounds[q] = max(1, first.best_iteration or self.max_rounds)
            checks.append(first.predict(x[check], num_iteration=rounds[q], num_threads=threads))
            boosters.append(self._train(x, y, q, rounds[q]))
        pairs = []
        for i, origin in enumerate(origins[check]):
            delta = y[check][i]
            if not math.isnan(delta):
                last = series.values[origin]
                pairs.append((assemble(last, [c[i] for c in checks]), last + delta))
        margin = conformal_margin([max(p.q10 - a, a - p.q90) for p, a in pairs]) if self.calibrate else 0.0
        return FittedHorizon(tuple(boosters), margin if self.calibrate else None, threads,
                             {str(q): rounds[q] for q in QUANTILES}, int(np.count_nonzero(observed)), {
            "n": len(pairs), "first_origin": int(middle),
            "mae": math.fsum(abs(p.q50 - a) for p, a in pairs) / len(pairs),
            "pinball": math.fsum(pinball(p, a) for p, a in pairs) / len(pairs),
            "raw_coverage": sum(p.q10 <= a <= p.q90 for p, a in pairs) / len(pairs),
            "margin": margin,
        })

    def fit_predict(self, series, splits, horizons, context, test_origins=None):
        """Prévisions du test pour chaque (origine, horizon), et un relevé de l'apprentissage.

        `splits` vient de `temporal_split` ; la purge entre les plages doit couvrir l'horizon le plus long, sinon
        des cibles du test entreraient dans le réapprentissage. Un horizon sans assez d'historique n'a aucune
        prévision : c'est une abstention. Le relevé donne, par horizon, les itérations de chaque quantile, l'erreur
        et la couverture brute sur la seconde moitié de la validation, la marge de calibration et les durées.
        """
        longest = max(horizons)
        train, validation, test = splits["train"], splits["validation"], splits["test"]
        table, info = {}, {"rounds": {}, "validation": {h: None for h in horizons}, "train_rows": {},
                           "fit_seconds": 0.0, "predict_seconds": 0.0, "windows": 0, "model_bytes": 0}
        if len(train) == 0 or len(validation) < 2:
            return table, info
        if validation.start - train.stop < longest or test.start - validation.stop < longest:
            raise ValueError("Purge plus courte que l'horizon le plus long : des cibles franchiraient les frontières.")
        test_origins = test if test_origins is None else test_origins
        for horizon in horizons:
            started = time.perf_counter()
            fitted = self.fit_horizon(series, train, validation, horizon, context)
            if fitted is None:
                continue
            info["fit_seconds"] += time.perf_counter() - started
            info["model_bytes"] += sum(len(b.model_to_string()) for b in fitted.boosters)
            info["validation"][horizon] = fitted.validation
            info["rounds"][horizon] = fitted.rounds
            info["train_rows"][horizon] = fitted.train_rows
            rows, _, kept = design(series, test_origins, horizon, context)
            info["windows"] += len(kept)
            started = time.perf_counter()
            predictions = fitted.predict(rows, [series.values[o] for o in kept])
            info["predict_seconds"] += time.perf_counter() - started
            table.update({(int(origin), horizon): p for origin, p in zip(kept, predictions)})
        return table, info
