"""Collecte des sites configurés, avec un seul appel en vol par source."""
import argparse
import asyncio
import json
import os
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx
import psycopg
from apscheduler.schedulers.blocking import BlockingScheduler
from psycopg import sql
from psycopg.types.json import Jsonb

from .hospital import InvalidBatch, archive_body, collection_scope, contract_hash, parse_batch, reading_hash


SOURCE = "patient_quebec"
ARCHIVE = Path("data/archive") / SOURCE
INTERVAL = timedelta(minutes=15)
MAX_SIZE = 2 * 1024 * 1024


class InvalidRepresentation(InvalidBatch):
    def __init__(self, message, http_status):
        super().__init__(message)
        self.http_status = http_status


def retry_after(value, now):
    if not value:
        return now
    try:
        if value.strip().isdigit():
            return now + timedelta(seconds=int(value))
        return parsedate_to_datetime(value).astimezone(UTC)
    except (ValueError, TypeError, OverflowError):
        return now + timedelta(days=1)


def fetch(client, url, meta=None):
    if not url.startswith("https://"):
        raise InvalidBatch("https_required")
    return asyncio.run(read_response(client, url, meta))


async def read_response(client, url, meta=None):
    headers = {"Accept": "application/json", "Accept-Encoding": "identity",
               "User-Agent": "Fluxivance/0.1 (public-data-archive)"}
    try:
        async with asyncio.timeout(15), client:
            async with client.stream("GET", url, headers=headers) as response:
                if meta is not None:
                    # Métadonnées de réponse pour le manifeste de la collecte en ligne.
                    meta.update(http_status=response.status_code, etag=response.headers.get("etag"),
                                last_modified=response.headers.get("last-modified"))
                response.raise_for_status()
                media = response.headers.get("content-type", "").split(";")[0].strip()
                if response.status_code != 200 or media != "application/json":
                    raise InvalidRepresentation("unexpected_http_representation", response.status_code)
                body = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=65536):
                    if len(body) + len(chunk) > MAX_SIZE:
                        raise InvalidRepresentation("response_limit", response.status_code)
                    body.extend(chunk)
                return bytes(body)
    except TimeoutError as exc:
        raise httpx.ReadTimeout("Échéance totale du téléchargement atteinte") from exc


