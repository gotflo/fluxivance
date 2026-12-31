"""API Fluxivance : archive hospitalière, registre prospectif, contexte, assistant et administration."""
import csv
import io
import json
import logging
import os
import time
from datetime import UTC
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime
from starlette.exceptions import HTTPException as StarletteHTTPException

from services.agent.routes import router as assistant_router
from services.context.routes import router as context_router

from . import ledger
from .admin import router as admin_router
from .engine import router as engine_router
from .cache import ResponseCache, key_of
from .archive import get_health, get_history, get_latest, get_sites, require_site
from .db import SOURCE, connection, reader_lifespan, source_registry
from .limits import HEAVY, Queue, RateLimiter, Together, cost, visitor
from .models import (UNITS, Collections, Coverage, ForecastBriefList, ForecastList, Health, History, Items, Latest,
                     MetricList, Metric, Proof, Site, Source, Territory)

log = logging.getLogger("fluxivance.api")

if os.getenv("FLUXIVANCE_REQUEST_LOG"):
    # Le serveur n'écrit que ses propres messages : sans cette sortie, le journal des lectures se perdrait.
    log.addHandler(logging.StreamHandler())
    log.setLevel(logging.INFO)

app = FastAPI(title="Fluxivance", version="1.1", docs_url="/api/docs", redoc_url=None,
              openapi_url="/api/openapi.json", lifespan=reader_lifespan)
router = APIRouter(responses={503: {"description": "Archive ou registre indisponible"}})
Db = Annotated[object, Depends(connection)]
DateFrom = Annotated[AwareDatetime | None, Query(alias="from")]
DateTo = Annotated[AwareDatetime | None, Query(alias="to")]
Limit = Annotated[int, Query(ge=1, le=10_000)]
PageToken = Annotated[str | None, Query(min_length=1, max_length=1200)]
ForecastMetric = Literal["patients_waiting", "patients_present", "occupancy_pct"]
Horizon = Annotated[int | None, Query(ge=1, le=24)]


limiter = RateLimiter(int(os.getenv("FLUXIVANCE_RATE_LIMIT_PER_MIN", "600")))
cache = ResponseCache(float(os.getenv("FLUXIVANCE_CACHE_SECONDS", "0")))
calculations = Queue()
# Une page du site fait 18 lectures au plus : plusieurs personnes derrière la même connexion passent sans attendre.
together = Together(60)
# Une question compte 800 caractères au plus. Sans cette borne, un envoi énorme serait lu en entier avant d'être refusé.
MAX_BODY = 16_000


def bounded(receive):
    """Corps de la demande, interrompu dès qu'il dépasse MAX_BODY, même quand sa taille n'est pas annoncée."""
    size = 0

    async def read():
        nonlocal size
        message = await receive()
        size += len(message.get("body", b""))
        if size > MAX_BODY:
            raise StarletteHTTPException(413, "Demande trop longue.")
        return message
    return read


def refusal(status, name, message, wait):
    return JSONResponse({"detail": {"status": name, "message": message}}, status, {"Retry-After": str(wait)})


async def render(inner, scope):
    """Réponse entière de l'application, calculée à part : le départ du lecteur qui l'a demandée ne l'interrompt pas."""
    status, headers, chunks = 500, {}, []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        nonlocal status, headers
        if message["type"] == "http.response.start":
            status = message["status"]
            headers = {k.decode("latin-1"): v.decode("latin-1") for k, v in message.get("headers", [])}
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    await inner(dict(scope), receive, send)
    return StreamingResponse(iter(chunks), status, headers)


