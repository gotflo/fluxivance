"""Lectures du registre de prévision et de validation (migration 0004), en lecture seule.

Depuis l'ADR 0005, les tables du registre existent dans la base réelle avant la décision G1
(migration 0005, qui suppose 0004). L'existence des tables ne vaut donc pas ouverture : tant
que la porte `forecasting` du registre des sources est fermée et qu'aucune émission n'a été
inscrite, ou si les tables sont absentes ou illisibles pour le rôle de lecture, l'API répond
par un état explicite « awaiting_g1 » au lieu d'inventer des prévisions.
"""
import json
import math
import os
from datetime import UTC
from pathlib import Path

from fastapi import HTTPException
from psycopg import sql

from packages.features.hospital import as_utc, digest

from .db import ROOT, SOURCE

LEDGER_TABLES = ("model_registry", "feature_snapshot", "forecast", "observation_target", "evaluation")
# Un modèle en ombre est mesuré comme les autres, mais ses prévisions ne sont pas présentées comme celles du service.
_SHADOW = "coalesce(m.configuration->>'role','') = 'shadow'"
_ROLE = f"CASE WHEN {_SHADOW} THEN 'shadow' ELSE 'reference' END"
FORECAST_METRICS = ("patients_waiting", "patients_present", "occupancy_pct")
GATE_MESSAGE = ("La mise en service des prévisions attend la recette G1 de la collecte hospitalière : "
                "aucune prévision n'a encore été émise.")

# Statut d'une émission vu depuis le registre, au moment de la lecture.
_EVALUATION_STATE = """CASE WHEN f.status='abstained' THEN 'abstained'
                            WHEN e.status IS NOT NULL THEN e.status
                            WHEN f.target_at > now() THEN 'awaiting_target'
                            ELSE 'pending' END"""
_LATEST_EVALUATION = """LEFT JOIN LATERAL (
        SELECT status,actual,error,abs_error,sq_error,covered,matched_at,revision,delta_seconds,observation_id
        FROM evaluation WHERE forecast_id=f.id ORDER BY revision DESC LIMIT 1) e ON true"""


def forecasting_enabled() -> bool:
    """Même règle que le worker prospectif : porte ouverte et fichier de la décision G1 présent."""
    try:
        path = Path(os.getenv("FLUXIVANCE_REGISTRY", str(ROOT / "config/sources.yaml")))
        settings = json.loads(path.read_bytes()).get("forecasting") or {}
        decision = settings.get("g1_decision")
        return settings.get("enabled") is True and isinstance(decision, str) and (ROOT / decision).is_file()
    except (OSError, ValueError, AttributeError):
        return False


def _first(row):
    return bool(row["ok"] if isinstance(row, dict) else row[0])


def ledger_ready(db) -> bool:
    """Registre lisible et en service : porte ouverte, ou au moins une émission déjà inscrite.

    Une émission inscrite reste consultable même si la porte est refermée ensuite : le registre
    est en ajout seulement et ses pièces ne disparaissent pas.
    """
    readable = _first(db.execute("""SELECT coalesce(bool_and(to_regclass(t) IS NOT NULL
                                 AND has_table_privilege(to_regclass(t), 'SELECT')), false) AS ok
                        FROM unnest(%s::text[]) AS t""", (list(LEDGER_TABLES),)).fetchone())
    if not readable:
        return False
    return forecasting_enabled() or _first(db.execute("SELECT EXISTS (SELECT 1 FROM forecast) AS ok").fetchone())


def gate(items=None):
    return {"status": "awaiting_g1", "gate": "G1", "message": GATE_MESSAGE, "items": items or []}


def opened(items, **extra):
    return {"status": "ok", "gate": None, "message": "Registre prospectif consulté.", "items": items, **extra}


def _filters(conditions, params, **values):
    for column, value in values.items():
        if value is not None:
            conditions.append(sql.SQL("{} = %s").format(sql.Identifier("f", column)))
            params.append(value)


def _model_filter(conditions, params, model):
    """Version exacte, ou nom de famille d'un modèle en ombre : ses versions changent à chaque réapprentissage."""
    if model is not None:
        conditions.append(sql.SQL("(f.model_version = %s OR (m.family = %s AND " + _SHADOW + "))"))
        params += [model, model]


