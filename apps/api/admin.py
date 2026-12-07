"""Consultation opérateur protégée par jeton : journal du collecteur et état du registre."""
import os
import secrets
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query

from .db import ROOT, SOURCE, connection, source_registry
from .ledger import ledger_ready

router = APIRouter(prefix="/admin", tags=["administration"])
Db = Annotated[object, Depends(connection)]


def operator(authorization: Annotated[str | None, Header()] = None):
    file = Path(os.getenv("FLUXIVANCE_ADMIN_TOKEN_FILE", ROOT / "data/local/observatoire-admin.token"))
    try:
        expected = file.read_bytes().strip()
    except OSError:
        expected = b""
    scheme, _, token = (authorization or "").partition(" ")
    if len(expected) < 32 or scheme.lower() != "bearer" or not secrets.compare_digest(token.encode(), expected):
        raise HTTPException(401, "Authentification opérateur requise.", headers={"WWW-Authenticate": "Bearer"})


@router.get("/jobs", dependencies=[Depends(operator)])
def jobs(db: Db, limit: Annotated[int, Query(ge=1, le=100)] = 20):
    rows = db.execute("""SELECT started_at,finished_at,status,rows,http_status,error_code,source_id
                         FROM job_run ORDER BY started_at DESC,id DESC LIMIT %s""", (limit,)).fetchall()
    return {"items": rows}


@router.get("/overview", dependencies=[Depends(operator)])
def overview(db: Db):
    """Synthèse d'exploitation : volumes, dernier passage, état du registre et sources actives."""
    archive = db.execute("""
        SELECT (SELECT count(*) FROM raw_snapshot WHERE source_id=%(s)s) AS snapshots,
               (SELECT count(*) FROM ed_observation WHERE source_id=%(s)s) AS observations,
               (SELECT max(fetched_at) FROM raw_snapshot WHERE source_id=%(s)s) AS last_fetch,
               (SELECT count(*) FROM job_run WHERE source_id=%(s)s AND started_at > now()-interval '24 hours') AS jobs_24h,
               (SELECT count(*) FROM job_run WHERE source_id=%(s)s AND started_at > now()-interval '24 hours'
                    AND status NOT IN ('ok','stale','running')) AS failures_24h""", {"s": SOURCE}).fetchone()
    ready = ledger_ready(db)
    ledger = {"ready": ready}
    if ready:
        ledger.update(db.execute("""SELECT (SELECT count(*) FROM forecast) AS forecasts,
                                           (SELECT count(*) FROM evaluation) AS evaluations,
                                           (SELECT max(generated_at) FROM forecast) AS last_generated""").fetchone())
    active = [s["id"] for s in source_registry() if s["enabled"] and s["qualification_status"] == "qualified"]
    return {"archive": archive, "ledger": ledger, "active_sources": active}
