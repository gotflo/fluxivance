"""Contrôler l'archive hospitalière locale sans écrire dans PostgreSQL."""
import argparse
import gzip
import hashlib
import json
import re
import zlib
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
from psycopg import IsolationLevel
from psycopg.rows import dict_row

from services.collectors.hospital import collection_scope, contract_hash, parse_batch, reading_hash


ROOT = Path(__file__).resolve().parents[1]
SOURCE = "patient_quebec"
ROLE = "fluxivance_worker"
HOUR = timedelta(hours=1)
WEEK = timedelta(days=7)
POLL_INTERVAL = timedelta(minutes=15)
TARGETS = ("patients_waiting", "patients_present", "occupancy_pct")
JOB_UPDATES = {"finished_at", "status", "rows", "error_code", "http_status", "raw_id", "next_attempt_at"}


def utc_text(value):
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    raise TypeError(type(value).__name__)


def gap_ranges(expected, available):
    """La borne de fin de chaque intervalle UTC est exclusive."""
    ranges = []
    for hour in sorted(expected - available):
        if ranges and ranges[-1]["end_exclusive_utc"] == hour:
            ranges[-1]["end_exclusive_utc"] = hour + HOUR
        else:
            ranges.append({"start_utc": hour, "end_exclusive_utc": hour + HOUR})
    return {"expected_hours": len(expected), "covered_hours": len(expected & available),
            "missing_hours": len(expected - available), "gaps_utc": ranges}


def floor_hour(value):
    return value.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


