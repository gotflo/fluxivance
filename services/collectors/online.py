"""Collecte en ligne du flux hospitalier qualifié, archivée dans une branche Git orpheline.

Chaque exécution adresse au plus une requête réussie par ressource. Le brut est conservé
compressé sous le SHA-256 de son contenu, seulement s'il est nouveau. Une ligne de
manifeste est ajoutée par exécution et par ressource, y compris en cas d'échec.
"""
import argparse
import gzip
import json
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from .hospital import InvalidBatch, collection_scope, contract_hash, digest, parse_batch
from .worker import INTERVAL, SOURCE, fetch, retry_after


COLLECTED_BY = "online-collect"
MANIFEST_VERSION = 1
# Sources dont le contenu a un validateur dans ce module.
VALIDATED_SOURCES = (SOURCE,)
SUSPEND_CODES = frozenset({401, 403, 410, 451})
MAX_ATTEMPTS = 2
# Au-delà, l'attente demandée par la source est reportée à une exécution ultérieure.
MAX_IN_RUN_WAIT = timedelta(minutes=6)
PUSH_ATTEMPTS = 4
BOT_NAME = "github-actions[bot]"
BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"
GIT_TIMEOUT = 180


def utc_text(value):
    if value is None:
        return None
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def parse_utc(value):
    if value is None:
        return None
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("instant_sans_fuseau")
    return parsed.astimezone(UTC)


def raw_path(source_id, sha, quarantine=False):
    folder = f"raw/{source_id}/quarantine" if quarantine else f"raw/{source_id}"
    return f"{folder}/{sha[:2]}/{sha}.json.gz"


def contract_path(sha):
    return f"contracts/{sha}.json"


def manifest_path(moment):
    return f"manifest/{moment.astimezone(UTC):%Y/%m/%d}.jsonl"


def state_path(source_id):
    return f"state/{source_id}.json"