def list_forecasts(db, site_id, *, metric=None, horizon=None, model=None, start=None, end=None, limit=200,
                   due_only=False):
    """Prévisions d'un site. Un modèle en ombre n'apparaît que demandé par son nom, et une fois l'échéance passée."""
    conditions = [sql.SQL("f.source_id = %s"), sql.SQL("f.site_id = %s")]
    params = [SOURCE, site_id]
    conditions.append(sql.SQL("NOT " + _SHADOW if model is None else f"(NOT {_SHADOW} OR f.target_at <= now())"))
    _filters(conditions, params, metric=metric, horizon_h=horizon)
    _model_filter(conditions, params, model)
    for stamp, clause in ((start, "f.target_at >= %s"), (end, "f.target_at < %s")):
        if stamp is not None:
            conditions.append(sql.SQL(clause))
            params.append(stamp)
    if due_only:
        conditions.append(sql.SQL("f.target_at <= now()"))
    query = sql.SQL("""
        SELECT f.id,f.run_id,f.site_id,f.metric,f.horizon_h,f.model_version,f.origin_at,f.cutoff_at,
               f.generated_at,f.target_at,f.lead_min,f.point,f.q10,f.q90,f.risk,f.baseline,
               f.status,f.abstention_reason,f.sha256,{state} AS evaluation_status,{role} AS role,
               e.actual,e.error,e.abs_error,e.covered,e.matched_at,e.revision AS evaluation_revision
        FROM forecast f JOIN model_registry m ON m.version=f.model_version {latest}
        WHERE {where}
        ORDER BY f.target_at DESC,f.horizon_h,f.metric,f.model_version LIMIT %s""").format(
        state=sql.SQL(_EVALUATION_STATE), role=sql.SQL(_ROLE), latest=sql.SQL(_LATEST_EVALUATION),
        where=sql.SQL(" AND ").join(conditions))
    return db.execute(query, (*params, limit)).fetchall()


def _reader_attribution(db, observation_ids):
    row = db.execute("""SELECT coalesce(c.registry_entry->>'attribution',s.attribution) AS attribution
                        FROM ed_observation o JOIN raw_snapshot r ON r.id=o.raw_id JOIN source s ON s.id=o.source_id
                        LEFT JOIN source_contract c ON c.sha256=r.contract_sha256
                        WHERE o.id = ANY(%s) ORDER BY o.observed_at DESC LIMIT 1""",
                     (list(observation_ids),)).fetchone()
    return row["attribution"] if row else None


