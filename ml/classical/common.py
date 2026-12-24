"""Modèle commun : LightGBM appris sur toutes les urgences des archives, puis appliqué aux hôpitaux suivis.

Le modèle de service apprend chaque hôpital seul. Ici, un seul modèle par horizon et par quantile apprend de toutes
les urgences à la fois. Pour qu'un grand hôpital et un petit se comparent, les niveaux et l'écart à prévoir sont
divisés par la moyenne des 168 dernières heures de l'hôpital (1 au moins). Cette échelle est connue à l'origine ;
son logarithme devient une variable, car un petit nombre de patients varie davantage en proportion.

Quatre recettes, comparées sur les mêmes origines :
- `local` : le modèle de service, appris sur le seul hôpital. C'est la référence ;
- `commun` : le modèle appris sur toutes les urgences ;
- `ajuste` : le modèle commun, puis des arbres appris sur les écarts qui restent dans le seul hôpital ;
- `moyenne` : la moyenne des quantiles de `local` et de `commun`.

Un témoin, `deux_locaux`, moyenne le modèle de service et le même modèle appris avec une autre graine. Moyenner deux
modèles suffit parfois à réduire l'erreur : le témoin dit si le gain de `moyenne` vient bien des autres urgences.

Toutes suivent les étapes du modèle de service (voir `boosting.py`) : arrêt anticipé sur la première moitié de la
validation, marge de calibration de l'hôpital sur la seconde, puis réapprentissage sur l'entraînement et toute la
validation. Les frontières sont des instants : une urgence dont l'archive commence plus tard s'arrête à la même date
que les autres, si bien qu'aucune ne montre au modèle commun une heure de la période de test.
"""
import math
from dataclasses import dataclass, replace

import numpy as np

from ml.classical.boosting import (FEATURES, PARAMS, QuantileBoosting, assemble, conformal_margin, design, widen)
from ml.evaluation.backtest import HOUR, QUANTILES, pinball

LOCAL = "local"
RECIPES = ("commun", "ajuste", "moyenne")
CONTROL = "deux_locaux"
CONTROL_SEED = 20261213
# Environ cent fois plus de lignes que pour un hôpital : des arbres plus fins, des feuilles mieux remplies.
COMMON_PARAMS = {**PARAMS, "num_leaves": 63, "min_data_in_leaf": 200, "num_threads": 4}
# Toutes les variables exprimées dans l'unité de la mesure : elles précèdent le nombre d'heures manquantes.
LEVELS = list(range(FEATURES.index("missing_24")))
SCALE = FEATURES.index("mean_168")
COMMON_FEATURES = (*FEATURES, "log_scale")


def rescale(rows):
    """Lignes de variables en proportion du niveau habituel de l'hôpital, et ce niveau."""
    rows = np.asarray(rows, dtype=float).reshape(-1, len(FEATURES))
    scale = np.maximum(rows[:, SCALE], 1.0)
    shared = rows.copy()
    shared[:, LEVELS] /= scale[:, None]
    return np.column_stack([shared, np.log(scale)]), scale


@dataclass(frozen=True)
class Rows:
    """Lignes d'une urgence pour un horizon. `origins` est compté depuis le début de l'hôpital de référence."""

    x: np.ndarray
    y: np.ndarray
    origins: np.ndarray
    last: np.ndarray


def site_rows(series, start, stop, horizon, context):
    """Origines de `series` antérieures à `stop`, un rang horaire compté depuis `start`."""
    shift = (series.start - start) / HOUR
    if shift != int(shift):
        raise ValueError("Séries décalées d'une fraction d'heure.")
    shift = int(shift)
    x, y, kept = design(series, range(0, max(0, min(len(series.values), stop - shift))), horizon, context)
    return Rows(x, y, kept + shift, np.array([series.values[o] for o in kept], dtype=float))


