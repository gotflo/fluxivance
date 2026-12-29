"""Adaptation LoRA de Chronos-2 aux urgences du Québec : préparation des fenêtres, apprentissage, prévision.

LoRA ajoute à Chronos-2 de petites matrices apprises (moins de 1 % de ses paramètres) sans toucher à ses poids. Un
seul adaptateur apprend les trois mesures de toutes les urgences des archives : Chronos-2 ramène lui-même chaque
fenêtre à une échelle commune.

Aucune heure de contrôle ni de test n'entre dans l'apprentissage :
1. l'adaptateur n'apprend que sur les heures d'entraînement, coupées à la même date pour toutes les urgences ;
2. l'arrêt anticipé regarde des fenêtres dont la cible finit avant le milieu de la validation ;
3. la seconde moitié de la validation sert ensuite à calibrer les intervalles, puis le test est lu.

Les poids d'origine restent ceux du manifeste. L'adaptateur s'enregistre à part, hors de Git.
"""
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np

from ml.evaluation.backtest import HOUR, Prediction, QUANTILES

CONTEXT = 168
# Une tranche de Chronos-2 couvre 16 heures : 6 heures suffisent aux horizons du service (1, 3 et 6 heures).
LENGTH = 6
BATCH = 64
MAX_STEPS = 3000
EVERY = 200
PATIENCE = 5
STRIDE = 12


def as_array(values):
    return np.array([math.nan if v is None else v for v in values], dtype=np.float32)


def shift_of(series, start):
    shift = (series.start - start) / HOUR
    if shift != int(shift):
        raise ValueError("Séries décalées d'une fraction d'heure.")
    return int(shift)


def training_inputs(everyone, start, stop):
    """Séries limitées aux heures d'entraînement. `stop` : rang horaire compté depuis `start`, exclu."""
    kept = []
    for series in everyone:
        values = as_array(series.values[:max(0, stop - shift_of(series, start))])
        if len(values) >= CONTEXT + LENGTH and np.count_nonzero(~np.isnan(values)) >= len(values) / 2:
            kept.append(values)
    return kept


def stopping_windows(everyone, start, first, middle, stride=STRIDE):
    """Fenêtres de l'arrêt anticipé : contexte complet puis cible, toutes les `stride` heures, finies avant `middle`."""
    kept = []
    for series in everyone:
        shift = shift_of(series, start)
        for origin in range(first, middle - LENGTH, stride):
            local = origin - shift
            if local - CONTEXT + 1 < 0 or local + LENGTH >= len(series.values) or series.values[local] is None:
                continue
            values = as_array(series.values[local - CONTEXT + 1: local + LENGTH + 1])
            if not np.all(np.isnan(values[CONTEXT:])):
                kept.append(values)
    return kept


def fit(pipeline, inputs, windows, folder, *, rate, seed, max_steps=MAX_STEPS):
    """Apprend un adaptateur et l'enregistre. Rend le modèle adapté et le relevé de l'apprentissage."""
    import torch
    from transformers import EarlyStoppingCallback, TrainerCallback, set_seed

    history = []

    class Keep(TrainerCallback):
        def on_evaluate(self, args, state, control, metrics=None, **_):
            history.append({"step": state.global_step, "eval_loss": metrics["eval_loss"]})

    set_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    adapted = pipeline.fit(
        inputs=inputs, validation_inputs=windows, prediction_length=LENGTH, context_length=CONTEXT, min_past=CONTEXT,
        finetune_mode="lora", learning_rate=rate, num_steps=max_steps, batch_size=BATCH, output_dir=folder,
        callbacks=[Keep(), EarlyStoppingCallback(early_stopping_patience=PATIENCE)], remove_printer_callback=True,
        seed=seed, data_seed=seed, disable_tqdm=True, eval_on_start=True, save_steps=EVERY, eval_steps=EVERY)
    # fit() rend le modèle en mode apprentissage : une partie des neurones y est coupée au hasard à chaque appel.
    adapted.model.eval()
    best = min(history, key=lambda h: h["eval_loss"])
    trainable = sum(p.numel() for name, p in adapted.model.named_parameters() if "lora_" in name)
    return adapted, {
        "rate": rate, "seed": seed, "series": len(inputs), "windows": len(windows), "history": history, "best": best,
        "seconds": round(time.perf_counter() - started, 1), "parameters": trainable,
        "peak_mb": round(torch.cuda.max_memory_allocated() / 2**20) if torch.cuda.is_available() else None,
        "adapter": fingerprint(Path(folder) / "finetuned-ckpt")}


def fingerprint(folder):
    return {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in sorted(Path(folder).glob("adapter_*"))}


def load_adapted(folder, base, device):
    """Recharge un adaptateur enregistré sur les poids d'origine, contrôlés par le manifeste."""
    from chronos import Chronos2Pipeline

    config = json.loads((Path(folder) / "adapter_config.json").read_text(encoding="utf-8"))
    if Path(config["base_model_name_or_path"]).resolve() != Path(base).resolve():
        raise ValueError("L'adaptateur a été appris sur d'autres poids.")
    return Chronos2Pipeline.from_pretrained(str(folder), device_map=device)


def predict(pipeline, windows, horizons, batch=256):
    """{horizon: [Prediction, ...]} : une prévision par fenêtre, remise dans l'ordre et sans valeur négative."""
    import torch

    if not windows:
        return {h: [] for h in horizons}
    inputs = [torch.tensor(as_array(w)) for w in windows]
    outputs, _ = pipeline.predict_quantiles(inputs=inputs, prediction_length=max(horizons),
                                            quantile_levels=list(QUANTILES), batch_size=batch)
    table = {h: [] for h in horizons}
    for item in outputs:
        for horizon in horizons:
            raw = item[0, horizon - 1, :].tolist()
            if not all(map(math.isfinite, raw)):
                raise ValueError("Quantiles non finis.")
            low, mid, high = sorted(max(0.0, q) for q in raw)
            table[horizon].append(Prediction(mid, low, high))
    return table
