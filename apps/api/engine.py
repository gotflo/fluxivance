"""État du moteur : boucle de collecte, archive, registre prospectif, modèles et agent.

Lecture seule. Chaque valeur provient de la base, du registre des sources ou des manifestes du dépôt ;
rien n'est estimé. Un modèle dont les poids ne sont pas installés est déclaré comme tel.
"""
import json
import os
import re
from datetime import timedelta
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ml.baselines.hospital import CURRENT as BASELINES
from services.agent.assistant import DEADLINE_S, MAX_CALLS
from services.agent.qwen import MODEL as AGENT_MODEL, configured_port
from services.agent.routes import CONCURRENCY
from services.agent.tools import HANDLERS as AGENT_TOOLS

from . import ledger
from .db import SOURCE, connection
from .models import UTCInstant

ROOT = Path(__file__).resolve().parents[2]
CHECKPOINTS = ROOT / "ml/deep/checkpoints.json"
CLASSICAL = ROOT / "ml/classical/requirements.txt"
CADENCE_MIN = 15
G1_HOURS = 168
HORIZONS_H = [1, 3, 6]
CONTEXTS_H = [24, 72, 168]

router = APIRouter(tags=["moteur"])
Db = Annotated[object, Depends(connection)]

BASELINE_TEXT = {
    "persistence-v1": ("Dernier chiffre répété", "Reprend le dernier chiffre connu."),
    "daily-naive-v2": ("Même heure, la veille", "Reprend le chiffre d'il y a 24 heures."),
    "weekly-naive-v2": ("Même heure, une semaine avant", "Reprend le chiffre d'il y a sept jours."),
}
DEEP_TEXT = {
    "chronos2": ("Chronos-2", "Réseau de neurones d'Amazon pour les séries dans le temps, utilisé tel quel."),
    "timesfm25": ("TimesFM 2.5", "Réseau de neurones de Google pour les séries dans le temps, utilisé tel quel."),
}


class Collector(BaseModel):
    status: Literal["ok", "late", "failing", "no_data"]
    cadence_min: int
    last_run_at: UTCInstant | None
    last_status: str | None
    next_expected_at: UTCInstant | None
    runs_24h: int
    failed_24h: int


class Archive(BaseModel):
    sites: int
    observations: int
    raw_snapshots: int
    first_observed_at: UTCInstant | None
    last_observed_at: UTCInstant | None
    min_hours_7d: int
    g1_target_hours: int


class Forecasting(BaseModel):
    ledger: Literal["awaiting_g1", "open"]
    enabled: bool
    forecasts: int | None
    evaluations: int | None
    horizons_h: list[int]
    contexts_h: list[int]


class Agent(BaseModel):
    model: str
    planner: Literal["deterministic", "local_model"]
    tools: list[str]
    max_tool_calls: int
    deadline_s: int
    concurrency: int
    write_tools: int


class EngineModel(BaseModel):
    id: str
    name: str
    family: Literal["baseline", "classical", "deep"]
    method: str
    role: str
    state: Literal["ready", "awaiting_g1", "weights_absent", "weights_present", "set_aside"]
    repository: str | None = None
    revision: str | None = None
    license: str | None = None
    package: str | None = None
    weights_bytes: int | None = None


class Hardware(BaseModel):
    audited_at: UTCInstant | None
    gpu: str | None
    vram_mib: int | None
    cuda_test: str | None


class Engine(BaseModel):
    as_of: UTCInstant
    collector: Collector
    archive: Archive
    forecasting: Forecasting
    agent: Agent
    models: list[EngineModel]
    hardware: Hardware | None


def _checkpoint_state(key, spec):
    """Présence des poids par taille seulement : l'empreinte complète est vérifiée au chargement."""
    root = Path(os.getenv("FLUXIVANCE_CHECKPOINT_ROOT", str(ROOT / "models"))) / key
    weights = root / "model.safetensors"
    try:
        return "weights_present" if weights.stat().st_size == spec["weights_bytes"] else "weights_absent"
    except OSError:
        return "weights_absent"


def _lightgbm(gate_open, registered):
    """État lu au registre : le service de prévision y inscrit le paquet qu'il a chargé."""
    try:
        pinned = re.search(r"^lightgbm==(\S+)", CLASSICAL.read_text(encoding="utf-8"), re.M)
    except OSError:
        pinned = None
    return {"id": "lightgbm", "name": "LightGBM", "family": "classical",
            "method": "Arbres de décision entraînés sur les dernières heures et le calendrier.",
            "role": "en ombre : mesuré, non affiché", "license": "MIT",
            "state": "awaiting_g1" if not gate_open else "ready" if "lightgbm" in registered else "weights_absent",
            "package": f"lightgbm {pinned[1]}" if pinned else None}


