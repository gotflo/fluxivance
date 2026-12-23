"""Transport JSON et SSE de l'agent : progression par étape, preuves, texte, fin ou erreur."""
import json
import queue
import re
import threading
from threading import BoundedSemaphore

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from apps.api.db import read_transaction
from services.agent.assistant import DEADLINE_S, Question, answer

router = APIRouter(tags=["assistant"])
# Deux réponses à la fois (le modèle local les traite une par une), huit autres patientent à leur tour.
CONCURRENCY = 2
WAITING = 8
PATIENCE_S = 15
slots = BoundedSemaphore(CONCURRENCY)
places = BoundedSemaphore(CONCURRENCY + WAITING)


def busy():
    return HTTPException(429, "Assistant occupé. Réessayez dans quelques secondes.", headers={"Retry-After": "3"})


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
    pool = request.app.state.reader_pool
    if "text/event-stream" not in request.headers.get("accept", ""):
        return query(payload, pool)

    def stream():
        yield event("progress", {"step": "start", "message": "Consultation de l'archive locale"})
        events = queue.Queue()
        outcome = {}

        def work():
            try:
                outcome["response"] = query(payload, pool, emit=lambda kind, data: events.put((kind, data)))
            except HTTPException as exc:
                outcome["error"] = {"status": exc.status_code, "message": exc.detail}
            except Exception:  # noqa: BLE001 (l'erreur interne n'est jamais détaillée au client)
                outcome["error"] = {"status": 500, "message": "Erreur interne de l'assistant."}
            finally:
                events.put(None)

        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        while True:
            try:
                item = events.get(timeout=DEADLINE_S + PATIENCE_S)
            except queue.Empty:
                yield event("error", {"status": 504, "message": "Délai de réponse dépassé."})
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
