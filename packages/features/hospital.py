"""Construction déterministe du contexte hospitalier au cutoff."""

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from psycopg import sql

METRICS = {"patients_waiting", "patients_present", "occupancy_pct"}
FEATURE_VERSION = "hospital-asof-1"


def as_utc(value):
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Un instant avec fuseau est obligatoire.")
    return value.astimezone(UTC)


def digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def valid_value(value, flags, metric):
    if value is None or not math.isfinite(value) or value < 0:
        return False
    excluded = (
        {"zero_denominator", "occupancy_mismatch"}
        if metric == "occupancy_pct"
        else {"waiting_exceeds_present"}
    )
    return not excluded.intersection(flags)


@dataclass(frozen=True)
class Observation:
    id: int
    observed_at: datetime
    known_at: datetime
    revision: int
    value: int | float | None
    flags: list[str]
    stale: bool


def observations(db, source, site, metric, start, end, known_until):
    if metric not in METRICS:
        raise ValueError("Indicateur hospitalier inconnu.")
    query = sql.SQL("""
        SELECT DISTINCT ON (o.observed_at) o.id, o.observed_at, o.known_at, o.revision,
               o.{metric}, o.quality_flags, r.stale_at_fetch OR r.provider_stale
        FROM ed_observation o JOIN raw_snapshot r ON r.id=o.raw_id
        WHERE o.source_id=%s AND o.site_id=%s AND o.observed_at BETWEEN %s AND %s
          AND o.observed_at <= o.known_at AND o.known_at <= %s
        ORDER BY o.observed_at, o.revision DESC
    """).format(metric=sql.Identifier(metric))
    rows = db.execute(query, (source, site, start, end, known_until))
    return [Observation(row[0], as_utc(row[1]), as_utc(row[2]), *row[3:]) for row in rows]


def build(db, source, site, metric, cutoff):
    cutoff = as_utc(cutoff)
    origin = db.execute(
        """
        SELECT max(observed_at) FROM ed_observation
        WHERE source_id=%s AND site_id=%s AND observed_at <= %s AND observed_at <= known_at AND known_at <= %s
    """,
        (source, site, cutoff, cutoff),
    ).fetchone()[0]
    if origin is None:
        return None
    origin = as_utc(origin)
    return assemble(source, site, metric, origin, cutoff,
                    observations(db, source, site, metric, origin - timedelta(hours=168), origin, cutoff))


def assemble(source, site, metric, origin, cutoff, history):
    """Contexte calculé sur des relevés déjà choisis, un par lot, du plus ancien à l'origine."""
    by_time = {row.observed_at: row for row in history}
    hourly = []
    for lag in range(169):
        row = by_time.get(origin - timedelta(hours=lag))
        value = row.value if row and valid_value(row.value, row.flags, metric) and not row.stale else None
        hourly.append(value)
    windows = {}
    for width in (3, 6, 24):
        values = hourly[:width]
        windows[str(width)] = sum(values) / width if all(v is not None for v in values) else None
    current = by_time[origin]
    return {
        "version": FEATURE_VERSION,
        "source": source,
        "site": site,
        "metric": metric,
        "origin_at": origin.isoformat(),
        "cutoff_at": cutoff.isoformat(),
        "latest_known_at": max(as_utc(r.known_at) for r in history).isoformat(),
        "source_revision_ids": [r.id for r in history],
        "hourly_lags": hourly,
        "rolling_means": windows,
        "delta_1h": None if None in hourly[:2] else hourly[0] - hourly[1],
        "current_stale": current.stale,
    }