class Observe:
    """Limite par visiteur, file des gros calculs, mémoire courte et journal, autour de toutes les routes."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.inner(scope, receive, send)
        started = time.perf_counter()
        request = Request(scope)
        path, status = scope["path"], 500
        if not path.isprintable():
            # Un saut de ligne en fin d'adresse mène à la même route sans être reconnu par les règles ci-dessous.
            return await JSONResponse({"detail": "Not Found"}, 404)(scope, receive, send)
        client = visitor(request)
        if not together.enter(client):
            return await refusal(429, "rate_limited", "Trop de requêtes à la fois.", 2)(scope, receive, send)
        try:
            await self.answer(scope, receive, send, request, client, started)
        finally:
            together.leave(client)

    async def answer(self, scope, receive, send, request, client, started):
        path, status = scope["path"], 500

        async def watch(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        shared, key = cache.accepts(request), key_of(request)
        if path.startswith("/api/v1/"):
            units = 1 if shared and cache.ready(key) else cost(path, request.query_params)
            allowed, wait = limiter.allow(client, units)
            if not allowed:
                return await refusal(429, "rate_limited", "Trop de requêtes.", wait)(scope, receive, send)

        async def compute():
            # Réponse entière avant l'envoi : un lecteur lent ne garde ni la connexion à la base, ni sa place.
            if path not in HEAVY:
                return await render(self.inner, scope)
            return await calculations.run(lambda: render(self.inner, scope)) or await render(
                refusal(503, "busy", "Beaucoup de calculs en cours. Réessayez dans quelques secondes.", 5), scope)

        if shared:
            response = await cache.serve(key, compute, gzipped="gzip" in request.headers.get("accept-encoding", ""))
            await response(scope, receive, watch)
        elif request.method == "GET" and path.startswith("/api/v1/"):
            await (await compute())(scope, receive, watch)
        else:
            await self.inner(scope, bounded(receive), watch)
        if path.startswith("/api/"):
            # Journal structuré sans paramètres de requête ni en-têtes.
            log.info(json.dumps({"method": request.method, "path": path[:200], "status": status,
                                 "ms": round((time.perf_counter() - started) * 1000, 1)}))


app.add_middleware(Observe)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    # Sans recopier la valeur reçue : trop imbriquée, elle ferait échouer la réponse elle-même.
    return JSONResponse({"detail": [{k: e[k] for k in ("type", "loc", "msg")} for e in exc.errors()]}, 422)


@router.get("/territories", response_model=Items[Territory])
def territories(db: Db):
    rows = db.execute("SELECT id,timezone FROM territory ORDER BY id").fetchall()
    return {"items": [{**r, "name": r["id"].replace("_", " ").capitalize()} for r in rows]}


@router.get("/sites", response_model=Items[Site])
def sites(db: Db, territory: str = "saguenay"):
    return {"items": get_sites(db, territory)}


@router.get("/sites/{site_id}/latest", response_model=Latest)
def latest(site_id: str, db: Db):
    return get_latest(db, site_id)


@router.get("/sites/{site_id}/history", response_model=History)
def history(site_id: str, db: Db, metric: Metric = "patients_waiting",
            start: DateFrom = None, end: DateTo = None, limit: Limit = 240, cursor: PageToken = None):
    return get_history(db, site_id, metric, start, end, limit, cursor)


def _csv(rows, header, filename, next_cursor=None):
    stream = io.StringIO(newline="")
    # Marque d'encodage : sans elle, un tableur sous Windows abîme les accents.
    stream.write("\ufeff")
    writer = csv.writer(stream)
    writer.writerow(header)
    writer.writerows(rows)
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    if next_cursor:
        headers["X-Next-Cursor"] = next_cursor
    return Response(stream.getvalue(), media_type="text/csv; charset=utf-8", headers=headers)


def _value(value):
    return "" if value is None else value


@router.get("/reports/export", response_class=Response, responses={200: {"content": {"text/csv": {}}}})
def export(site_id: str, db: Db, type: Literal["observations", "forecasts", "evaluation"],
           metric: Metric = "patients_waiting", start: DateFrom = None, end: DateTo = None,
           limit: Limit = 10_000, cursor: PageToken = None):
    name = f"fluxivance-{type}-{site_id}-{metric}.csv"
    if type == "observations":
        result = get_history(db, site_id, metric, start, end, limit, cursor)
        rows = [[site_id, result["source_id"], metric, result["unit"], ledger.iso(p["observed_at"]),
                 ledger.iso(p["known_at"]), _value(p["value"]), p["revision"], p["raw_sha256"],
                 "|".join(p["quality_flags"]), p["attribution"]] for p in result["items"]]
        return _csv(rows, ["site_id", "source_id", "metric", "unit", "observed_at", "known_at", "value", "revision",
                           "raw_sha256", "quality_flags", "attribution"], name, result["next_cursor"])
    require_site(db, site_id)
    if metric not in ledger.FORECAST_METRICS:
        raise HTTPException(422, detail="Indicateur hors du registre prospectif.")
    if not ledger.ledger_ready(db):
        raise HTTPException(409, detail={"status": "awaiting_g1", "message": ledger.GATE_MESSAGE})
    if type == "forecasts":
        items = ledger.list_forecasts(db, site_id, metric=metric, start=start, end=end, limit=limit)
        keys = ["id", "run_id", "site_id", "metric", "horizon_h", "model_version", "origin_at", "cutoff_at",
                "generated_at", "target_at", "lead_min", "point", "q10", "q90", "baseline", "status",
                "abstention_reason", "sha256", "evaluation_status", "actual", "error", "covered"]
        rows = [[ledger.iso(r[k]) if k.endswith("_at") else _value(r[k]) for k in keys] for r in items]
        return _csv(rows, keys, name)
    items = ledger.evaluation_rows(db, site_id, metric=metric, start=start, end=end, limit=limit)
    keys = ["forecast_id", "metric", "horizon_h", "model_version", "generated_at", "target_at", "point", "q10", "q90",
            "baseline", "revision", "evaluator_version", "status", "matched_at", "actual", "error", "abs_error",
            "covered", "delta_seconds", "reason", "sha256", "role"]
    rows = [[ledger.iso(r[k]) if k.endswith("_at") else _value(r[k]) for k in keys] for r in items]
    return _csv(rows, keys, name)


@router.get("/health", response_model=Health)
def health(db: Db):
    state = get_health(db)
    cache.follow(state["latest_observed_at"])
    return state


@router.get("/health/collections", response_model=Collections)
def collections(db: Db, hours: Annotated[int, Query(ge=1, le=72)] = 24):
    """Passages du collecteur par créneau de 15 min : décomptes seulement, sans code d'erreur ni détail."""
    rows = db.execute("""
        SELECT date_bin('15 minutes', started_at, TIMESTAMPTZ '2000-01-01 00:00:00+00') AS slot,
               count(*) AS runs,
               count(*) FILTER (WHERE status IN ('ok','stale') AND coalesce(rows, 0) > 0) AS new,
               count(*) FILTER (WHERE status IN ('ok','stale') AND coalesce(rows, 0) = 0) AS unchanged,
               count(*) FILTER (WHERE status NOT IN ('ok','stale','running')) AS failed
        FROM job_run WHERE source_id=%s AND started_at > now() - make_interval(hours => %s)
        GROUP BY 1 ORDER BY 1""", (SOURCE, hours)).fetchall()
    as_of = db.execute("SELECT now() AS now").fetchone()["now"]
    return {"hours": hours, "slot_minutes": 15, "as_of": as_of, "items": rows}


