"""Évaluation rétrospective rolling-origin, appariée sur les mêmes origines, sans fuite temporelle.

Le module est pur : il reçoit une grille horaire UTC (trous = None) et des modèles appelables.
Il ne lit aucune base et n'écrit aucun registre. Les résultats sur archive historique relèvent
du backtest (disponibilité reconstruite) et ne remplacent jamais la validation prospective.
"""
import math
import random
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Callable, Iterable, Sequence

HOUR = timedelta(hours=1)
QUANTILES = (0.1, 0.5, 0.9)


@dataclass(frozen=True)
class Series:
    site: str
    metric: str
    start: datetime
    values: tuple

    def at(self, index):
        return self.start + index * HOUR

    @property
    def coverage(self):
        return sum(v is not None for v in self.values) / len(self.values) if self.values else 0.0


@dataclass(frozen=True)
class Prediction:
    q50: float
    q10: float | None = None
    q90: float | None = None

    def __post_init__(self):
        values = [v for v in (self.q10, self.q50, self.q90) if v is not None]
        if not all(math.isfinite(v) for v in values):
            raise ValueError("Quantiles non finis.")
        if (self.q10 is None) != (self.q90 is None):
            raise ValueError("Bornes d'intervalle incomplètes.")
        if self.q10 is not None and not self.q10 <= self.q50 <= self.q90:
            raise ValueError("Quantiles désordonnés.")


@dataclass(frozen=True)
class Row:
    origin: int
    horizon: int
    model: str
    prediction: Prediction
    actual: float


Model = Callable[[Sequence, int], Prediction | None]


def hourly_grid(points: Iterable[tuple[datetime, float | None]], *, site, metric, tolerance=timedelta(minutes=10)):
    """Aligne des relevés horodatés UTC sur une grille horaire. Aucune imputation : un trou reste None."""
    ordered = sorted((t, v) for t, v in points if t.utcoffset() is not None)
    if not ordered:
        raise ValueError("Série vide.")
    start = ordered[0][0]
    size = int((ordered[-1][0] - start) / HOUR) + 1
    values = [None] * size
    for stamp, value in ordered:
        index = round((stamp - start) / HOUR)
        if abs(stamp - (start + index * HOUR)) <= tolerance and value is not None and math.isfinite(value):
            values[index] = float(value)
    return Series(site, metric, start, tuple(values))


# Baselines de référence : mêmes règles que le registre (aucune valeur inventée).
def persistence(context, horizon):
    return Prediction(context[-1]) if context and context[-1] is not None else None


def seasonal(period):
    def model(context, horizon):
        lag = period - horizon
        if lag < 0 or len(context) <= lag:
            return None
        value = context[-1 - lag]
        return Prediction(value) if value is not None else None

    model.__name__ = f"seasonal_{period}"
    model.period = period
    return model


BASELINES = {"persistence-v1": persistence, "daily-naive-v1": seasonal(24), "weekly-naive-v1": seasonal(168)}


def reachable(model, horizon, context):
    """Faux si le modèle ne peut jamais prévoir : méthode saisonnière dont l'heure de référence est postérieure à
    l'origine (horizon au-delà de la période) ou hors de la fenêtre de contexte."""
    period = getattr(model, "period", None)
    return period is None or 0 <= period - horizon < context


def temporal_split(size, *, train=0.6, validation=0.2, purge=24):
    """Trois plages d'origines disjointes ; `purge` heures retirées aux frontières (cibles traversantes)."""
    if not 0 < train < 1 or not 0 <= validation < 1 or train + validation >= 1:
        raise ValueError("Fractions de découpage invalides.")
    a, b = int(size * train), int(size * (train + validation))
    return {"train": range(0, max(0, a - purge)), "validation": range(a, max(a, b - purge)),
            "test": range(b, max(b, size - purge))}


