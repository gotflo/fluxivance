"""Rejouer la collecte en ligne (branche archive) dans l'archive PostgreSQL locale.

Chaque ligne du manifeste est importée une seule fois : son empreinte SHA-256 est unique
dans online_run (migration 0005). Une capture valide passe par le même contrôle
(parse_batch) et la même insertion (worker.persist) que le worker local. Ses observations
portent known_at égal au fetched_at du manifeste et le brut est copié dans data/archive
sous la même adresse que celle du worker.

Une capture n'est intégrée que si elle laisse inchangée la suite des révisions déjà
enregistrées, rejouée dans l'ordre des réceptions (règle de scripts/verify_archive.py).
Sinon elle est journalisée avec le statut out_of_order, sans observation.
"""
import argparse
import gzip
import hashlib
import json
import re
import time
import zlib
from collections import Counter
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import psycopg

from services.collectors import online, worker
from services.collectors.hospital import (
    Batch, InvalidBatch, archive_body, collection_scope, contract_hash, digest, parse_batch, reading_hash)


ROOT = Path(__file__).resolve().parents[1]
SOURCE = worker.SOURCE
HEX64 = re.compile(r"[0-9a-f]{64}")
LOCK_WAIT_SECONDS = 60


class Blocked(Exception):
    pass


class LocalImportError(Exception):
    """Fichier absent ou illisible dans la copie locale : la ligne sera reprise au prochain import."""


class InvalidLine(Exception):
    """Contenu de l'archive refusé : la ligne est journalisée en échec."""


@dataclass
class Context:
    archive_dir: Path
    root: Path
    now: datetime
    dry_run: bool
    batches: dict = field(default_factory=dict)


def parse_time(value):
    return online.parse_utc(value)


def read_manifest(archive_dir):
    entries = []
    for path in sorted((archive_dir / "manifest").rglob("*.jsonl")):
        for raw in path.read_bytes().split(b"\n"):
            raw = raw.rstrip(b"\r")
            if raw.strip():
                entries.append((raw, json.loads(raw)))
    # Ordre des réceptions, pour intégrer en ajout ce qui peut l'être.
    entries.sort(key=lambda item: (parse_time(item[1].get("requested_at") or item[1]["run_started_at"]),
                                   item[1]["run_id"], item[1]["source_id"]))
    return entries


def read_gzip(file):
    try:
        with gzip.open(file, "rb") as handle:
            return handle.read(worker.MAX_SIZE + 1)
    except (OSError, EOFError, zlib.error) as exc:
        raise LocalImportError("brut_illisible") from exc


def read_body(archive_dir, line):
    sha = line.get("sha256") or ""
    if not HEX64.fullmatch(sha):
        raise InvalidLine("sha256_format")
    expected = online.raw_path(line["source_id"], sha, quarantine=line["outcome"] != "fetched")
    if line.get("path") != expected:
        raise InvalidLine("chemin_inattendu")
    file = archive_dir / expected
    if not file.is_file():
        raise LocalImportError("brut_absent")
    body = read_gzip(file)
    if len(body) > worker.MAX_SIZE or digest(body) != sha or len(body) != line.get("size"):
        raise LocalImportError("brut_divergent")
    return body


def read_contract(archive_dir, line):
    sha = line.get("contract_sha256") or ""
    if not HEX64.fullmatch(sha):
        raise InvalidLine("contrat_format")
    file = archive_dir / online.contract_path(sha)
    if not file.is_file():
        raise LocalImportError("contrat_absent")
    entry = json.loads(file.read_bytes())
    if not isinstance(entry, dict) or contract_hash(entry) != sha:
        raise LocalImportError("contrat_divergent")
    if (entry.get("id") != SOURCE or entry.get("enabled") is not True
            or entry.get("qualification_status") != "qualified"
            or entry.get("qualified_url") != entry.get("url") or entry.get("url") != line.get("url")):
        raise InvalidLine("contrat_non_qualifie")
    try:
        collection_scope(entry["collection_scope"])
    except (KeyError, TypeError, ValueError) as exc:
        raise InvalidLine("perimetre_invalide") from exc
    return entry