def encode_line(line):
    return json.dumps(line, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


@dataclass
class Capture:
    entry: dict
    contract_sha256: str
    skipped: str | None = None
    requested_at: datetime | None = None
    fetched_at: datetime | None = None
    attempts: int = 0
    http_status: int | None = None
    etag: str | None = None
    last_modified: str | None = None
    body: bytes | None = None
    error: str | None = None
    validation: dict | None = None
    next_attempt_at: datetime | None = None
    suspended: bool = False

    @property
    def source_id(self):
        return self.entry["id"]

    @property
    def outcome(self):
        if self.requested_at is None:
            return "skipped"
        if self.body is not None and self.validation and self.validation["status"] in ("ok", "stale"):
            return "fetched"
        return "failed"


def plan_sources(registry):
    """Applique les mêmes conditions que le worker local : source activée, qualifiée, URL qualifiée."""
    scope = collection_scope(registry)
    planned = []
    for src in registry["sources"]:
        if src.get("id") not in VALIDATED_SOURCES:
            continue
        entry = {**src, "collection_scope": scope}
        reason = None
        if not src.get("enabled") or src.get("qualification_status") != "qualified":
            reason = "disabled"
        elif src.get("qualified_url") != src.get("url") or not str(src.get("url")).startswith("https://"):
            reason = "unqualified_url"
        planned.append((entry, reason))
    return planned


def blocked_reason(state, now, spacing):
    if state.get("suspended"):
        return "suspended"
    not_before = parse_utc(state.get("not_before"))
    if not_before and now < not_before:
        return "not_before"
    last = parse_utc(state.get("last_requested_at"))
    if last and now - last < spacing:
        return "min_interval"
    return None


def validate(capture):
    scope = capture.entry["collection_scope"]
    try:
        batch, sites, stale = parse_batch(capture.body, scope["site_ids"], capture.fetched_at)
    except InvalidBatch as exc:
        return {"status": "invalid", "error": str(exc)}
    return {"status": "stale" if stale else "ok", "error": None,
            "provider_batch_at": utc_text(batch.msssUpdatedAt), "provider_data_at": utc_text(batch.dataUpdatedAt),
            "provider_stale": batch.stale, "sites": len(sites)}


def collect_source(entry, reason, state, client_factory, clock, sleep, max_attempts=MAX_ATTEMPTS):
    """Une requête par ressource, avec au plus `max_attempts` essais espacés d'au moins
    `min_interval_seconds` (ou du Retry-After s'il est plus long)."""
    capture = Capture(entry=entry, contract_sha256=contract_hash(entry))
    spacing = timedelta(seconds=int(entry.get("min_interval_seconds") or 300))
    capture.skipped = reason or blocked_reason(state, clock(), spacing)
    if capture.skipped:
        return capture
    for attempt in range(1, max_attempts + 1):
        meta = {}
        capture.attempts = attempt
        capture.requested_at = clock()
        capture.next_attempt_at = capture.requested_at + INTERVAL
        wait = None
        try:
            body = fetch(client_factory(), entry["url"], meta)
        except httpx.HTTPStatusError as exc:
            received = clock()
            code = exc.response.status_code
            capture.error = f"http_{code}"
            if code in SUSPEND_CODES:
                capture.suspended, capture.next_attempt_at = True, None
            elif code == 429 or 500 <= code < 600:
                later = retry_after(exc.response.headers.get("Retry-After"), received)
                capture.next_attempt_at = max(capture.next_attempt_at, later)
                wait = max(spacing, later - received)
        except httpx.TransportError as exc:
            capture.error = type(exc).__name__
            wait = spacing
        except httpx.HTTPError as exc:
            capture.error = type(exc).__name__
        except InvalidBatch as exc:
            capture.error = str(exc)
        else:
            capture.body, capture.error = body, None
        capture.fetched_at = clock()
        capture.http_status = meta.get("http_status")
        capture.etag, capture.last_modified = meta.get("etag"), meta.get("last_modified")
        if wait is None or attempt == max_attempts or wait > MAX_IN_RUN_WAIT:
            break
        sleep(wait.total_seconds())
    if capture.body is not None:
        capture.validation = validate(capture)
        if capture.validation["status"] == "invalid":
            capture.error = capture.validation["error"]
    return capture


def manifest_line(capture, run_id, started_at, code_version):
    line = {
        "v": MANIFEST_VERSION, "run_id": run_id, "run_started_at": utc_text(started_at),
        "collected_by": COLLECTED_BY, "code_version": code_version, "source_id": capture.source_id,
        "url": capture.entry["url"], "outcome": capture.outcome, "skip_reason": capture.skipped,
        "requested_at": utc_text(capture.requested_at), "fetched_at": utc_text(capture.fetched_at),
        "attempts": capture.attempts, "http_status": capture.http_status, "etag": capture.etag,
        "last_modified": capture.last_modified, "sha256": None, "size": None, "path": None, "stored": False,
        "contract_sha256": capture.contract_sha256, "validation": capture.validation,
        "next_attempt_at": utc_text(capture.next_attempt_at), "error": capture.error,
    }
    return line


def next_state(capture, run_id):
    not_before = capture.next_attempt_at
    if not_before is not None and not_before <= capture.requested_at + INTERVAL:
        not_before = None
    return {"source_id": capture.source_id, "last_requested_at": utc_text(capture.requested_at),
            "not_before": utc_text(not_before), "suspended": capture.suspended,
            "reason": capture.error if capture.suspended or not_before else None,
            "http_status": capture.http_status, "run_id": run_id}


def readme(captures):
    attributions = sorted({c.entry.get("attribution", "") for c in captures} - {""})
    licences = sorted({c.entry.get("license_url", "") for c in captures} - {""})
    return "\n".join([
        "# Archive en ligne Fluxivance",
        "",
        "Branche orpheline alimentée par le workflow `collecte` de la branche principale, toutes les 15 minutes.",
        "Elle contient uniquement des indicateurs publics agrégés par installation, sans donnée personnelle.",
        "",
        "## Source et licence",
        "",
        *attributions,
        "",
        "Licence des données : CC BY 4.0 (" + ", ".join(licences) + ").",
        "Les fichiers sous `raw/` sont les réponses reçues, compressées en gzip sans autre modification.",
        "Ce dépôt n'est affilié ni au MSSS ni à Temps aux Urgences, qui ne l'approuvent pas.",
        "",
        "## Contenu",
        "",
        "- `raw/<source>/<xx>/<sha256>.json.gz` : réponse valide, nommée par le SHA-256 du contenu décompressé.",
        "- `raw/<source>/quarantine/<xx>/<sha256>.json.gz` : réponse refusée par la validation du schéma.",
        "- `contracts/<sha256>.json` : entrée du registre des sources et périmètre utilisés pour la capture.",
        "- `manifest/AAAA/MM/JJ.jsonl` : une ligne par exécution et par ressource, en ajout seulement.",
        "- `state/<source>.json` : dernier appel, suspension et prochaine tentative permise.",
        "",
        "Format et import local : `infra/COLLECTE_EN_LIGNE.md` sur la branche principale.",
        "",
    ]).encode("utf-8")


def build_changes(store, captures, run_id, started_at, code_version):
    """Fichiers à écrire sur la base actuelle de l'archive. Recalculé après chaque refus de poussée."""
    changes = {}
    if not store.exists("README.md"):
        changes["README.md"] = readme(captures)
    if not store.exists(".gitattributes"):
        # Aucune conversion de fin de ligne : les empreintes portent sur les octets exacts.
        changes[".gitattributes"] = b"* -text\n"
    lines = []
    for capture in captures:
        line = manifest_line(capture, run_id, started_at, code_version)
        if capture.requested_at is not None:
            cpath = contract_path(capture.contract_sha256)
            if not store.exists(cpath):
                changes[cpath] = (json.dumps(capture.entry, ensure_ascii=False, sort_keys=True, indent=2)
                                  + "\n").encode("utf-8")
            changes[state_path(capture.source_id)] = (json.dumps(next_state(capture, run_id), indent=2)
                                                      + "\n").encode("utf-8")
        if capture.body is not None:
            sha = digest(capture.body)
            path = raw_path(capture.source_id, sha, quarantine=capture.validation["status"] == "invalid")
            stored = path not in changes and not store.exists(path)
            if stored:
                changes[path] = gzip.compress(capture.body, mtime=0)
            line.update(sha256=sha, size=len(capture.body), path=path, stored=stored)
        lines.append(line)
    mpath = manifest_path(started_at)
    previous = store.read(mpath) or b""
    if previous and not previous.endswith(b"\n"):
        previous += b"\n"
    changes[mpath] = previous + b"".join(encode_line(line) + b"\n" for line in lines)
    return changes, lines


class GitError(RuntimeError):
    pass


class PushRejected(GitError):
    pass


class DirectoryStore:
    """Archive dans un répertoire ordinaire, pour les essais locaux et les tests."""

    def __init__(self, root):
        self.root = Path(root)

    def prepare(self):
        self.root.mkdir(parents=True, exist_ok=True)

    def close(self):
        pass

    def exists(self, path):
        return (self.root / path).is_file()

    def read(self, path):
        target = self.root / path
        return target.read_bytes() if target.is_file() else None

    def publish(self, changes, message):
        for path, data in changes.items():
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, target)
        return None