def context_window(values, origin, context):
    """Passé disponible à l'origine, valeur de l'origine comprise ; None si l'origine n'est pas observée."""
    if origin < 0 or origin >= len(values) or values[origin] is None:
        return None
    return values[max(0, origin - context + 1): origin + 1]


def rolling_origin(series: Series, models: dict[str, Model], horizons: Sequence[int], origins: Iterable[int], *,
                   context=168):
    """Produit, pour chaque origine observée, les prévisions de chaque modèle à partir du seul passé."""
    rows, abstentions = [], defaultdict(int)
    values = series.values
    for origin in origins:
        window = context_window(values, origin, context)
        if window is None:
            continue
        for horizon in horizons:
            target = origin + horizon
            if target >= len(values):
                continue
            actual = values[target]
            for name, model in models.items():
                prediction = (model(window, horizon, origin=origin) if getattr(model, "uses_origin", False)
                              else model(window, horizon))
                if prediction is None:
                    abstentions[name] += 1
                    continue
                if actual is not None:
                    rows.append(Row(origin, horizon, name, prediction, actual))
    return rows, dict(abstentions)


def precomputed(predict_batch, series: Series, origins: Iterable[int], horizons: Sequence[int], *, context=168):
    """Modèle appelable dont les prévisions sont calculées d'avance, par lots, sur les fenêtres des origines.

    `predict_batch(fenêtres, horizon)` renvoie une Prediction ou None par fenêtre. Le résultat ne dépend que de la
    fenêtre et de l'horizon : deux origines au passé identique reçoivent donc la même prévision.
    """
    windows = {}
    for origin in origins:
        window = context_window(series.values, origin, context)
        if window is not None:
            windows.setdefault(window, None)
    batch = list(windows)
    table = {}
    for horizon in horizons:
        predictions = predict_batch(batch, horizon) if batch else []
        if len(predictions) != len(batch):
            raise ValueError("Nombre de prévisions différent du nombre de fenêtres.")
        table.update(((window, horizon), prediction) for window, prediction in zip(batch, predictions))

    def model(context_values, horizon):
        return table[(tuple(context_values), horizon)]

    return model


def by_origin(table):
    """Modèle appelable qui lit des prévisions calculées d'avance pour chaque couple (origine, horizon).

    Il sert aux modèles qui ont besoin de l'heure de l'origine (calendrier) et qui sont entraînés sur la série :
    le banc d'essai lui transmet l'origine, jamais la valeur cible.
    """
    def model(context_values, horizon, *, origin):
        # Une origine absente de la table est une abstention du modèle, comptée comme telle.
        return table.get((origin, horizon))

    model.uses_origin = True
    return model


def paired(rows: Sequence[Row], models: Sequence[str]):
    """Garde uniquement les (origine, horizon) où tous les modèles ont prévu et où la cible est observée."""
    by_key = defaultdict(dict)
    for row in rows:
        by_key[(row.origin, row.horizon)][row.model] = row
    return [row for key, group in sorted(by_key.items()) if set(models) <= set(group)
            for name, row in sorted(group.items()) if name in models]


def pinball(prediction: Prediction, actual):
    losses = []
    for q, value in zip(QUANTILES, (prediction.q10, prediction.q50, prediction.q90)):
        if value is not None:
            diff = actual - value
            losses.append(max(q * diff, (q - 1) * diff))
    return math.fsum(losses) / len(losses)


def seasonal_scale(values, period=24):
    """Échelle MASE : MAE du naïf saisonnier sur la plage d'entraînement (paires observées seulement)."""
    diffs = [abs(values[i] - values[i - period]) for i in range(period, len(values))
             if values[i] is not None and values[i - period] is not None]
    return math.fsum(diffs) / len(diffs) if diffs else None