def get_proof(db, forecast_id):
    forecast = db.execute(f"""
        SELECT f.id,f.run_id,f.source_id,f.site_id,f.metric,f.horizon_h,f.model_version,f.origin_at,f.cutoff_at,
               f.generated_at,f.target_at,f.lead_min,f.point,f.q10,f.q90,f.risk,f.baseline,f.status,
               f.abstention_reason,f.sha256,{_EVALUATION_STATE} AS evaluation_status,{_ROLE} AS role,
               m.family,m.configuration,m.created_at AS model_created_at,
               s.id AS feature_id,s.feature_version,s.feature_values,s.source_revision_ids,
               s.sha256 AS feature_sha256,s.latest_known_at,
               e.actual,e.error,e.abs_error,e.covered,e.matched_at,e.revision AS evaluation_revision
        FROM forecast f JOIN model_registry m ON m.version=f.model_version
        JOIN feature_snapshot s ON s.id=f.feature_id {_LATEST_EVALUATION}
        WHERE f.id=%s""", (forecast_id,)).fetchone()
    if not forecast:
        raise HTTPException(404, detail={"status": "unknown_forecast",
                                         "message": "Aucune prévision émise ne correspond à cet identifiant."})
    inputs = db.execute("""SELECT o.id,o.observed_at,o.known_at,o.revision,r.sha256 AS raw_sha256
                           FROM ed_observation o JOIN raw_snapshot r ON r.id=o.raw_id
                           WHERE o.id = ANY(%s) ORDER BY o.observed_at DESC""",
                        (forecast["source_revision_ids"],)).fetchall()
    evaluations = db.execute("""
        SELECT e.revision,e.evaluator_version,e.status,e.matched_at,e.actual,e.error,e.abs_error,e.sq_error,
               e.covered,e.delta_seconds,e.reason,e.sha256,e.observation_id,o.observed_at,o.known_at,
               o.revision AS observation_revision,r.sha256 AS raw_sha256
        FROM evaluation e LEFT JOIN ed_observation o ON o.id=e.observation_id
        LEFT JOIN raw_snapshot r ON r.id=o.raw_id
        WHERE e.forecast_id=%s ORDER BY e.revision""", (forecast_id,)).fetchall()
    verified = next((e for e in reversed(evaluations) if e["status"] == "verified"), None)
    latest = evaluations[-1] if evaluations else None
    # Comparaisons en UTC : deux instants du même fuseau local sont comparés « à l'horloge » par Python,
    # sans tenir compte de `fold`, ce qui inverse l'ordre lors du retour à l'heure normale.
    origin, cutoff, generated, target = (as_utc(forecast[k]) for k in ("origin_at", "cutoff_at", "generated_at",
                                                                         "target_at"))
    checks = {
        "cutoff_before_generation": origin <= cutoff <= generated,
        "generated_before_target": generated < target,
        "inputs_known_at_cutoff": bool(inputs) and all(as_utc(i["known_at"]) <= cutoff for i in inputs),
        "feature_hash_matches": digest(forecast["feature_values"]) == forecast["feature_sha256"],
        "observation_published_after_generation": None,
        "error_recomputed": None,
        "interval_recomputed": None,
    }
    if verified and latest is verified:
        checks["observation_published_after_generation"] = as_utc(verified["known_at"]) > generated
        checks["error_recomputed"] = math.isclose(forecast["point"] - verified["actual"], verified["error"],
                                                  abs_tol=1e-9)
        if forecast["q10"] is not None:
            checks["interval_recomputed"] = (forecast["q10"] <= verified["actual"] <= forecast["q90"]) \
                == bool(verified["covered"])
    proof = {key: forecast[key] for key in (
        "id", "run_id", "site_id", "metric", "horizon_h", "model_version", "origin_at", "cutoff_at", "generated_at",
        "target_at", "lead_min", "point", "q10", "q90", "risk", "baseline", "status", "abstention_reason", "sha256",
        "evaluation_status", "role", "actual", "error", "abs_error", "covered", "matched_at", "evaluation_revision")}
    return {
        "forecast": proof,
        # Dictionnaires libres : instants convertis ici en UTC (« Z »), comme les champs typés.
        "model": {"version": forecast["model_version"], "family": forecast["family"],
                  "configuration": forecast["configuration"], "created_at": iso(forecast["model_created_at"])},
        "features": {"id": forecast["feature_id"], "version": forecast["feature_version"],
                     "sha256": forecast["feature_sha256"], "latest_known_at": iso(forecast["latest_known_at"]),
                     "values": forecast["feature_values"]},
        "inputs": inputs,
        "evaluations": evaluations,
        "checks": checks,
        "attribution": _reader_attribution(db, forecast["source_revision_ids"]),
        "source_id": forecast["source_id"],
    }