def persist(db, registry, parsed, fetched_at, sha, path, revisions=None):
    """Sans `revisions`, chaque site est comparé à sa dernière révision. Le rejeu de la
    collecte en ligne fournit les numéros à créer par site, les sites absents restant inchangés."""
    batch, sites, stale = parsed
    source = next(s for s in registry["sources"] if s["id"] == SOURCE)
    entry = {**source, "collection_scope": collection_scope(registry)}
    contract = contract_hash(entry)
    db.execute("INSERT INTO source_contract VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
               (contract, SOURCE, Jsonb(entry)))
    raw_id = db.execute("""
        INSERT INTO raw_snapshot (source_id,fetched_at,http_status,sha256,uri,schema_version,
                                  provider_fetched_at,provider_stale,stale_at_fetch,contract_sha256)
        VALUES (%s,%s,200,%s,%s,%s,%s,%s,%s,%s) RETURNING id
    """, (SOURCE, fetched_at, sha, path.as_posix(), batch.schemaVersion, batch.dataUpdatedAt,
          batch.stale, stale, contract)).fetchone()[0]
    count = 0
    for site in sites:
        db.execute("INSERT INTO site VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                   (SOURCE, site.id, registry["territory"], site.name, site.lat, site.lng))
        fingerprint = reading_hash(site.emergency)
        if revisions is None:
            latest = db.execute("""
                SELECT revision,measure_sha256 FROM ed_observation
                WHERE source_id=%s AND site_id=%s AND observed_at=%s ORDER BY revision DESC LIMIT 1
            """, (SOURCE, site.id, batch.msssUpdatedAt)).fetchone()
            if latest and latest[1] == fingerprint:
                continue
            revision = latest[0] + 1 if latest else 1
        elif (revision := revisions.get(site.id)) is None:
            continue
        fields = site.emergency.model_dump()
        columns = sql.SQL(",").join(map(sql.Identifier, fields))
        values = sql.SQL(",").join(sql.Placeholder() for _ in fields)
        statement = sql.SQL("""
            INSERT INTO ed_observation (source_id,site_id,observed_at,known_at,raw_id,
                revision,measure_sha256,quality_flags,{}) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,{})
        """).format(columns, values)
        db.execute(statement, (SOURCE, site.id, batch.msssUpdatedAt, fetched_at, raw_id,
                               revision, fingerprint, site.emergency.flags(), *fields.values()))
        count += 1
    return raw_id, count


def collect(db, client, registry, directory=ARCHIVE):
    src = next(s for s in registry["sources"] if s["id"] == SOURCE)
    if not src["enabled"] or src["qualification_status"] != "qualified":
        return "disabled"
    if src.get("qualified_url") != src["url"]:
        return "unqualified_url"
    collection_scope(registry)
    # Verrou de session libéré à la fermeture, y compris en cas de crash.
    if not db.execute("SELECT pg_try_advisory_lock(hashtext(%s))", (SOURCE,)).fetchone()[0]:
        return "busy"
    try:
        return poll_if_due(db, client, registry, src, directory)
    finally:
        db.execute("SELECT pg_advisory_unlock(hashtext(%s))", (SOURCE,))


def poll_if_due(db, client, registry, src, directory):
    previous = db.execute("""
        SELECT next_attempt_at > clock_timestamp(), status,
               CASE WHEN isfinite(next_attempt_at) THEN next_attempt_at END FROM job_run
        WHERE source_id=%s ORDER BY id DESC LIMIT 1
    """, (SOURCE,)).fetchone()
    if previous and previous[0]:
        return "suspended" if previous[1] == "suspended" else "cached"
    now = datetime.now(UTC)
    due = now + INTERVAL
    if previous and previous[2] and now - previous[2] < timedelta(minutes=1):
        due = previous[2] + INTERVAL
    with db.transaction():
        db.execute("""UPDATE job_run SET status='interrupted',finished_at=clock_timestamp()
                      WHERE source_id=%s AND status='running'""", (SOURCE,))
        job = db.execute("INSERT INTO job_run (source_id,status,next_attempt_at) VALUES (%s,'running',%s) RETURNING id",
                         (SOURCE, due)).fetchone()[0]
    status, rows, raw_id, code, detail = "failed", 0, None, None, None
    try:
        body = fetch(client, src["url"])
        fetched_at, code = datetime.now(UTC), 200
        try:
            parsed = parse_batch(body, registry["site_ids"], fetched_at)
        except InvalidBatch as exc:
            sha, _ = archive_body(body, directory / "quarantine")
            raise InvalidBatch(f"{exc};sha256={sha}") from exc
        sha, path = archive_body(body, directory)
        with db.transaction():
            raw_id, rows = persist(db, registry, parsed, fetched_at, sha, path)
            status = "stale" if parsed[2] else "ok"
            finish(db, job, status, rows, raw_id, code, detail, due)
        return status
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        detail = f"http_{code}"
        if code in (401, 403, 410, 451):
            due, status = "infinity", "suspended"
        elif code == 429 or 500 <= code < 600:
            status = "retry" if not previous or previous[1] != "retry" else "failed"
            wait = timedelta(minutes=5) if status == "retry" else INTERVAL
            received = datetime.now(UTC)
            due = max(received + wait, retry_after(exc.response.headers.get("Retry-After"), received))
    except httpx.TransportError as exc:
        detail = type(exc).__name__
        if not previous or previous[1] != "retry":
            status, due = "retry", datetime.now(UTC) + timedelta(minutes=5)
    except psycopg.Error as exc:
        # Une perte de connexion pendant COMMIT a une issue indéterminée.
        # La reprise consultera l'état durable du job avant la prochaine requête.
        if db.closed or db.broken:
            raise
        status, rows, raw_id, detail = "failed", 0, None, type(exc).__name__
    except (InvalidBatch, OSError) as exc:
        code = getattr(exc, "http_status", code)
        detail = str(exc) if isinstance(exc, InvalidBatch) else type(exc).__name__
    finish(db, job, status, rows, raw_id, code, detail, due)
    return status


def finish(db, job, status, rows, raw_id, code, detail, due):
    db.execute("""UPDATE job_run SET finished_at=clock_timestamp(),status=%s,rows=%s,raw_id=%s,
                  http_status=%s,error_code=%s,next_attempt_at=%s WHERE id=%s""",
               (status, rows, raw_id, code, detail, due, job))


@contextmanager
def worker_lock():
    # Le système libère ce verrou à la sortie, même après un arrêt brutal.
    with Path("data/local/scheduler.lock").open("a+b") as stream:
        stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/sources.yaml"))
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()

    def tick():
        try:
            registry = json.loads(args.config.read_text(encoding="utf-8"))
            with psycopg.connect(autocommit=True) as db:
                status = collect(db, httpx.AsyncClient(timeout=15), registry)
        except (OSError, ValueError, KeyError, StopIteration, psycopg.Error) as exc:
            status = type(exc).__name__
        if status != "cached":
            print(json.dumps({"at": datetime.now(UTC).isoformat(), "status": status}), flush=True)
        return status

    if args.once:
        return int(tick() not in {"ok", "stale", "cached", "busy"})
    with worker_lock() as acquired:
        if not acquired:
            return 0
        Path("data/local/worker.pid").write_text(str(os.getpid()), encoding="ascii")
        scheduler = BlockingScheduler(timezone="UTC")
        scheduler.add_job(tick, "interval", seconds=30, coalesce=True, max_instances=1,
                          next_run_time=datetime.now(UTC), misfire_grace_time=60)
        scheduler.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