def missed_polls(logs, now):
    """Compte les intervalles entiers écoulés après l'échéance enregistrée, reprise comprise.

    `logs` peut réunir le journal local et les exécutions en ligne importées, triés par début."""
    gaps = []
    window_start = now - WEEK
    for index, job in enumerate(logs):
        due = job["next_attempt_at"]
        following = logs[index + 1] if index + 1 < len(logs) else None
        until = following["started_at"] if following else now
        if due is None or until <= window_start:
            continue
        if due < window_start:
            due += ((window_start - due) // POLL_INTERVAL) * POLL_INTERVAL
            if due < window_start:
                due += POLL_INTERVAL
        count = (until - due) // POLL_INTERVAL
        if count > 0:
            gaps.append({"after_job_id": job["id"], "journal": job.get("journal", "local"),
                         "first_due_utc": due, "until_utc": until,
                         "resumed": following is not None, "missed_intervals": count})
    return {"start_utc": window_start, "end_utc": now, "interval_minutes": 15,
            "missed_intervals": sum(gap["missed_intervals"] for gap in gaps), "gaps": gaps}


def online_journal_present(db):
    # Table créée par la migration 0005, résolue selon le search_path de la connexion.
    return db.execute("SELECT to_regclass('online_run') IS NOT NULL AS present").fetchone()["present"]


def privileges(db):
    tables = ("site", "raw_snapshot", "ed_observation", "source_contract", "job_run", "source", "territory")
    if online_journal_present(db):
        tables += ("online_run",)
    rows = db.execute("""
        SELECT c.relname AS name,
               has_table_privilege(current_user,c.oid,'SELECT') AS readable,
               has_table_privilege(current_user,c.oid,'INSERT') AS insert_all,
               has_any_column_privilege(current_user,c.oid,'INSERT') AS insert_any,
               has_table_privilege(current_user,c.oid,'DELETE') AS delete_any,
               has_table_privilege(current_user,c.oid,'TRUNCATE') AS truncate_any,
               ARRAY(SELECT a.attname::text FROM pg_attribute a WHERE a.attrelid=c.oid
                     AND a.attnum>0 AND NOT a.attisdropped
                     AND has_column_privilege(current_user,c.oid,a.attnum,'UPDATE')
                     ORDER BY a.attname) AS update_columns
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='public' AND c.relname=ANY(%s) ORDER BY c.relname
    """, (list(tables),)).fetchall()
    errors = []
    for row in rows:
        table = row["name"]
        writable = table not in ("source", "territory")
        allowed_updates = JOB_UPDATES if table == "job_run" else set()
        if (not row["readable"] or row["insert_all"] != writable or row["insert_any"] != writable
                or row["delete_any"] or row["truncate_any"] or set(row["update_columns"]) != allowed_updates):
            errors.append(table)
    errors.extend(sorted(set(tables) - {row["name"] for row in rows}))
    return {"status": "FAIL" if errors else "PASS", "tables": rows, "unexpected": errors}


def read_body(raw, root=ROOT):
    sha = raw["sha256"]
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("sha256_format")
    relative = Path("data/archive") / SOURCE / sha[:2] / (sha + ".json.gz")
    if raw["uri"].replace("\\", "/") != relative.as_posix():
        raise ValueError("uri_inattendue")
    file = (root / relative).resolve()
    if not file.is_relative_to((root / "data/archive" / SOURCE).resolve()):
        raise ValueError("uri_hors_archive")
    with gzip.open(file, "rb") as handle:
        # Même taille maximale que le contrat du collecteur.
        body = handle.read(2 * 1024 * 1024 + 1)
    if len(body) > 2 * 1024 * 1024 or hashlib.sha256(body).hexdigest() != sha:
        raise ValueError("sha256_ou_taille_invalide")
    return body


def online_runs(db):
    """Exécutions de la collecte en ligne importées (migration 0005), ou None avant celle-ci."""
    if not online_journal_present(db):
        return None
    return db.execute("""SELECT id,requested_at AS started_at,fetched_at AS finished_at,status,rows,
        http_status,raw_id,CASE WHEN isfinite(next_attempt_at) THEN next_attempt_at END AS next_attempt_at,
        'en_ligne' AS journal FROM online_run WHERE source_id=%s ORDER BY requested_at NULLS FIRST,id""",
                      (SOURCE,)).fetchall()


def verify(db, archive_root=ROOT, database="fluxivance", role=ROLE):
    context = db.execute("""SELECT transaction_timestamp() AS at, current_database() AS database,
        current_user AS db_role, current_setting('transaction_read_only') AS read_only,
        current_setting('transaction_isolation') AS isolation""").fetchone()
    if context["database"] != database or context["db_role"] != role or context["read_only"] != "on":
        raise ValueError("connexion_inattendue")
    now = context["at"]
    registry = json.loads((ROOT / "config/sources.yaml").read_bytes())
    ids = collection_scope(registry)["site_ids"]
    legacy_scope = collection_scope(json.loads((ROOT / "config/archive_legacy_scope.json").read_bytes()))
    db_sites = db.execute("SELECT id FROM site WHERE source_id=%s ORDER BY id", (SOURCE,)).fetchall()
    rights = privileges(db)
    logs = db.execute("""SELECT id,started_at,finished_at,status,rows,http_status,raw_id,
        CASE WHEN isfinite(next_attempt_at) THEN next_attempt_at END AS next_attempt_at,
        'local' AS journal FROM job_run WHERE source_id=%s ORDER BY started_at,id""", (SOURCE,)).fetchall()
    online = online_runs(db)
    # Une tentative est un appel effectif à la source, par le worker local ou par la collecte en ligne.
    # Les exécutions en ligne sans requête (espacement, suspension) n'en sont pas.
    attempts = sorted(logs + [run for run in online or () if run["started_at"] is not None],
                      key=lambda job: (job["started_at"], job["journal"], job["id"]))
    raws = db.execute("""SELECT r.*,c.registry_entry,c.source_id AS contract_source
        FROM raw_snapshot r LEFT JOIN source_contract c ON c.sha256=r.contract_sha256
        WHERE r.source_id=%s ORDER BY r.fetched_at,r.id""", (SOURCE,)).fetchall()
    observations = db.execute("SELECT * FROM ed_observation WHERE source_id=%s ORDER BY id",
                              (SOURCE,)).fetchall()
    failures = Counter()
    examples = []

    def flag(reason, **key):
        failures[reason] += 1
        if len(examples) < 40:
            examples.append(dict(check=reason, **key))

    linked = defaultdict(list)
    for obs in observations:
        linked[obs["raw_id"]].append(obs)
    if rights["unexpected"]:
        flag("privileges_worker")
    raw_ids = {r["id"] for r in raws}
    for invalid in sorted(linked.keys() - raw_ids):
        flag("lien_brut_autre_source", raw_id=invalid)
    jobs = defaultdict(list)
    for job in attempts:
        if job["raw_id"] is not None:
            jobs[job["raw_id"]].append(job)
            if job["raw_id"] not in raw_ids:
                flag("journal_brut_autre_source", job_id=job["id"], journal=job["journal"])
        elif job["status"] in ("ok", "stale"):
            flag("journal_sans_brut", job_id=job["id"], journal=job["journal"])
        if job["started_at"] > now or (job["finished_at"] and not job["started_at"] <= job["finished_at"] <= now):
            flag("horloge_journal", job_id=job["id"], journal=job["journal"])

    revisions = {}
    observed_hours = {site: defaultdict(set) for site in ids}
    verified_hashes = set()
    legacy = []
    initial_scope_ids = []
    historical_sites = set()
    scoped_contract_seen = False
    first_contract_id = min((r["id"] for r in raws if r["contract_sha256"] is not None), default=None)
    latest = None
    manifest = hashlib.sha256()
    for raw in raws:
        raw_id = raw["id"]
        fetched = raw["fetched_at"]
        entry = raw["registry_entry"]
        manifest.update(f"{raw_id} {utc_text(fetched)} {raw['sha256']}\n".encode())
        if raw["contract_sha256"] is None:
            legacy.append(raw_id)
            if first_contract_id is not None and raw_id > first_contract_id:
                flag("contrat_absent_apres_activation", raw_id=raw_id)
        else:
            if (not isinstance(entry, dict) or raw["contract_source"] != SOURCE
                    or contract_hash(entry) != raw["contract_sha256"]
                    or entry.get("id") != SOURCE or entry.get("qualification_status") != "qualified"
                    or entry.get("enabled") is not True or entry.get("qualified_url") != entry.get("url")):
                flag("contrat_source", raw_id=raw_id)
        try:
            if isinstance(entry, dict) and "collection_scope" in entry:
                if not isinstance(entry["collection_scope"], dict):
                    raise ValueError("perimetre_du_contrat_invalide")
                scope = collection_scope(entry["collection_scope"])
                scoped_contract_seen = True
            else:
                initial_scope_ids.append(raw_id)
                if scoped_contract_seen:
                    flag("perimetre_absent_apres_activation", raw_id=raw_id)
                scope = legacy_scope
            body = read_body(raw, archive_root)
            batch, sites, stale = parse_batch(body, scope["site_ids"], fetched)
        except (ValueError, OSError, EOFError, zlib.error) as exc:
            flag("brut_illisible_ou_invalide", raw_id=raw_id, error=type(exc).__name__)
            continue
        verified_hashes.add(raw["sha256"])
        historical_sites.update(scope["site_ids"])
        if (raw["http_status"] != 200 or raw["schema_version"] != batch.schemaVersion or fetched > now
                or raw["provider_fetched_at"] != batch.dataUpdatedAt or raw["provider_stale"] != batch.stale
                or raw["stale_at_fetch"] != stale):
            flag("metadonnees_brut", raw_id=raw_id)
        actual = {o["site_id"]: o for o in linked[raw_id]}
        if len(actual) != len(linked[raw_id]):
            flag("double_lien_site", raw_id=raw_id)
        for site in sites:
            key = (site.id, batch.msssUpdatedAt)
            old = revisions.get(key)
            fingerprint = reading_hash(site.emergency)
            if old and old[1] == fingerprint:
                continue
            revision = old[0] + 1 if old else 1
            revisions[key] = (revision, fingerprint)
            obs = actual.pop(site.id, None)
            if obs is None:
                flag("revision_absente", raw_id=raw_id, site=site.id)
                continue
            if (obs["revision"] != revision or obs["observed_at"] != batch.msssUpdatedAt
                    or obs["measure_sha256"] != fingerprint or set(obs["quality_flags"]) != set(site.emergency.flags())
                    or any(obs[k] != v for k, v in site.emergency.model_dump().items())):
                flag("revision_divergente", raw_id=raw_id, site=site.id)
            if obs["known_at"] != fetched or not obs["observed_at"] <= fetched <= obs["ingested_at"] <= now:
                flag("horloge_observation", raw_id=raw_id, site=site.id)
        for site in actual:
            flag("revision_superflue", raw_id=raw_id, site=site)
        attached = jobs[raw_id]
        if (len(attached) != 1 or attached[0]["status"] != ("stale" if stale else "ok")
                or attached[0]["http_status"] != 200 or attached[0]["rows"] != len(linked[raw_id])
                or not attached[0]["finished_at"] or not attached[0]["started_at"] <= fetched <= attached[0]["finished_at"]):
            flag("lien_journal_capture", raw_id=raw_id)
        latest = {"raw_id": raw_id, "sha256": raw["sha256"], "received_at": fetched,
                  "provider_batch_at": batch.msssUpdatedAt, "provider_stale": batch.stale,
                  "stale_at_fetch": stale, "provider_age_at_fetch_seconds": (fetched-batch.msssUpdatedAt).total_seconds(),
                  "seconds_since_receipt": (now-fetched).total_seconds(),
                  "provider_age_as_of_check_seconds": (now-batch.msssUpdatedAt).total_seconds(),
                  "stale_as_of_check": batch.stale or now-batch.msssUpdatedAt > timedelta(minutes=120)}

    if historical_sites != {row["id"] for row in db_sites}:
        flag("site_catalogue")
    # La dernière révision de chaque minute de lot détermine les cibles disponibles.
    for obs in sorted(observations, key=lambda o: o["revision"]):
        site_id, stamp = obs["site_id"], obs["observed_at"]
        if site_id not in observed_hours or revisions.get((site_id, stamp), (0,))[0] != obs["revision"]:
            continue
        hour = floor_hour(stamp)
        observed_hours[site_id]["batch"].add(hour)
        for metric in TARGETS:
            if obs[metric] is not None:
                observed_hours[site_id][metric].add(hour)
    end = floor_hour(now)
    expected = {end - n*HOUR for n in range(1,169)}
    received = {floor_hour(r["fetched_at"]) for r in raws}
    logged = {floor_hour(j["started_at"]) for j in attempts}
    first_run = attempts[0]["started_at"] if attempts else None
    old_enough = first_run is not None and now-first_run >= WEEK
    started_hours = {h for h in expected if first_run and h >= floor_hour(first_run)}
    intervals = [(b["started_at"]-a["started_at"]).total_seconds() for a,b in zip(attempts,attempts[1:])]
    site_coverage = {s: {m: gap_ranges(expected, v[m]) for m in ("batch", *TARGETS)}
                     for s,v in observed_hours.items()}
    missing_site_hours = any(item["missing_hours"] for site in site_coverage.values() for item in site.values())
    schedule = missed_polls(attempts, now)
    review_points = []
    if expected - received or expected - logged or missing_site_hours:
        review_points.append("couverture_horaire")
    if schedule["missed_intervals"]:
        review_points.append("echeances_de_collecte_manquees")
    if latest is None or latest["stale_as_of_check"]:
        review_points.append("absence_de_lot_frais")
    entry = next((s for s in registry["sources"] if s["id"] == SOURCE), {})
    if not entry.get("enabled") or entry.get("qualification_status") != "qualified":
        review_points.append("source_inactive")
    if logs and logs[-1]["status"] == "suspended":
        review_points.append("acces_suspendu")
    online_attempts = [job for job in attempts if job["journal"] == "en_ligne"]
    if online_attempts and online_attempts[-1]["status"] == "suspended":
        review_points.append("acces_en_ligne_suspendu")
    status = "INCOMPLET"
    if failures:
        status = "FAIL"
    elif old_enough:
        status = "À_REVOIR" if review_points else "PRÊT_POUR_REVUE"
    return {"as_of": context, "source": SOURCE, "configured_sites": ids, "registered_sites": db_sites,
            "integrity": {"status": "FAIL" if failures else "PASS" if raws else "NON_EXÉCUTÉ",
                          "failures": failures, "examples": examples, "verified_distinct_gzip": len(verified_hashes),
                          "manifest_sha256": manifest.hexdigest(), "snapshots_before_contract_link": legacy,
                          "snapshots_using_original_site_selection": initial_scope_ids},
            "worker_privileges": rights, "raw_snapshots": len(raws), "observation_revisions": len(observations),
            "latest_readable_snapshot": latest, "job_counts": Counter(j["status"] for j in logs),
            "online_runs": {"journal_available": online is not None,
                            "counts": Counter(run["status"] for run in online or ()),
                            "attempts": len(online_attempts)},
            "poll_intervals_seconds": {"count": len(intervals), "min": min(intervals, default=None),
                                       "max": max(intervals, default=None)},
            "g1": {"status": status, "review_points": review_points, "polling": schedule,
                   "first_job_started_at": first_run,
                   "last_job_started_at": attempts[-1]["started_at"] if attempts else None,
                   "elapsed_since_first_job_seconds": (now-first_run).total_seconds() if first_run else None,
                   "start_utc": end-WEEK, "end_exclusive_utc": end, "partial_current_hour_excluded": True,
                   "job_hours": gap_ranges(expected, logged), "receipt_hours": gap_ranges(expected, received),
                   "hours_in_window_before_first_job": len(expected-started_hours),
                   "receipt_hours_since_start_in_window": gap_ranges(started_hours, received),
                   "site_hours": site_coverage}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Répertoire pour une copie JSON horodatée")
    parser.add_argument("--require-review-ready", action="store_true",
                        help="Renvoyer 3 tant que G1 est incomplet ou à revoir")
    args = parser.parse_args()
    try:
        with psycopg.connect(host="127.0.0.1", hostaddr="127.0.0.1", port=55432, dbname="fluxivance",
                             user=ROLE, passfile=str(ROOT / "data/local/pgpass"), connect_timeout=5,
                             options="-c default_transaction_read_only=on -c timezone=UTC -c search_path=public,pg_catalog",
                             row_factory=dict_row) as db:
            db.isolation_level = IsolationLevel.REPEATABLE_READ
            db.read_only = True
            report = verify(db)
        code = int(report["integrity"]["status"] == "FAIL")
        if args.require_review_ready and not code and report["g1"]["status"] != "PRÊT_POUR_REVUE":
            code = 3
    except (ValueError, OSError, psycopg.Error) as exc:
        report = {"status": "BLOCKED", "error_class": type(exc).__name__,
                  "sqlstate": getattr(exc, "sqlstate", None)}
        code = 2
    payload = json.dumps(report, default=utc_text, ensure_ascii=False, indent=2, allow_nan=False)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        path = args.out / f"verification_archive_{stamp}.json"
        with path.open("x", encoding="utf-8") as stream:
            stream.write(payload + "\n")
        print(path)
    else:
        print(payload)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