def _models(gate_open, registered=()):
    items = []
    for key in BASELINES:
        name, method = BASELINE_TEXT.get(key, (key, ""))
        items.append({"id": key, "name": name, "family": "baseline", "method": method, "role": "référence",
                      "state": "ready" if gate_open else "awaiting_g1"})
    items.append(_lightgbm(gate_open, registered))
    try:
        specs = json.loads(CHECKPOINTS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        specs = {}
    for key, spec in specs.items():
        name, method = DEEP_TEXT.get(key, (key, ""))
        items.append({"id": key, "name": name, "family": "deep", "method": method,
                      "role": "challenger" if key == "chronos2" else "challenger secondaire",
                      "state": _checkpoint_state(key, spec), "repository": spec.get("repository"),
                      "revision": spec.get("revision"), "license": spec.get("license"),
                      "package": f"{spec.get('package')} {spec.get('package_version')}",
                      "weights_bytes": spec.get("weights_bytes")})
    # Essayé le 29 décembre 2026 (reports/backtest) : trop peu de gain sur LightGBM pour le garder.
    items.append({"id": "chronos2-lora", "name": "Chronos-2 adapté", "family": "deep",
                  "method": "Le même, adapté aux chiffres du Québec (méthode LoRA).",
                  "role": "conditionnel", "state": "set_aside"})
    return items


def _hardware():
    """Dernier audit matériel archivé dans le dépôt, s'il existe (absent des images de production)."""
    path = Path(os.getenv("FLUXIVANCE_HARDWARE_AUDIT",
                          str(ROOT / "reports/data_audit/revue_s1_20261203/environnement.json")))
    cuda = path.with_name("cuda.json")
    try:
        audit = json.loads(path.read_text(encoding="utf-8"))
        lines = audit["gpu"]["stdout"].strip().splitlines()
    except (OSError, ValueError, KeyError, AttributeError):
        return None
    if len(lines) < 2:
        return None
    fields = [part.strip() for part in lines[1].split(",")]
    try:
        vram = int(fields[2].split()[0])
    except (IndexError, ValueError):
        vram = None
    try:
        check = json.loads(cuda.read_text(encoding="utf-8"))
        cuda_test, audited_at = check.get("status"), check.get("finished_at")
    except (OSError, ValueError):
        cuda_test, audited_at = None, None
    return {"audited_at": audited_at, "gpu": fields[0] or None, "vram_mib": vram, "cuda_test": cuda_test}


@router.get("/engine", response_model=Engine)
def engine(db: Db):
    row = db.execute("""
        SELECT transaction_timestamp() AS as_of,
               (SELECT count(*) FROM site WHERE source_id=%(s)s) AS sites,
               (SELECT count(*) FROM ed_observation WHERE source_id=%(s)s) AS observations,
               (SELECT count(*) FROM raw_snapshot WHERE source_id=%(s)s) AS raw_snapshots,
               (SELECT min(observed_at) FROM ed_observation WHERE source_id=%(s)s) AS first_observed_at,
               (SELECT max(observed_at) FROM ed_observation WHERE source_id=%(s)s) AS last_observed_at,
               (SELECT coalesce(min(h), 0) FROM (
                    SELECT s.id, count(DISTINCT date_trunc('hour', o.observed_at)) AS h
                    FROM site s LEFT JOIN ed_observation o ON o.source_id=s.source_id AND o.site_id=s.id
                         AND o.observed_at > now() - interval '7 days'
                    WHERE s.source_id=%(s)s GROUP BY s.id) per_site) AS min_hours_7d,
               (SELECT count(*) FROM job_run WHERE source_id=%(s)s AND started_at > now() - interval '24 hours'
                       AND status <> 'running') AS runs_24h,
               (SELECT count(*) FROM job_run WHERE source_id=%(s)s AND started_at > now() - interval '24 hours'
                       AND status NOT IN ('ok','stale','running')) AS failed_24h""", {"s": SOURCE}).fetchone()
    last = db.execute("""SELECT finished_at, status FROM job_run WHERE source_id=%s AND finished_at IS NOT NULL
                         ORDER BY finished_at DESC, id DESC LIMIT 1""", (SOURCE,)).fetchone()
    as_of = row["as_of"]
    if last is None:
        collector = {"status": "no_data", "last_run_at": None, "last_status": None, "next_expected_at": None}
    else:
        expected = last["finished_at"] + timedelta(minutes=CADENCE_MIN)
        late = as_of - last["finished_at"] > timedelta(minutes=2 * CADENCE_MIN + 5)
        status = "failing" if last["status"] not in ("ok", "stale") else "late" if late else "ok"
        collector = {"status": status, "last_run_at": last["finished_at"], "last_status": last["status"],
                     "next_expected_at": expected}
    collector.update(cadence_min=CADENCE_MIN, runs_24h=row["runs_24h"], failed_24h=row["failed_24h"])

    is_open = ledger.ledger_ready(db)
    forecasts = evaluations = None
    if is_open:
        # Une abstention n'est pas une prévision ; une échéance ne compte que si sa dernière vérification a abouti.
        counts = db.execute("""SELECT (SELECT count(*) FROM forecast WHERE status<>'abstained') AS f,
                                      (SELECT count(*) FROM (SELECT DISTINCT ON (forecast_id) status FROM evaluation
                                                              ORDER BY forecast_id,revision DESC) v
                                       WHERE v.status='verified') AS e""").fetchone()
        forecasts, evaluations = counts["f"], counts["e"]
    enabled = ledger.forecasting_enabled()

    return {
        "as_of": as_of,
        "collector": collector,
        "archive": {"sites": row["sites"], "observations": row["observations"], "raw_snapshots": row["raw_snapshots"],
                    "first_observed_at": row["first_observed_at"], "last_observed_at": row["last_observed_at"],
                    "min_hours_7d": row["min_hours_7d"], "g1_target_hours": G1_HOURS},
        "forecasting": {"ledger": "open" if is_open else "awaiting_g1", "enabled": enabled,
                        "forecasts": forecasts, "evaluations": evaluations,
                        "horizons_h": HORIZONS_H, "contexts_h": CONTEXTS_H},
        "agent": {"model": AGENT_MODEL, "planner": "local_model" if configured_port() else "deterministic",
                  "tools": sorted(AGENT_TOOLS), "max_tool_calls": MAX_CALLS, "deadline_s": DEADLINE_S,
                  "concurrency": CONCURRENCY, "write_tools": 0},
        "models": _models(is_open, ledger.shadow_families(db) if is_open else ()),
        "hardware": _hardware(),
    }