def block_bootstrap_ci(differences, *, block=24, draws=500, seed=20261206, level=0.9):
    """Intervalle bootstrap par blocs mobiles de la moyenne des écarts (séries autocorrélées)."""
    n = len(differences)
    if n < 2 * block:
        return None
    rng = random.Random(seed)
    starts = range(n - block + 1)
    means = []
    for _ in range(draws):
        sample = []
        while len(sample) < n:
            s = rng.choice(starts)
            sample.extend(differences[s:s + block])
        means.append(math.fsum(sample[:n]) / n)
    means.sort()
    low, high = (1 - level) / 2, 1 - (1 - level) / 2
    return means[int(low * (draws - 1))], means[int(high * (draws - 1))]


@dataclass
class Score:
    model: str
    horizon: int
    n: int
    mae: float
    rmse: float
    bias: float
    pinball: float
    interval_n: int
    coverage: float | None
    width: float | None
    mase: float | None
    relative_mae: float | None = None
    mae_diff_ci: tuple | None = field(default=None)


def score(rows: Sequence[Row], *, reference="persistence-v1", scale=None):
    """Métriques par modèle et horizon ; comparaison appariée à la référence sur les mêmes cibles."""
    groups = defaultdict(list)
    for row in rows:
        groups[(row.model, row.horizon)].append(row)
    results = []
    for (model, horizon), group in sorted(groups.items()):
        errors = [r.prediction.q50 - r.actual for r in group]
        intervals = [r for r in group if r.prediction.q10 is not None]
        mae = math.fsum(abs(e) for e in errors) / len(errors)
        results.append(Score(
            model=model, horizon=horizon, n=len(group), mae=mae,
            rmse=math.sqrt(math.fsum(e * e for e in errors) / len(errors)),
            bias=math.fsum(errors) / len(errors),
            pinball=math.fsum(pinball(r.prediction, r.actual) for r in group) / len(group),
            interval_n=len(intervals),
            coverage=(sum(r.prediction.q10 <= r.actual <= r.prediction.q90 for r in intervals) / len(intervals)
                      if intervals else None),
            width=(math.fsum(r.prediction.q90 - r.prediction.q10 for r in intervals) / len(intervals)
                   if intervals else None),
            mase=mae / scale if scale else None))
    by_key = {(s.model, s.horizon): s for s in results}
    for s in results:
        ref = by_key.get((reference, s.horizon))
        if ref and ref.mae:
            s.relative_mae = s.mae / ref.mae
        if ref and s.model != reference:
            ref_rows = {(r.origin): r for r in groups[(reference, s.horizon)]}
            diffs = [abs(r.prediction.q50 - r.actual) - abs(ref_rows[r.origin].prediction.q50 - r.actual)
                     for r in groups[(s.model, s.horizon)] if r.origin in ref_rows]
            s.mae_diff_ci = block_bootstrap_ci(diffs)
    return results


def conformal_intervals(model: Model, validation_rows: Sequence[Row], *, coverage=0.8):
    """Ajoute à un modèle ponctuel des bornes empiriques apprises sur la seule plage de validation."""
    residuals = defaultdict(list)
    for row in validation_rows:
        residuals[row.horizon].append(row.actual - row.prediction.q50)
    bounds = {}
    tail = (1 - coverage) / 2
    for horizon, values in residuals.items():
        values.sort()
        last = len(values) - 1
        # Rangs symétriques ; la tolérance absorbe l'arrondi binaire (1 - 0,8 n'égale pas exactement 0,2 en flottant).
        low = values[max(0, math.floor(tail * last + 1e-9))]
        high = values[min(last, math.ceil((1 - tail) * last - 1e-9))]
        bounds[horizon] = (min(0.0, low), max(0.0, high))

    def calibrated(context, horizon):
        point = model(context, horizon)
        if point is None or horizon not in bounds:
            return point
        low, high = bounds[horizon]
        return Prediction(point.q50, max(0.0, point.q50 + low), point.q50 + high)

    calibrated.bounds = bounds
    calibrated.period = getattr(model, "period", None)
    return calibrated