@dataclass(frozen=True)
class Stages:
    """Plages d'origines d'un apprentissage, en rangs horaires de l'hôpital de référence."""

    train_stop: int
    start: int
    middle: int
    stop: int

    @classmethod
    def of(cls, train, validation):
        return cls(train.stop, validation.start, validation.start + len(validation) // 2, validation.stop)

    def masks(self, origins):
        """Apprentissage, arrêt anticipé, contrôle."""
        return (origins < self.train_stop, (origins >= self.start) & (origins < self.middle),
                (origins >= self.middle) & (origins < self.stop))


# Écarts prévus par quantile, en unités de la mesure, à partir des lignes brutes de variables.
@dataclass(frozen=True)
class LocalPart:
    boosters: tuple

    def deltas(self, rows):
        return [b.predict(rows, num_threads=1) for b in self.boosters]


@dataclass(frozen=True)
class CommonPart:
    boosters: tuple
    threads: int = 1

    def deltas(self, rows):
        shared, scale = rescale(rows)
        return [b.predict(shared, num_threads=self.threads) * scale for b in self.boosters]


@dataclass(frozen=True)
class Added:
    base: object
    correction: LocalPart

    def deltas(self, rows):
        return [a + b for a, b in zip(self.base.deltas(rows), self.correction.deltas(rows))]


@dataclass(frozen=True)
class Averaged:
    parts: tuple

    def deltas(self, rows):
        return [np.mean(group, axis=0) for group in zip(*(part.deltas(rows) for part in self.parts))]


@dataclass(frozen=True)
class Fitted:
    """Une recette apprise pour un hôpital et un horizon."""

    part: object
    margin: float
    validation: dict

    def predict(self, rows, lasts):
        if len(rows) == 0:
            return []
        deltas = self.part.deltas(np.asarray(rows, dtype=float))
        return [widen(assemble(last, [d[i] for d in deltas]), self.margin) for i, last in enumerate(lasts)]


def finish(first, final, own, check):
    """Marge de calibration et erreurs mesurées avec le premier apprentissage, sur la plage de contrôle."""
    keep = check & ~np.isnan(own.y)
    deltas = first.deltas(own.x[keep])
    pairs = [(assemble(last, [d[i] for d in deltas]), last + delta)
             for i, (last, delta) in enumerate(zip(own.last[keep], own.y[keep]))]
    margin = conformal_margin([max(p.q10 - a, a - p.q90) for p, a in pairs])
    return Fitted(final, margin, {
        "n": len(pairs), "margin": margin,
        "mae": math.fsum(abs(p.q50 - a) for p, a in pairs) / len(pairs),
        "pinball": math.fsum(pinball(p, a) for p, a in pairs) / len(pairs),
        "raw_coverage": sum(p.q10 <= a <= p.q90 for p, a in pairs) / len(pairs)})


def train(x, y, q, params, names, rounds, *, valid=None, offset=None, patience=100):
    """Un booster pour un quantile. `offset` : écarts déjà prévus, dont les arbres n'apprennent que le reste."""
    import lightgbm as lgb

    keep = ~np.isnan(y)
    data = lgb.Dataset(x[keep], y[keep], feature_name=list(names), free_raw_data=True,
                       init_score=None if offset is None else offset[keep])
    params = {**params, "alpha": q}
    if valid is None:
        return lgb.train(params, data, num_boost_round=rounds)
    vx, vy, shift = valid
    mask = ~np.isnan(vy)
    watch = lgb.Dataset(vx[mask], vy[mask], reference=data, init_score=None if shift is None else shift[mask])
    return lgb.train(params, data, num_boost_round=rounds, valid_sets=[watch],
                     callbacks=[lgb.early_stopping(patience, verbose=False)])


class CommonBoosting:
    """Apprend le modèle commun d'un horizon, puis les recettes de chaque hôpital suivi."""

    def __init__(self, local=None, params=None, *, max_rounds=2000, patience=100):
        self.local = local or QuantileBoosting(max_rounds=max_rounds, patience=patience)
        self.params = {**COMMON_PARAMS, **(params or {})}
        self.max_rounds, self.patience = max_rounds, patience

    def _two_passes(self, x, y, masks, params, names, offsets=None):
        """Boosters du premier apprentissage, boosters réappris jusqu'à la fin de la validation, itérations."""
        learn, stop, _ = masks
        first, final, rounds = [], [], {}
        for i, q in enumerate(QUANTILES):
            early, late = (None, None) if offsets is None else (offsets[0][i], offsets[1][i])
            options = {"patience": self.patience}
            booster = train(x[learn], y[learn], q, params, names, self.max_rounds, **options,
                            valid=(x[stop], y[stop], None if early is None else early[stop]),
                            offset=None if early is None else early[learn])
            rounds[str(q)] = max(1, booster.best_iteration or self.max_rounds)
            first.append(booster)
            final.append(train(x, y, q, params, names, rounds[str(q)], offset=late))
        return tuple(first), tuple(final), rounds

    def fit_common(self, sites, stages):
        """Modèle commun appris sur les lignes de toutes les urgences : premier apprentissage, version finale, relevé."""
        sites = [s for s in sites if len(s.y) and np.any(~np.isnan(s.y))]
        parts = [rescale(s.x) for s in sites]
        x = np.concatenate([shared for shared, _ in parts])
        y = np.concatenate([s.y / scale for s, (_, scale) in zip(sites, parts)])
        origins = np.concatenate([s.origins for s in sites])
        if len(origins) and origins.max() >= stages.stop:
            raise ValueError("Une urgence dépasse la fin de la validation.")
        first, final, rounds = self._two_passes(x, y, stages.masks(origins), self.params, COMMON_FEATURES)
        threads = self.params["num_threads"]
        return CommonPart(first, threads), CommonPart(final, threads), {
            "sites": len(sites), "rows": int(np.count_nonzero(~np.isnan(y))), "rounds": rounds}

    def fit_site(self, own, stages, common):
        """Recettes et témoin d'un hôpital, ou None si son historique ne suffit pas (mêmes refus que le service)."""
        masks = stages.masks(own.origins)
        observed = ~np.isnan(own.y)
        learn, stop, check = masks
        if (np.count_nonzero(learn & observed) < 2 * self.local.params["min_data_in_leaf"]
                or not np.any(stop & observed) or not np.any(check & observed)):
            return None
        common_first, common_final = common
        first, final, rounds = self._two_passes(own.x, own.y, masks, self.local.params, FEATURES)
        alone_first, alone_final = LocalPart(first), LocalPart(final)
        offsets = common_first.deltas(own.x), common_final.deltas(own.x)
        first, final, tuned = self._two_passes(own.x, own.y, masks, self.local.params, FEATURES, offsets)
        twin = self._two_passes(own.x, own.y, masks, {**self.local.params, "seed": CONTROL_SEED}, FEATURES)
        result = {
            LOCAL: finish(alone_first, alone_final, own, check),
            "commun": finish(common_first, common_final, own, check),
            "ajuste": finish(Added(common_first, LocalPart(first)), Added(common_final, LocalPart(final)), own, check),
            "moyenne": finish(Averaged((alone_first, common_first)), Averaged((alone_final, common_final)), own, check),
            CONTROL: finish(Averaged((alone_first, LocalPart(twin[0]))), Averaged((alone_final, LocalPart(twin[1]))),
                            own, check),
        }
        for name, used in ((LOCAL, rounds), ("ajuste", tuned)):
            result[name] = replace(result[name], validation={**result[name].validation, "rounds": used})
        return result
