"""Contrat local des challengers univariés. Aucun import ML au démarrage du collecteur."""

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from importlib.metadata import version
from pathlib import Path

from ml.baselines.hospital import HORIZONS
from packages.features.hospital import FEATURE_VERSION, as_utc, digest

UNITS = {"patients_waiting": "patients", "patients_present": "patients", "occupancy_pct": "%"}
CHECKPOINTS = Path(__file__).with_name("checkpoints.json")


@dataclass(frozen=True)
class Window:
    values: tuple
    unit: str
    horizon: int
    target_at: datetime
    feature_sha256: str

    @property
    def observed_mask(self):
        return tuple(value is not None for value in self.values)


def prepare_window(snapshot, *, context_hours, horizon, generated_at):
    if context_hours not in (24, 72, 168) or horizon not in HORIZONS:
        raise ValueError("Contexte ou horizon hors du protocole V6.")
    if snapshot["version"] != FEATURE_VERSION or snapshot["metric"] not in UNITS:
        raise ValueError("Version de features ou unité inconnue.")
    origin, cutoff, known = (
        as_utc(datetime.fromisoformat(snapshot[key])) for key in ("origin_at", "cutoff_at", "latest_known_at")
    )
    generated = as_utc(generated_at)
    target = origin + timedelta(hours=horizon)
    if not origin <= known <= cutoff <= generated < target or not snapshot["source_revision_ids"]:
        raise ValueError("Chronologie ou provenance inadmissible pour une émission.")
    if snapshot["current_stale"] or generated - origin > timedelta(minutes=120):
        raise ValueError("Dernier relevé périmé.")
    values = tuple(reversed(snapshot["hourly_lags"][:context_hours]))
    if len(values) != context_hours or values[-1] is None:
        raise ValueError("Contexte tronqué ou dernière mesure absente.")
    if any(
        value is not None
        and (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0
        )
        for value in values
    ):
        raise ValueError("Valeur historique invalide.")
    return Window(values, UNITS[snapshot["metric"]], horizon, target, digest(snapshot))


def check_files(root, spec):
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Répertoire de checkpoint local obligatoire.")
    # Les chargeurs de Transformers peuvent aussi chercher un adaptateur ou un index de shards.
    permitted = {"config.json", "model.safetensors", "README.md", ".gitattributes", "LICENSE", "LICENSE.txt"}
    if any(item.name not in permitted for item in root.iterdir()):
        raise ValueError("Le répertoire contient des fichiers étrangers au checkpoint épinglé.")
    weights = root / "model.safetensors"
    if weights.stat().st_size != spec["weights_bytes"]:
        raise ValueError("La taille locale des poids diffère du manifeste.")
    for path, expected in ((root / "config.json", spec["config_sha256"]), (weights, spec["weights_sha256"])):
        with path.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != expected:
                raise ValueError(f"Empreinte SHA-256 différente pour {path.name}.")
    return root


@dataclass
class Challenger:
    key: str
    model: object
    revision: str

    @classmethod
    def load(cls, key, checkpoint_dir, device="cpu"):
        spec = json.loads(CHECKPOINTS.read_text(encoding="utf-8"))[key]
        root = check_files(checkpoint_dir, spec)
        if version(spec["package"]) != spec["package_version"]:
            raise ValueError("Le client installé diffère de la version vérifiée dans le manifeste.")
        if key == "chronos2":
            from chronos import Chronos2Pipeline

            model = Chronos2Pipeline.from_pretrained(
                str(root), local_files_only=True, trust_remote_code=False, use_safetensors=True, device_map=device
            )
        else:
            import timesfm

            model = timesfm.TimesFM_2p5_200M_torch(torch_compile=False)
            model.load_checkpoint(str(root / "model.safetensors"), torch_compile=False)
            model.compile(
                timesfm.ForecastConfig(
                    max_context=168,
                    max_horizon=24,
                    # Avec la valeur par défaut (1), TimesFM traite les fenêtres une à une : 128 ms chacune sur la
                    # RTX 4060 contre quelques millisecondes par lot de 32. Les séries restent indépendantes.
                    per_core_batch_size=32,
                    normalize_inputs=True,
                    use_continuous_quantile_head=True,
                    fix_quantile_crossing=True,
                )
            )
        return cls(key, model, spec["revision"])

    def quantiles(self, windows, horizon):
        """q10, q50 et q90 à l'horizon pour chaque fenêtre horaire (None = heure manquante).

        Une fenêtre sans réponse admissible reçoit None : c'est une abstention, jamais une valeur de remplacement.
        Les sorties négatives sont ramenées à zéro, les cibles étant non négatives.
        """
        if self.key == "chronos2":
            import torch

            inputs = [
                torch.tensor([float("nan") if v is None else v for v in values], dtype=torch.float32)
                for values in windows
            ]
            batch, _ = self.model.predict_quantiles(
                inputs=inputs, prediction_length=horizon, quantile_levels=[0.1, 0.5, 0.9]
            )
            if len(batch) != len(windows) or any(tuple(item.shape) != (1, horizon, 3) for item in batch):
                raise ValueError("Sortie Chronos-2 de dimensions inattendues.")
            raw = [item[0, -1, :].tolist() for item in batch]
        elif self.key == "timesfm25":
            # La méthode publique forecast() interpole les NaN internes. Une fenêtre trouée entraîne une abstention.
            complete = [i for i, values in enumerate(windows) if all(v is not None for v in values)]
            raw = [None] * len(windows)
            if complete:
                import numpy as np

                _, batch = self.model.forecast(
                    horizon=horizon, inputs=[np.asarray(windows[i], dtype=np.float32) for i in complete]
                )
                if tuple(batch.shape) != (len(complete), horizon, 10):
                    raise ValueError("Sortie TimesFM 2.5 de dimensions inattendues.")
                # Le canal zéro est réservé par TimesFM, puis suivent les neuf déciles de 0,1 à 0,9.
                for position, i in enumerate(complete):
                    row = batch[position, -1, :].tolist()
                    raw[i] = [row[1], row[5], row[9]]
        else:
            raise ValueError("Challenger inconnu.")
        results = []
        for quantiles in raw:
            if quantiles is None:
                results.append(None)
                continue
            if not all(math.isfinite(q) for q in quantiles) or not quantiles[0] <= quantiles[1] <= quantiles[2]:
                raise ValueError("Quantiles non finis ou désordonnés.")
            results.append(tuple(max(0.0, q) for q in quantiles))
        return results

    def forecast(self, snapshot, *, context_hours, horizon, generated_at):
        window = prepare_window(
            snapshot, context_hours=context_hours, horizon=horizon, generated_at=generated_at
        )
        (quantiles,) = self.quantiles([window.values], horizon)
        if quantiles is None:
            raise ValueError("TimesFM 2.5 exige ici une fenêtre complète pour éviter l'interpolation.")
        q10, q50, q90 = quantiles
        return {
            "model": self.key,
            "checkpoint_revision": self.revision,
            "feature_sha256": window.feature_sha256,
            "target_at": window.target_at.isoformat(),
            "unit": window.unit,
            "q10": q10,
            "q50": q50,
            "q90": q90,
            "point": q50,
            "risk": None,
        }
