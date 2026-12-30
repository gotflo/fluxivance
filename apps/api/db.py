"""Connexion PostgreSQL dédiée au service de lecture."""
import asyncio
import json
import os
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import contextmanager_in_threadpool
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from services.agent.qwen import configured_port, wake

ROOT = Path(__file__).resolve().parents[2]
SOURCE = "patient_quebec"
PATIENCE_S = 8


def configure_reader(db):
    db.read_only = True
    db.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ


@asynccontextmanager
async def reader_lifespan(app: FastAPI):
    settings = {
        "host": os.getenv("FLUXIVANCE_DB_HOST", "127.0.0.1"),
        "port": os.getenv("FLUXIVANCE_DB_PORT", "55432"),
        "dbname": os.getenv("FLUXIVANCE_DB_NAME", "fluxivance"),
        "user": "fluxivance_reader",
        "passfile": os.getenv("FLUXIVANCE_DB_PASSFILE", str(ROOT / "data/local/pgpass-reader")),
        "application_name": "fluxivance-api",
        "connect_timeout": 3,
        "options": "-c default_transaction_read_only=on -c timezone=UTC -c statement_timeout=5000",
        "row_factory": dict_row,
    }
    # Une session reste ouverte : en rouvrir une après chaque pause peut dépasser le délai sur une machine bridée.
    with ConnectionPool(kwargs=settings, min_size=1, max_size=8, open=False, timeout=3,
                        configure=configure_reader, name="fluxivance-reader") as pool:
        app.state.reader_pool = pool
        # Deux sessions restent disponibles pour les outils de l'assistant.
        app.state.reader_slots = asyncio.Semaphore(6)
        wake(configured_port())
        yield


@contextmanager
def read_transaction(pool):
    try:
        with pool.connection() as db:
            yield db
    except (psycopg.Error, OSError):
        raise HTTPException(503, detail={"status": "database_unavailable",
                            "message": "La lecture de l'archive hospitalière est indisponible."}) from None


async def connection(request: Request):
    slots = request.app.state.reader_slots
    try:
        await asyncio.wait_for(slots.acquire(), PATIENCE_S)
    except TimeoutError:
        raise HTTPException(503, detail={"status": "busy", "message": "Beaucoup de lectures en cours."},
                            headers={"Retry-After": "5"}) from None
    try:
        async with contextmanager_in_threadpool(read_transaction(request.app.state.reader_pool)) as db:
            yield db
    finally:
        slots.release()


def source_registry():
    try:
        path = Path(os.getenv("FLUXIVANCE_REGISTRY", str(ROOT / "config/sources.yaml")))
        return json.loads(path.read_bytes())["sources"]
    except (ValueError, KeyError, OSError):
        raise HTTPException(503, detail={"status": "registry_unavailable",
                            "message": "Le registre des sources est indisponible."}) from None
