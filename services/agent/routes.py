"""Transport JSON et SSE de l'agent : progression par étape, preuves, texte, fin ou erreur."""
import json
import queue
import re
import threading
from collections import Counter
from contextlib import contextmanager
from threading import BoundedSemaphore

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from apps.api.db import read_transaction
from apps.api.limits import visitor
from services.agent.assistant import DEADLINE_S, Question, answer

router = APIRouter(tags=["assistant"])
# Deux réponses à la fois (le modèle local les traite une par une), huit autres patientent à leur tour.
CONCURRENCY = 2
WAITING = 8
PATIENCE_S = 15
# Un même visiteur n'occupe pas toutes les places.
PER_VISITOR = 2
slots = BoundedSemaphore(CONCURRENCY)
places = BoundedSemaphore(CONCURRENCY + WAITING)
asking, asking_lock = Counter(), threading.Lock()


def busy():
    return HTTPException(429, "Beaucoup de questions en ce moment. Réessayez dans une minute.", headers={"Retry-After": "3"})


@contextmanager
def turn(client):
    with asking_lock:
        if asking[client] >= PER_VISITOR:
            raise busy()
        asking[client] += 1
    try:
        yield
    finally:
        with asking_lock:
            asking[client] -= 1
            if not asking[client]:
                del asking[client]


def query(payload, pool, emit=None):
    if not places.acquire(blocking=False):
        raise busy()
    try:
        if not slots.acquire(blocking=False):
            if emit:
                emit("progress", {"step": "queue", "message": "D'autres questions passent avant la vôtre"})
            if not slots.acquire(timeout=PATIENCE_S):
                raise busy()
        try:
            with read_transaction(pool) as db:
                return answer(db, payload, emit=emit)
        finally:
            slots.release()
    finally:
        places.release()


def event(kind, payload):
    return f"event: {kind}\ndata: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


def sentences(text):
    return [part for part in re.split(r"(?<=[.!?])\s+", text) if part] or [text]


@router.post("/assistant/query")
def assistant(payload: Question, request: Request):
    pool, client = request.app.state.reader_pool, visitor(request)
    if "text/event-stream" not in request.headers.get("accept", ""):
        with turn(client):
            return query(payload, pool)

    def stream():
        yield event("progress", {"step": "start", "message": "Lecture des chiffres"})
        events = queue.Queue()
        outcome = {}

        def work():
            try:
                with turn(client):
                    outcome["response"] = query(payload, pool, emit=lambda kind, data: events.put((kind, data)))
            except HTTPException as exc:
                outcome["error"] = {"status": exc.status_code, "message": exc.detail}
            except Exception:  # noqa: BLE001 (l'erreur interne n'est jamais détaillée au client)
                outcome["error"] = {"status": 500, "message": "La réponse n'arrive pas pour le moment. Réessayez dans une minute."}
            finally:
                events.put(None)

        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        while True:
            try:
                item = events.get(timeout=DEADLINE_S + PATIENCE_S)
            except queue.Empty:
                yield event("error", {"status": 504, "message": "La réponse prend trop de temps. Réessayez dans une minute."})
                return
            if item is None:
                break
            kind, data = item
            if kind in ("progress", "evidence"):
                yield event(kind, data)
        if "error" in outcome:
            yield event("error", outcome["error"])
            return
        response = outcome["response"]
        yield event("evidence", {"evidence_ids": response.get("evidence_ids", [])})
        for part in sentences(response.get("answer", "")):
            yield event("token", {"text": part})
        yield event("done", response)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
