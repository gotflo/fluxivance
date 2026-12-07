"""Worker prospectif : émission des baselines au dernier relevé connu, puis rapprochement des échéances.

Le worker est séparé du collecteur. Il refuse de fonctionner tant que :
- le registre ne déclare pas `forecasting.enabled = true` avec la référence d'une décision G1 ;
- la migration 0004 n'a pas créé le registre append-only dans la base.
Chaque émission est idempotente au niveau (site, indicateur, modèle, origine) : relancer un cycle ne
crée aucun doublon et ne réécrit jamais une prévision.
"""
import argparse
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import psycopg

from ml.baselines.hospital import MODELS
from packages.features.hospital import METRICS, as_utc
from services.forecasting.ledger import issue
from services.validation.ledger import reconcile

SOURCE = "patient_quebec"
HORIZONS = (1, 3, 6)
RUN_NAMESPACE = uuid5(NAMESPACE_URL, "https://fluxivance.invalid/forecast-run")
RECHECK = timedelta(hours=48)


class GateClosed(RuntimeError):
    pass


def gate(registry, decisions_root=Path(".")):
    """Vérifie la décision G1 documentée ; ne délivre jamais seul l'ouverture."""
    settings = registry.get("forecasting") or {}
    if settings.get("enabled") is not True:
        raise GateClosed("forecasting_disabled")
    decision = settings.get("g1_decision")
    if not isinstance(decision, str) or not (decisions_root / decision).is_file():
        raise GateClosed("g1_decision_missing")
    models = settings.get("models", list(MODELS))
    horizons = settings.get("horizons", list(HORIZONS))
    if not set(models) <= set(MODELS) or not set(horizons) <= {1, 3, 6, 12, 24}:
        raise GateClosed("unsupported_model_or_horizon")
    return models, horizons


def ledger_exists(db):
    return db.execute("SELECT to_regclass('forecast') IS NOT NULL AND to_regclass('evaluation') IS NOT NULL"
                      ).fetchone()[0]


def latest_origin(db, source, site, cutoff):
    value = db.execute("""SELECT max(observed_at) FROM ed_observation
                          WHERE source_id=%s AND site_id=%s AND observed_at<=%s AND observed_at<=known_at
                            AND known_at<=%s""", (source, site, cutoff, cutoff)).fetchone()[0]
    return as_utc(value) if value else None


def emit_cycle(db, *, source, sites, now, models, horizons, metrics=tuple(sorted(METRICS)), production=False):
    """Émet au plus une prévision par (site, indicateur, horizon, modèle, origine). Retourne un bilan."""
    now = as_utc(now)
    report = {"issued": 0, "abstained": 0, "existing": 0, "target_passed": 0, "no_origin": 0}
    for site in sites:
        origin = latest_origin(db, source, site, now)
        if origin is None:
            report["no_origin"] += 1
            continue
        for metric in metrics:
            for model in models:
                run_id = uuid5(RUN_NAMESPACE, f"{source}|{site}|{metric}|{model}|{origin.isoformat()}")
                for horizon in horizons:
                    if origin + timedelta(hours=horizon) <= now:
                        report["target_passed"] += 1
                        continue
                    if db.execute("""SELECT 1 FROM forecast WHERE run_id=%s AND source_id=%s AND site_id=%s
                                     AND metric=%s AND horizon_h=%s""",
                                  (run_id, source, site, metric, horizon)).fetchone():
                        report["existing"] += 1
                        continue
                    forecast = issue(db, source=source, site=site, metric=metric, cutoff_at=now, generated_at=now,
                                     horizon=horizon, model=model, run_id=run_id, production=production)
                    status = db.execute("SELECT status FROM forecast WHERE id=%s", (forecast,)).fetchone()[0]
                    report["abstained" if status == "abstained" else "issued"] += 1
    return report


def reconcile_cycle(db, *, source, now, production=False):
    """Rapproche les émissions échues en attente, et revoit 48 h les vérifiées (révisions tardives)."""
    now = as_utc(now)
    due = db.execute("""
        SELECT f.id FROM forecast f LEFT JOIN LATERAL (
            SELECT status FROM evaluation WHERE forecast_id=f.id ORDER BY revision DESC LIMIT 1) e ON true
        WHERE f.source_id=%s AND f.status<>'abstained' AND f.target_at<=%s
          AND (e.status IS NULL OR e.status='pending' OR (e.status='verified' AND f.target_at > %s))
        ORDER BY f.target_at""", (source, now, now - RECHECK)).fetchall()
    states = {}
    for (forecast_id,) in due:
        evaluation = reconcile(db, forecast_id, now, production=production)
        state = db.execute("SELECT status FROM evaluation WHERE id=%s", (evaluation,)).fetchone()[0]
        states[state] = states.get(state, 0) + 1
    return {"checked": len(due), **states}


def run(db, registry, now, decisions_root=Path(".")):
    models, horizons = gate(registry, decisions_root)
    if not ledger_exists(db):
        raise GateClosed("ledger_missing")
    # Un seul worker prospectif à la fois sur la base.
    if not db.execute("SELECT pg_try_advisory_lock(hashtext('fluxivance-forecast'))").fetchone()[0]:
        return {"status": "busy"}
    try:
        emitted = emit_cycle(db, source=SOURCE, sites=registry["site_ids"], now=now, models=models,
                             horizons=horizons, production=True)
        checked = reconcile_cycle(db, source=SOURCE, now=now, production=True)
    finally:
        db.execute("SELECT pg_advisory_unlock(hashtext('fluxivance-forecast'))")
    return {"status": "ok", "emission": emitted, "reconciliation": checked}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/sources.yaml"))
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()

    def tick():
        try:
            registry = json.loads(args.config.read_text(encoding="utf-8"))
            with psycopg.connect(autocommit=True) as db:
                db.execute("SET TIME ZONE 'UTC'")
                outcome = run(db, registry, datetime.now(UTC))
        except GateClosed as exc:
            outcome = {"status": "gate_closed", "reason": str(exc)}
        except (OSError, ValueError, KeyError, psycopg.Error) as exc:
            outcome = {"status": "error", "reason": type(exc).__name__}
        print(json.dumps({"at": datetime.now(UTC).isoformat(), **outcome}, ensure_ascii=False), flush=True)
        return outcome

    if args.once:
        return int(tick()["status"] not in ("ok", "busy"))
    from apscheduler.schedulers.blocking import BlockingScheduler

    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(tick, "interval", minutes=int(os.getenv("FLUXIVANCE_FORECAST_INTERVAL_MIN", "5")),
                      coalesce=True, max_instances=1, next_run_time=datetime.now(UTC), misfire_grace_time=120)
    scheduler.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