def validation_metrics(db, *, site=None, metric=None, horizon=None, model=None, start=None, end=None):
    """Scores par site, mesure, horizon et modèle.

    Un modèle en ombre change de version à chaque réapprentissage : ses versions sont réunies sous le nom de la
    famille, car c'est ce modèle réappris régulièrement qui est évalué. `versions` en donne le nombre.
    """
    conditions = [sql.SQL("f.source_id = %s"), sql.SQL("f.target_at <= now()")]
    params = [SOURCE]
    _filters(conditions, params, site_id=site, metric=metric, horizon_h=horizon)
    _model_filter(conditions, params, model)
    for stamp, clause in ((start, "f.target_at >= %s"), (end, "f.target_at < %s")):
        if stamp is not None:
            conditions.append(sql.SQL(clause))
            params.append(stamp)
    # La base fait les moyennes : le registre entier n'est jamais chargé ici. Mêmes définitions que
    # ml/evaluation/scores.py, ce que vérifie tests/test_ledger_api.py. Les sommes passent par `numeric`, exact : en
    # virgule flottante, leur dernier chiffre changerait avec l'ordre de lecture.
    rows = db.execute(sql.SQL("""
        WITH due AS MATERIALIZED (
            SELECT f.id,f.site_id,f.metric,f.horizon_h,f.model_version,f.status='abstained' AS abstained,f.point,f.q10,
                   f.q90,f.baseline,{shadow} AS shadow,
                   CASE WHEN {shadow} AND f.model_version IS DISTINCT FROM %s THEN m.family ELSE f.model_version END AS name
            FROM forecast f JOIN model_registry m ON m.version=f.model_version WHERE {where}),
        latest AS (
            SELECT DISTINCT ON (e.forecast_id) e.forecast_id,e.status,e.actual
            FROM due JOIN evaluation e ON e.forecast_id=due.id ORDER BY e.forecast_id,e.revision DESC),
        scored AS (
            SELECT due.*,coalesce(latest.status,'pending') AS state,actual,(point-actual)::numeric AS error,
                   NOT abstained AND coalesce(latest.status='verified',false) AS verified
            FROM due LEFT JOIN latest ON latest.forecast_id=due.id)
        SELECT site_id,metric,horizon_h,name AS model_version,
               CASE WHEN bool_or(shadow) THEN 'shadow' ELSE 'reference' END AS role,
               count(DISTINCT model_version) AS versions,
               count(*) FILTER (WHERE NOT abstained) AS eligible,
               count(*) FILTER (WHERE verified) AS verified,
               count(*) FILTER (WHERE NOT abstained AND state='pending') AS pending,
               count(*) FILTER (WHERE NOT abstained AND state='missing') AS missing,
               count(*) FILTER (WHERE NOT abstained AND state='invalid') AS invalid,
               count(*) FILTER (WHERE NOT abstained AND state='conflict') AS conflict,
               count(*) FILTER (WHERE abstained) AS abstained,
               (avg(abs(error)) FILTER (WHERE verified))::float8 AS mae,
               sqrt((avg(error*error) FILTER (WHERE verified))::float8) AS rmse,
               (avg(error) FILTER (WHERE verified))::float8 AS bias,
               count(*) FILTER (WHERE verified AND q10 IS NOT NULL AND q90 IS NOT NULL) AS interval_n,
               (avg((actual BETWEEN q10 AND q90)::int)
                   FILTER (WHERE verified AND q10 IS NOT NULL AND q90 IS NOT NULL))::float8 AS interval_coverage,
               (avg((q90-q10)::numeric) FILTER (WHERE verified))::float8 AS interval_mean_width,
               count(*) FILTER (WHERE verified AND baseline IS NOT NULL) AS baseline_n,
               (avg(abs(baseline-actual)::numeric) FILTER (WHERE verified))::float8 AS baseline_mae,
               (avg(abs(error)) FILTER (WHERE verified AND baseline IS NOT NULL))::float8 AS paired_mae
        FROM scored GROUP BY site_id,metric,horizon_h,name
        ORDER BY site_id COLLATE "C",metric COLLATE "C",horizon_h,name COLLATE "C"
        """).format(
        shadow=sql.SQL(_SHADOW), where=sql.SQL(" AND ").join(conditions)), [model, *params]).fetchall()
    return [{**row, "n": row["verified"],
             "match_rate": row["verified"] / row["eligible"] if row["eligible"] else None,
             "skill": 1 - row["paired_mae"] / row["baseline_mae"] if row["baseline_mae"] else None} for row in rows]


def evaluation_rows(db, site_id, *, metric=None, horizon=None, model=None, start=None, end=None, limit=10_000):
    conditions = [sql.SQL("f.source_id = %s"), sql.SQL("f.site_id = %s")]
    params = [SOURCE, site_id]
    _filters(conditions, params, metric=metric, horizon_h=horizon)
    _model_filter(conditions, params, model)
    for stamp, clause in ((start, "f.target_at >= %s"), (end, "f.target_at < %s")):
        if stamp is not None:
            conditions.append(sql.SQL(clause))
            params.append(stamp)
    return db.execute(sql.SQL("""
        SELECT f.id AS forecast_id,f.metric,f.horizon_h,f.model_version,f.generated_at,f.target_at,f.point,
               f.q10,f.q90,f.baseline,e.revision,e.evaluator_version,e.status,e.matched_at,e.actual,e.error,
               e.abs_error,e.covered,e.delta_seconds,e.reason,e.sha256,{role} AS role
        FROM evaluation e JOIN forecast f ON f.id=e.forecast_id JOIN model_registry m ON m.version=f.model_version
        WHERE {where} ORDER BY f.target_at,f.id,e.revision LIMIT %s""").format(
        role=sql.SQL(_ROLE), where=sql.SQL(" AND ").join(conditions)),
        (*params, limit)).fetchall()


def shadow_families(db):
    """Familles en ombre dont au moins une version est inscrite au registre."""
    return {row["family"] for row in db.execute(
        f"SELECT DISTINCT m.family FROM model_registry m WHERE {_SHADOW}").fetchall()}


def iso(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z") if value is not None else ""
