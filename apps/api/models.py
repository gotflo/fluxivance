from datetime import UTC
from typing import Annotated, Any, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field


T = TypeVar("T")
UTCInstant = Annotated[AwareDatetime, AfterValidator(lambda value: value.astimezone(UTC))]
Metric = Literal["patients_waiting", "patients_present", "occupancy_pct", "stretchers_functional",
                 "occupied", "over24h", "over48h", "stay_stretcher_h", "stay_ambulatory_h"]
UNITS = {"patients_waiting": "personnes", "patients_present": "personnes", "occupancy_pct": "%",
         "stretchers_functional": "civières", "occupied": "civières", "over24h": "personnes",
         "over48h": "personnes", "stay_stretcher_h": "h", "stay_ambulatory_h": "h"}


class Items(BaseModel, Generic[T]):
    items: list[T]


class Territory(BaseModel):
    id: str
    name: str
    timezone: str


class Site(BaseModel):
    id: str
    name: str
    lat: float
    lon: float


class Latest(BaseModel):
    site_id: str
    observed_at: UTCInstant
    known_at: UTCInstant
    age_min: float
    stale: bool
    values: dict[str, int | float | None]
    units: dict[str, str]
    source_id: str
    attribution: str
    quality_flags: list[str]
    revision: int
    raw_sha256: str


class Point(BaseModel):
    observed_at: UTCInstant
    known_at: UTCInstant
    value: int | float | None
    revision: int
    raw_sha256: str
    quality_flags: list[str]
    attribution: str


class History(Items[Point]):
    next_cursor: str | None
    metric: Metric
    unit: str
    site_id: str
    source_id: str


class Source(BaseModel):
    id: str
    enabled: bool
    qualification_status: str
    attribution: str
    url: str
    license_url: str
    checked_at: UTCInstant
    scope: str


class Health(BaseModel):
    status: Literal["ok", "stale", "no_data"]
    latest_collection_at: UTCInstant | None
    latest_observed_at: UTCInstant | None
    latest_job_status: str | None
    as_of: UTCInstant


class CollectionSlot(BaseModel):
    slot: UTCInstant
    runs: int
    new: int
    unchanged: int
    failed: int


class Collections(BaseModel):
    hours: int
    slot_minutes: int
    as_of: UTCInstant
    items: list[CollectionSlot]


class Coverage(BaseModel):
    site_id: str
    first_observed_at: UTCInstant | None
    last_observed_at: UTCInstant | None
    observations: int
    revisions: int
    hours_7d: int


ForecastMetric = Literal["patients_waiting", "patients_present", "occupancy_pct"]
EvaluationState = Literal["awaiting_target", "pending", "verified", "missing", "invalid", "conflict", "abstained"]


class LedgerState(BaseModel):
    """État explicite du registre : jamais de prévision inventée lorsque G1 n'est pas franchi."""
    status: Literal["awaiting_g1", "ok"] = "awaiting_g1"
    gate: Literal["G1"] | None = "G1"
    message: str = "La mise en service des prévisions attend la recette de la collecte hospitalière."


class Gate(LedgerState):
    items: list = Field(default_factory=list)


class ForecastBrief(BaseModel):
    """Ce qu'une liste affiche. Le reste, empreinte comprise, est dans la fiche de preuve."""
    id: UUID
    horizon_h: int
    model_version: str
    generated_at: UTCInstant
    target_at: UTCInstant
    point: float | None
    q10: float | None
    q90: float | None
    baseline: float | None
    status: Literal["experimental", "qualified", "abstained"]
    abstention_reason: str | None
    evaluation_status: EvaluationState
    role: Literal["reference", "shadow"]
    actual: float | None
    error: float | None
    abs_error: float | None
    covered: bool | None


class ForecastItem(ForecastBrief):
    run_id: UUID
    site_id: str
    metric: ForecastMetric
    origin_at: UTCInstant
    cutoff_at: UTCInstant
    lead_min: float
    risk: float | None
    sha256: str
    matched_at: UTCInstant | None
    evaluation_revision: int | None


class ForecastBriefList(LedgerState):
    items: list[ForecastBrief] = Field(default_factory=list)
    site_id: str
    unit: str | None = None


class ForecastList(ForecastBriefList):
    items: list[ForecastItem] = Field(default_factory=list)


class MetricRow(BaseModel):
    site_id: str
    metric: ForecastMetric
    horizon_h: int
    model_version: str
    role: Literal["reference", "shadow"]
    versions: int
    eligible: int
    verified: int
    pending: int
    missing: int
    invalid: int
    conflict: int
    abstained: int
    n: int
    match_rate: float | None
    mae: float | None
    rmse: float | None
    bias: float | None
    interval_n: int
    interval_coverage: float | None
    interval_mean_width: float | None
    baseline_n: int
    baseline_mae: float | None
    skill: float | None


class MetricList(LedgerState):
    items: list[MetricRow] = Field(default_factory=list)


class ProofInput(BaseModel):
    id: int
    observed_at: UTCInstant
    known_at: UTCInstant
    revision: int
    raw_sha256: str


class ProofEvaluation(BaseModel):
    revision: int
    evaluator_version: str
    status: str
    matched_at: UTCInstant
    actual: float | None
    error: float | None
    abs_error: float | None
    sq_error: float | None
    covered: bool | None
    delta_seconds: float | None
    reason: str | None
    sha256: str
    observation_id: int | None
    observed_at: UTCInstant | None
    known_at: UTCInstant | None
    observation_revision: int | None
    raw_sha256: str | None


class Proof(BaseModel):
    forecast: ForecastItem
    model: dict[str, Any]
    features: dict[str, Any]
    inputs: list[ProofInput]
    evaluations: list[ProofEvaluation]
    checks: dict[str, bool | None]
    attribution: str | None
    source_id: str
