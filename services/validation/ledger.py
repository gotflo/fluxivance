"""Rapprochement des émissions synthétiques selon les règles temporelles V6."""

from datetime import timedelta

from ml.evaluation.scores import summarize
from packages.features.hospital import as_utc, digest, observations, valid_value
from services.forecasting.ledger import require_fixture

VERSION = "nearest-published-1"
TOLERANCE = timedelta(minutes=10)
GRACE = timedelta(hours=24)


def seal(state, reason, observation_id, actual, delta, error, covered, version=VERSION):
    """Empreinte d'une évaluation."""
    return digest([version, state, reason, observation_id, actual, delta, error, covered])


def _match(db, source, site, metric, generated, target, as_of):
    nearby = observations(db, source, site, metric, target - TOLERANCE, min(as_of, target + TOLERANCE), as_of)
    nearby = [r for r in nearby if r.observed_at > generated and r.known_at > generated]
    delayed = as_of < target + GRACE
    if not nearby:
        return ("pending" if delayed else "missing"), None, "no_published_observation"
    distance = min(abs(r.observed_at - target) for r in nearby)
    nearest = [r for r in nearby if abs(r.observed_at - target) == distance]
    if len(nearest) != 1:
        return ("pending" if delayed else "conflict"), None, "equidistant_observations"
    row = nearest[0]
    if not valid_value(row.value, row.flags, metric):
        return ("pending" if delayed else "invalid"), None, "missing_or_invalid_value"
    key = (source, site, metric, row.observed_at)
    db.execute(
        """
        INSERT INTO observation_target (source_id,site_id,metric,observed_at,target_at)
        VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING
    """,
        (*key, target),
    )
    assigned = db.execute(
        """
        SELECT target_at FROM observation_target WHERE source_id=%s AND site_id=%s AND metric=%s AND observed_at=%s
    """,
        key,
    ).fetchone()[0]
    if as_utc(assigned) != target:
        return ("pending" if delayed else "conflict"), None, "assigned_to_other_target"
    return "verified", row, None


def reconcile(db, forecast_id, as_of, production=False):
    as_of = as_utc(as_of)
    with db.transaction():
        require_fixture(db, production)
        forecast = db.execute(
            """
            SELECT source_id,site_id,metric,generated_at,target_at,point,q10,q90,status FROM forecast WHERE id=%s
        """,
            (forecast_id,),
        ).fetchone()
        if not forecast:
            raise ValueError("Prévision inconnue.")
        source, site, metric, generated, target, point, lower, upper, status = forecast
        generated, target = as_utc(generated), as_utc(target)
        if as_of < target or status == "abstained":
            raise ValueError("Le rapprochement exige une prévision émise et échue.")
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (digest([source, site, metric]),))
        latest = db.execute(
            """
            SELECT id,revision,matched_at,sha256 FROM evaluation WHERE forecast_id=%s ORDER BY revision DESC LIMIT 1
        """,
            (forecast_id,),
        ).fetchone()
        if latest and as_of < as_utc(latest[2]):
            raise ValueError("Le rapprochement ne peut pas antidater une révision.")
        state, matched, reason = _match(db, source, site, metric, generated, target, as_of)
        observation_id = matched.id if matched else None
        actual = matched.value if matched else None
        delta = (matched.observed_at - target).total_seconds() if matched else None
        error = point - actual if matched else None
        covered = lower <= actual <= upper if matched and lower is not None else None
        signature = seal(state, reason, observation_id, actual, delta, error, covered)
        if latest and latest[3] == signature:
            return latest[0]
        return db.execute(
            """
            INSERT INTO evaluation (forecast_id,revision,evaluator_version,status,observation_id,matched_at,
                actual,error,delta_seconds,covered,reason,sha256) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            RETURNING id
        """,
            (
                forecast_id,
                latest[1] + 1 if latest else 1,
                VERSION,
                state,
                observation_id,
                as_of,
                actual,
                error,
                delta,
                covered,
                reason,
                signature,
            ),
        ).fetchone()[0]


def scores(db, *, source, site, metric, horizon, model, as_of):
    as_of = as_utc(as_of)
    rows = db.execute(
        """
        SELECT f.status,e.status,f.point,e.actual,f.q10,f.q90 FROM forecast f
        LEFT JOIN LATERAL (
            SELECT status,actual FROM evaluation WHERE forecast_id=f.id AND matched_at<=%s
            ORDER BY revision DESC LIMIT 1
        ) e ON true
        WHERE f.source_id=%s AND f.site_id=%s AND f.metric=%s AND f.horizon_h=%s AND f.model_version=%s
          AND f.target_at<=%s
    """,
        (as_of, source, site, metric, horizon, model, as_of),
    )
    return summarize(rows)
