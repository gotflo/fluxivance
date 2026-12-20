"""Paquet de modèles LightGBM : écriture, contrôle des empreintes et prévision à partir d'un contexte du registre.

Un paquet est un répertoire immuable : un fichier texte LightGBM par quantile et un `manifest.json` qui donne la
taille et l'empreinte SHA-256 de chacun. La version du modèle, qui nomme aussi le répertoire, contient l'empreinte
du manifeste : une prévision inscrite au registre désigne donc exactement les modèles qui l'ont produite.

Le format texte de LightGBM ne contient pas de code exécutable, contrairement à un objet Python sérialisé. Chaque
fichier est relu et vérifié au moment de prévoir, puis relâché : rien ne reste en mémoire entre deux émissions.
Le service vérifie aussi le paquet entier avant d'émettre, pour qu'un fichier altéré l'arrête avant la première
prévision et non au milieu d'un passage.
"""
import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cached_property
from importlib.metadata import PackageNotFoundError, version as installed
from pathlib import Path

from ml.baselines.hospital import predict as reference
from packages.features.hospital import FEATURE_VERSION, as_utc, digest

FAMILY = "lightgbm"
FORMAT = 1
MANIFEST = "manifest.json"
VERSION = re.compile(r"lightgbm-\d{8}T\d{4}Z-[0-9a-f]{12}")
FILE = re.compile(r"[A-Za-z0-9_-]+\.txt")


class BundleError(ValueError):
    """Paquet absent, altéré ou incompatible. Le message est un code stable, repris dans les journaux."""


def _version(manifest):
    until = as_utc(datetime.fromisoformat(manifest["data_until"]))
    return f"{FAMILY}-{until:%Y%m%dT%H%MZ}-{digest(manifest)[:12]}"


def write(root, fitted, *, data_until, context, provenance):
    """Écrit un paquet complet puis le met en place d'un seul geste. `fitted` : {(site, mesure, horizon): modèle}."""
    from ml.classical.boosting import FEATURES, PARAMS, QUANTILES

    if not fitted:
        raise BundleError("empty_bundle")
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".partiel-", dir=root) as scratch:
        folder = Path(scratch) / "paquet"
        folder.mkdir()
        entries = []
        for (site, metric, horizon), model in sorted(fitted.items()):
            files = []
            for q, booster in zip(QUANTILES, model.boosters):
                body = booster.model_to_string().encode("utf-8")
                name = f"{site}_{metric}_{horizon}h_q{round(100 * q)}.txt"
                (folder / name).write_bytes(body)
                files.append({"name": name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()})
            entries.append({"site": site, "metric": metric, "horizon": horizon, "margin": model.margin,
                            "rounds": model.rounds, "train_rows": model.train_rows,
                            "validation": model.validation, "files": files})
        manifest = {
            "format": FORMAT, "family": FAMILY, "created_at": datetime.now(UTC).isoformat(),
            "data_until": as_utc(data_until).isoformat(), "feature_version": FEATURE_VERSION,
            "features": list(FEATURES), "quantiles": list(QUANTILES), "context_hours": context, "params": PARAMS,
            "packages": {name: installed(name) for name in ("lightgbm", "numpy")},
            "provenance": provenance, "models": entries,
        }
        version = _version(manifest)
        (folder / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8",
                                       newline="\n")
        # Un répertoire temporaire est privé ; le conteneur qui lit le paquet a un autre utilisateur.
        for path in (folder, *folder.iterdir()):
            os.chmod(path, 0o755 if path.is_dir() else 0o644)
        target = root / version
        folder.rename(target)
    return target


@dataclass(frozen=True)
class Bundle:
    path: Path
    version: str
    manifest: dict

    @cached_property
    def entries(self):
        return {(e["site"], e["metric"], e["horizon"]): e for e in self.manifest["models"]}

    @cached_property
    def data_until(self):
        return as_utc(datetime.fromisoformat(self.manifest["data_until"]))

    @property
    def configuration(self):
        """Fiche inscrite au registre des modèles. Le rôle « ombre » tient la version hors des écrans publics."""
        keys = ("created_at", "data_until", "feature_version", "context_hours", "params", "packages", "provenance")
        return {"role": "shadow", "manifest_sha256": digest(self.manifest),
                "horizons": sorted({e["horizon"] for e in self.manifest["models"]}),
                **{key: self.manifest[key] for key in keys}}

    def _read(self, entry):
        body = (self.path / entry["name"]).read_bytes()
        if len(body) != entry["bytes"] or hashlib.sha256(body).hexdigest() != entry["sha256"]:
            raise BundleError("model_hash_mismatch")
        return body

    def verify(self):
        """Contrôle l'empreinte de tous les fichiers de modèles."""
        for model in self.manifest["models"]:
            for entry in model["files"]:
                self._read(entry)

    def _booster(self, entry):
        import lightgbm

        return lightgbm.Booster(model_str=self._read(entry).decode("utf-8"))

    def compute(self, entry, window, origin_at):
        """Prévision calculée sur une fenêtre de contexte qui finit à l'origine."""
        from ml.classical.boosting import FittedHorizon, features

        model = FittedHorizon(tuple(self._booster(f) for f in entry["files"]), entry["margin"], 1, entry["rounds"],
                              entry["train_rows"], entry["validation"])
        return model.predict([features(window, entry["horizon"], origin_at)], [window[-1]])[0]

    def predict(self, snapshot, generated_at, horizon):
        """Prévision (q10, q50, q90) ou motif d'abstention, avec les mêmes refus que les modèles simples."""
        _, reason = reference(snapshot, generated_at, horizon, "persistence-v1")
        if reason:
            return None, reason
        if snapshot["version"] != self.manifest["feature_version"]:
            raise BundleError("feature_version_mismatch")
        if as_utc(datetime.fromisoformat(snapshot["cutoff_at"])) < self.data_until:
            raise BundleError("model_trained_after_cutoff")
        entry = self.entries.get((snapshot["site"], snapshot["metric"], horizon))
        if entry is None:
            return None, "model_not_trained"
        window = tuple(reversed(snapshot["hourly_lags"][:self.manifest["context_hours"]]))
        return self.compute(entry, window, datetime.fromisoformat(snapshot["origin_at"])), None


def load(path):
    """Ouvre un paquet après contrôle du manifeste, du nom du répertoire et de la version de LightGBM installée."""
    path = Path(path)
    try:
        manifest = json.loads((path / MANIFEST).read_text(encoding="utf-8"))
        known = manifest["format"] == FORMAT and manifest["family"] == FAMILY
        version = _version(manifest)
        names = [f["name"] for e in manifest["models"] for f in e["files"]]
        expected = manifest["packages"]["lightgbm"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise BundleError("manifest_unreadable") from exc
    if not known:
        raise BundleError("unknown_format")
    if path.name != version:
        raise BundleError("manifest_hash_mismatch")
    if not all(FILE.fullmatch(name) for name in names):
        raise BundleError("invalid_file_name")
    try:
        if installed("lightgbm") != expected:
            raise BundleError("lightgbm_version_mismatch")
    except PackageNotFoundError as exc:
        raise BundleError("lightgbm_missing") from exc
    return Bundle(path, version, manifest)


def latest(root):
    """Paquet appris sur les données les plus récentes. Un paquet altéré est signalé, jamais remplacé en silence."""
    try:
        names = sorted(p.name for p in Path(root).iterdir() if p.is_dir() and VERSION.fullmatch(p.name))
    except OSError:
        names = []
    if not names:
        raise BundleError("no_bundle")
    return load(Path(root) / names[-1])