def registry_from(entry):
    """Registre minimal dont worker.persist reconstruit exactement le contrat enregistré."""
    scope = collection_scope(entry["collection_scope"])
    source = {key: value for key, value in entry.items() if key != "collection_scope"}
    return {**scope, "sources": [source]}


def batch_time(file):
    try:
        with gzip.open(file, "rb") as handle:
            return Batch.model_validate_json(handle.read(worker.MAX_SIZE + 1)).msssUpdatedAt
    except (OSError, EOFError, zlib.error, ValueError):
        return None


def later_batches(db, ctx, fetched_at):
    """Heures de lot des captures reçues après fetched_at, ou None si l'une est illisible."""
    times = set()
    for raw_id, uri in db.execute("SELECT id,uri FROM raw_snapshot WHERE source_id=%s AND fetched_at>%s",
                                  (SOURCE, fetched_at)):
        if raw_id not in ctx.batches:
            ctx.batches[raw_id] = batch_time(ctx.root / uri)
        if ctx.batches[raw_id] is None:
            return None
        times.add(ctx.batches[raw_id])
    return times


def plan_revisions(db, ctx, batch, sites, fetched_at):
    """Numéro de révision à créer par site, ou None si la capture changerait les révisions existantes.

    L'état d'un site à un instant est sa dernière révision connue à cet instant. Une capture
    identique à cet état n'ajoute rien. Une capture différente n'est permise que si aucune
    capture du même lot n'a été reçue après elle."""
    plan = {}
    later = None
    for site in sites:
        fingerprint = reading_hash(site.emergency)
        revisions = db.execute("""
            SELECT revision,measure_sha256,known_at FROM ed_observation
            WHERE source_id=%s AND site_id=%s AND observed_at=%s ORDER BY known_at,revision
        """, (SOURCE, site.id, batch.msssUpdatedAt)).fetchall()
        earlier = [r for r in revisions if r[2] <= fetched_at]
        if earlier and earlier[-1][1] == fingerprint:
            continue
        if len(earlier) != len(revisions):
            return None
        if later is None:
            later = later_batches(db, ctx, fetched_at)
            if later is None:
                return None
        if batch.msssUpdatedAt in later:
            return None
        plan[site.id] = max((r[0] for r in revisions), default=0) + 1
    return plan


def replay_capture(db, ctx, line, fetched_at):
    try:
        body = read_body(ctx.archive_dir, line)
        entry = read_contract(ctx.archive_dir, line)
        if fetched_at > ctx.now:
            raise InvalidLine("horloge_future")
        parsed = parse_batch(body, collection_scope(entry["collection_scope"])["site_ids"], fetched_at)
    except (InvalidBatch, InvalidLine) as exc:
        return "failed", f"import:{exc}", None, 0
    batch, sites, stale = parsed
    plan = plan_revisions(db, ctx, batch, sites, fetched_at)
    if plan is None:
        return "out_of_order", "revision_order", None, 0
    sha = line["sha256"]
    relative = worker.ARCHIVE / sha[:2] / f"{sha}.json.gz"
    if not ctx.dry_run:
        try:
            archive_body(body, ctx.root / worker.ARCHIVE)
        except OSError as exc:
            raise LocalImportError(str(exc) or type(exc).__name__) from exc
    raw_id, rows = worker.persist(db, registry_from(entry), parsed, fetched_at, sha, relative, revisions=plan)
    ctx.batches[raw_id] = batch.msssUpdatedAt
    return ("stale" if stale else "ok"), None, raw_id, rows


def keep_quarantine(ctx, line):
    """Copie locale du corps refusé, comme le worker (data/archive/<source>/quarantine)."""
    try:
        body = read_body(ctx.archive_dir, line)
    except InvalidLine:
        return
    if not ctx.dry_run:
        try:
            archive_body(body, ctx.root / worker.ARCHIVE / "quarantine")
        except OSError as exc:
            raise LocalImportError(str(exc) or type(exc).__name__) from exc