@router.get("/archive/coverage", response_model=Items[Coverage])
def coverage(db: Db, territory: str = "saguenay"):
    """Avancement de l'archive par site (revue G1) : première et dernière observation, heures couvertes."""
    rows = db.execute("""
        SELECT s.id AS site_id, min(o.observed_at) AS first_observed_at, max(o.observed_at) AS last_observed_at,
               count(DISTINCT o.observed_at) AS observations, count(*) FILTER (WHERE o.revision > 1) AS revisions,
               count(DISTINCT date_trunc('hour', o.observed_at))
                   FILTER (WHERE o.observed_at > now() - interval '7 days') AS hours_7d
        FROM site s LEFT JOIN ed_observation o ON o.source_id=s.source_id AND o.site_id=s.id
        WHERE s.source_id=%s AND s.territory_id=%s
        GROUP BY s.id ORDER BY s.id""", (SOURCE, territory)).fetchall()
    return {"items": rows}


@router.get("/sources", response_model=Items[Source])
def sources():
    return {"items": [{**s, "scope": s.get("qualified_scope") or s.get("decision_reason", "")}
                      for s in source_registry()]}


@router.get("/sites/{site_id}/forecasts", response_model=ForecastList)
def forecasts(site_id: str, db: Db, metric: ForecastMetric | None = None, horizon: Horizon = None,
              model: Annotated[str | None, Query(max_length=64)] = None, start: DateFrom = None,
              end: DateTo = None, limit: Annotated[int, Query(ge=1, le=2000)] = 200, due: bool = False,
              brief: Annotated[bool, Query(description="Champs affichés seulement, sans empreinte ni détail")] = False):
    require_site(db, site_id)
    unit = UNITS[metric] if metric else None
    if not ledger.ledger_ready(db):
        return {**ledger.gate(), "site_id": site_id, "unit": unit}
    items = ledger.list_forecasts(db, site_id, metric=metric, horizon=horizon, model=model, start=start, end=end,
                                  limit=limit, due_only=due)
    found = {**ledger.opened(items), "site_id": site_id, "unit": unit}
    if brief:
        # Une empreinte ne se compresse pas : sans elle, la liste pèse 60 % de moins sur le réseau.
        return Response(ForecastBriefList.model_validate(found).model_dump_json(), media_type="application/json")
    return found


@router.get("/validation/metrics", response_model=MetricList)
def metrics(db: Db, site: str | None = None, metric: ForecastMetric | None = None, horizon: Horizon = None,
            model: Annotated[str | None, Query(max_length=64)] = None, start: DateFrom = None, end: DateTo = None):
    if site:
        require_site(db, site)
    if not ledger.ledger_ready(db):
        return ledger.gate()
    return ledger.opened(ledger.validation_metrics(db, site=site, metric=metric, horizon=horizon, model=model,
                                                   start=start, end=end))


@router.get("/forecasts/{forecast_id}/proof", response_model=Proof,
            responses={404: {"description": "Prévision inconnue"}, 409: {"description": "Registre fermé (G1)"}})
def proof(forecast_id: UUID, db: Db):
    if not ledger.ledger_ready(db):
        raise HTTPException(404, detail={"status": "unknown_forecast", "gate": "G1",
                                         "message": "Aucune prévision émise ne correspond à cet identifiant."})
    return ledger.get_proof(db, forecast_id)


app.include_router(router, prefix="/api/v1")
app.include_router(context_router, prefix="/api/v1")
app.include_router(assistant_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.include_router(engine_router, prefix="/api/v1")

class SinglePage(StaticFiles):
    """Fichiers du site compilé ; toute route inconnue hors API rend index.html (comme `try_files` de Caddy)."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404 or path.split("/", 1)[0] == "api":
                raise
            return await super().get_response("index.html", scope)


# Service local du site compilé : Node reste un outil de construction, pas une dépendance d'exécution.
_dist = os.getenv("FLUXIVANCE_WEB_DIST")
if _dist and (Path(_dist) / "index.html").is_file():
    app.mount("/", SinglePage(directory=_dist, html=True), name="web")