class GitStore:
    """Branche d'un dépôt distant manipulée par les commandes de bas niveau de Git.

    Le clone est nu, de profondeur 1 et sans blobs : seuls les arbres de la dernière
    version sont transférés, et les rares fichiers lus le sont à la demande."""

    def __init__(self, remote, branch="archive", parent=None, partial=True, env=None):
        self.remote, self.branch, self.parent, self.partial = remote, branch, parent, partial
        self.env = dict(os.environ if env is None else env)
        self.dir = None
        self.base = None

    def git(self, *args, data=None, extra_env=None, in_repo=True):
        command = ["git", *(["-C", str(self.dir)] if in_repo else []), *args]
        proc = subprocess.run(command, input=data, capture_output=True, timeout=GIT_TIMEOUT,
                              env={**self.env, **(extra_env or {})})
        if proc.returncode:
            detail = proc.stderr.decode("utf-8", "replace").strip()[-300:]
            raise GitError(f"git {args[0]} ({proc.returncode}): {detail}")
        return proc.stdout

    def prepare(self):
        self.close()
        if self.parent:
            Path(self.parent).mkdir(parents=True, exist_ok=True)
        self.dir = Path(tempfile.mkdtemp(prefix="archive-", dir=self.parent))
        heads = self.git("ls-remote", "--heads", self.remote, "refs/heads/" + self.branch, in_repo=False)
        if heads.strip():
            options = ["--filter=blob:none"] if self.partial else []
            self.git("clone", "--quiet", "--bare", "--depth", "1", "--single-branch", "--branch", self.branch,
                     *options, self.remote, str(self.dir), in_repo=False)
            self.base = self.git("rev-parse", "--verify", f"refs/heads/{self.branch}^{{commit}}").decode().strip()
        else:
            self.git("init", "--quiet", "--bare", str(self.dir), in_repo=False)
            self.git("remote", "add", "origin", self.remote)
            self.base = None

    def close(self):
        if self.dir is not None:
            shutil.rmtree(self.dir, ignore_errors=True)
            self.dir = None

    def exists(self, path):
        if self.base is None:
            return False
        return bool(self.git("ls-tree", "--name-only", self.base, "--", path).strip())

    def read(self, path):
        if not self.exists(path):
            return None
        return self.git("cat-file", "blob", f"{self.base}:{path}")

    def publish(self, changes, message):
        index = {"GIT_INDEX_FILE": str(self.dir / "collecte.index")}
        self.git("read-tree", *([self.base] if self.base else ["--empty"]), extra_env=index)
        entries = []
        for path, data in sorted(changes.items()):
            blob = self.git("hash-object", "-w", "--stdin", data=data).decode().strip()
            entries.append(f"100644 {blob}\t{path}\n")
        self.git("update-index", "--index-info", data="".join(entries).encode(), extra_env=index)
        tree = self.git("write-tree", "--missing-ok", extra_env=index).decode().strip()
        identity = {"GIT_AUTHOR_NAME": BOT_NAME, "GIT_AUTHOR_EMAIL": BOT_EMAIL,
                    "GIT_COMMITTER_NAME": BOT_NAME, "GIT_COMMITTER_EMAIL": BOT_EMAIL}
        parents = ["-p", self.base] if self.base else []
        commit = self.git("commit-tree", tree, *parents, "-m", message, extra_env=identity).decode().strip()
        try:
            self.git("push", "--quiet", "origin", f"{commit}:refs/heads/{self.branch}")
        except GitError as exc:
            raise PushRejected(str(exc)) from exc
        return commit