def import_line(db, ctx, key, line):
    requested_at = parse_time(line.get("requested_at"))
    fetched_at = parse_time(line.get("fetched_at"))
    next_attempt = parse_time(line.get("next_attempt_at"))
    status, error, raw_id, rows = None, line.get("error"), None, 0
    if requested_at is None:
        status, error, next_attempt = "skipped", line.get("skip_reason"), None
    elif line["outcome"] == "fetched":
        status, error, raw_id, rows = replay_capture(db, ctx, line, fetched_at)
    else:
        status = "suspended" if line.get("http_status") in online.SUSPEND_CODES else "failed"
        if line.get("sha256"):
            keep_quarantine(ctx, line)
    db.execute("""
        INSERT INTO online_run (source_id,collected_by,run_id,run_started_at,requested_at,fetched_at,status,
                                http_status,error_code,rows,attempts,sha256,raw_id,next_attempt_at,manifest_sha256)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                CASE WHEN %s THEN 'infinity'::timestamptz ELSE %s::timestamptz END,%s)
    """, (SOURCE, line.get("collected_by") or online.COLLECTED_BY, line["run_id"],
          parse_time(line["run_started_at"]), requested_at, fetched_at, status, line.get("http_status"),
          error, rows, int(line.get("attempts") or 0), line.get("sha256"), raw_id,
          status == "suspended", next_attempt, key))
    return status


def acquire_lock(db, wait_seconds):
    # Même verrou que le worker : aucune requête du worker ne s'intercale pendant l'import.
    deadline = time.monotonic() + wait_seconds
    while not db.execute("SELECT pg_try_advisory_lock(hashtext(%s))", (SOURCE,)).fetchone()[0]:
        if time.monotonic() >= deadline:
            raise Blocked("verrou_occupe")
        time.sleep(1)


def import_archive(db, archive_dir, root=ROOT, dry_run=False, now=None, lock_wait=LOCK_WAIT_SECONDS):
    archive_dir, root = Path(archive_dir), Path(root)
    if not (archive_dir / "manifest").is_dir():
        raise Blocked("manifeste_absent")
    if not db.execute("SELECT to_regclass('online_run') IS NOT NULL").fetchone()[0]:
        raise Blocked("migration_0005_absente")
    entries = read_manifest(archive_dir)
    acquire_lock(db, lock_wait)
    try:
        ctx = Context(archive_dir, root, now or db.execute("SELECT clock_timestamp()").fetchone()[0], dry_run)
        known = {row[0] for row in db.execute("SELECT manifest_sha256 FROM online_run")}
        counts, errors = Counter(), []
        with db.transaction() if dry_run else nullcontext():
            for raw, line in entries:
                if line.get("source_id") != SOURCE:
                    counts["autre_source"] += 1
                    continue
                key = hashlib.sha256(raw).hexdigest()
                if key in known:
                    counts["deja_importee"] += 1
                    continue
                try:
                    with db.transaction():
                        counts[import_line(db, ctx, key, line)] += 1
                    known.add(key)
                except (LocalImportError, KeyError, TypeError, ValueError) as exc:
                    counts["erreur_locale"] += 1
                    if len(errors) < 40:
                        errors.append({"run_id": line.get("run_id"), "error": str(exc) or type(exc).__name__})
            if dry_run:
                raise psycopg.Rollback()
    finally:
        db.execute("SELECT pg_advisory_unlock(hashtext(%s))", (SOURCE,))
    return {"lines": len(entries), "counts": dict(counts), "errors": errors, "dry_run": dry_run}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-dir", type=Path, required=True,
                        help="Copie de travail de la branche archive (git worktree)")
    parser.add_argument("--root", type=Path, default=ROOT, help="Racine contenant data/archive")
    parser.add_argument("--dry-run", action="store_true", help="Simuler l'import puis tout annuler")
    args = parser.parse_args(argv)
    try:
        # Connexion décrite par les variables libpq (PGHOST, PGDATABASE, PGUSER, PGPASSFILE).
        with psycopg.connect(autocommit=True) as db:
            target = db.execute("SELECT current_database(), current_user").fetchone()
            report = import_archive(db, args.archive_dir, args.root, args.dry_run)
        report.update(database=target[0], role=target[1])
        code = 1 if report["errors"] else 0
    except (Blocked, OSError, ValueError, psycopg.Error) as exc:
        report = {"status": "BLOCKED", "error": str(exc) if isinstance(exc, Blocked) else type(exc).__name__}
        code = 2
    report["at"] = online.utc_text(datetime.now(UTC))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
