"""Références ponctuelles V6 sur une grille horaire UTC sans imputation."""

from datetime import datetime, timedelta

from packages.features.hospital import as_utc

MODELS = {"persistence-v1": 0, "daily-naive-v1": 24, "weekly-naive-v1": 168,
          "daily-naive-v2": 24, "weekly-naive-v2": 168}
# La v1 exige sept jours sans aucun trou. La v2 exige seulement l'heure de référence, comme le comparatif G6 :
# le fournisseur publie chaque jour quelques lots sans nombre de patients (ADR 0009).
COMPLETE_WEEK = ("daily-naive-v1", "weekly-naive-v1")
CURRENT = ("persistence-v1", "daily-naive-v2", "weekly-naive-v2")
HORIZONS = (1, 3, 6, 12, 24)


def configuration(model):
    """Fiche du modèle au registre ; celles de la v1 sont inscrites par la migration 0004."""
    if MODELS[model] == 0:
        return {"period_hours": 0}
    rule = {"required_valid_hours": 168} if model in COMPLETE_WEEK else {"required": "reference_hour"}
    return {"period_hours": MODELS[model], **rule}


def predict(features, generated_at, horizon, model):
    if model not in MODELS or horizon not in HORIZONS:
        raise ValueError("Modèle ou horizon inconnu.")
    generated = as_utc(generated_at)
    origin = datetime.fromisoformat(features["origin_at"])
    cutoff = datetime.fromisoformat(features["cutoff_at"])
    if not origin <= cutoff <= generated < origin + timedelta(hours=horizon):
        raise ValueError("La cible doit suivre une émission postérieure ou égale au cutoff.")
    lags = features["hourly_lags"]
    if features["current_stale"] or generated - origin > timedelta(minutes=120):
        return None, "stale_input"
    if lags[0] is None:
        return None, "missing_or_invalid_origin"
    period = MODELS[model]
    if period == 0:
        return lags[0], None
    if model in COMPLETE_WEEK and any(value is None for value in lags[:168]):
        return None, "incomplete_valid_week"
    reference = lags[period - horizon]
    if reference is None:
        return None, "missing_seasonal_reference"
    return reference, None