def load_state(store, source_id):
    data = store.read(state_path(source_id))
    return json.loads(data) if data else {}


def run(registry, store, client_factory, run_id, code_version=None, clock=None, sleep=time.sleep,
        max_attempts=MAX_ATTEMPTS, push_attempts=PUSH_ATTEMPTS):
    clock = clock or (lambda: datetime.now(UTC))
    started_at = clock()
    message = f"Collecte {started_at:%Y-%m-%dT%H:%MZ}"
    try:
        # L'archive doit être joignable avant toute requête à la source.
        store.prepare()
        captures = [collect_source(entry, reason, load_state(store, entry["id"]), client_factory,
                                   clock, sleep, max_attempts)
                    for entry, reason in plan_sources(registry)]
        for attempt in range(1, push_attempts + 1):
            if attempt > 1:
                # Rejeu des ajouts de l'exécution sur la nouvelle tête de la branche.
                sleep(5 * 2 ** (attempt - 2))
                store.prepare()
            changes, lines = build_changes(store, captures, run_id, started_at, code_version)
            try:
                commit = store.publish(changes, message)
            except PushRejected:
                if attempt == push_attempts:
                    raise
                continue
            return captures, lines, commit
    finally:
        store.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/sources.yaml"))
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--remote", help="URL du dépôt dont la branche reçoit l'archive")
    target.add_argument("--out-dir", type=Path, help="Répertoire local, pour un essai sans Git")
    parser.add_argument("--branch", default="archive")
    parser.add_argument("--work-dir", type=Path, help="Répertoire parent du clone temporaire")
    parser.add_argument("--run-id", help="Identifiant de l'exécution (par défaut : local-<instant UTC>)")
    parser.add_argument("--max-attempts", type=int, default=MAX_ATTEMPTS, choices=(1, 2, 3))
    args = parser.parse_args(argv)
    now = datetime.now(UTC)
    run_id = args.run_id or "local-" + now.strftime("%Y%m%dT%H%M%SZ")
    try:
        registry = json.loads(args.config.read_text(encoding="utf-8"))
        store = DirectoryStore(args.out_dir) if args.out_dir else GitStore(args.remote, args.branch, args.work_dir)
        captures, lines, commit = run(registry, store, lambda: httpx.AsyncClient(timeout=15), run_id,
                                      os.environ.get("GITHUB_SHA"), max_attempts=args.max_attempts)
    except (GitError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"at": utc_text(datetime.now(UTC)), "run_id": run_id, "status": "archive_failed",
                          "error": type(exc).__name__, "detail": str(exc)[-300:]}), flush=True)
        return 2
    summary = [{key: line[key] for key in ("source_id", "outcome", "skip_reason", "http_status", "error",
                                            "sha256", "size", "stored")} for line in lines]
    print(json.dumps({"at": utc_text(datetime.now(UTC)), "run_id": run_id, "commit": commit,
                      "resources": summary}, ensure_ascii=False), flush=True)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        for line in lines:
            if line["outcome"] == "failed":
                print(f"::warning::{line['source_id']} : {line['error']}", flush=True)
    # Une suspension demande une décision humaine : l'exécution est signalée en échec.
    return 3 if any(capture.suspended for capture in captures) else 0


if __name__ == "__main__":
    raise SystemExit(main())
