"""Contrôle en ligne de l'archive : revue G1 sur une base reconstruite depuis la branche `archive`.

Le workflow `controle` importe la branche dans une base PostgreSQL 16 jetable, puis appelle ce
module. La base est lue en lecture seule avec le rôle du collecteur, par la même fonction que
`scripts/verify_archive.py`. Le résultat est publié dans la même branche :

- `controle/etat.json` : rapport complet du dernier contrôle ;
- `controle/ETAT.md` : résumé lisible depuis la page du dépôt ;
- `controle/historique.jsonl` : une ligne par contrôle, en ajout seulement.

Le contrôle ne dépend d'aucun poste : seules les captures de la collecte en ligne y figurent.
Sur la VM, le même module écrit dans `data/local/controle` la revue de la base en service, qui
réunit le collecteur de la VM et les captures importées depuis la branche (`--out-dir`).
"""
import argparse
import json
import os
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from psycopg import IsolationLevel
from psycopg.rows import dict_row

from scripts.verify_archive import ROLE, utc_text, verify
from services.collectors.online import DirectoryStore, GitError, GitStore, PushRejected

REPORT = "controle/etat.json"
SUMMARY = "controle/ETAT.md"
HISTORY = "controle/historique.jsonl"
PUSH_ATTEMPTS = 4
README_SECTION = (
    "\n## Contrôle en ligne\n\n"
    "Le workflow `controle` reconstruit une base jetable à partir de cette branche et vérifie la couverture "
    "de G1. Résumé : `controle/ETAT.md`. Rapport complet : `controle/etat.json`. "
    "Historique, une ligne par contrôle : `controle/historique.jsonl`.\n"
)
STATUS_LABELS = {"INCOMPLET": "INCOMPLET", "À_REVOIR": "À revoir", "PRÊT_POUR_REVUE": "Prêt pour la revue"}
POINT_LABELS = {
    "couverture_horaire": "heures sans lot ou sans valeur sur les 168 de la fenêtre",
    "echeances_de_collecte_manquees": "échéances de 15 minutes manquées",
    "absence_de_lot_frais": "aucun lot frais du fournisseur",
    "source_inactive": "source inactive",
    "acces_suspendu": "accès local suspendu",
    "acces_en_ligne_suspendu": "accès en ligne suspendu",
}
MEASURES = ("batch", "occupancy_pct", "patients_waiting", "patients_present")
REGISTRY = Path(__file__).resolve().parents[1] / "config/sources.yaml"


def moment(value):
    """Instant ISO 8601 en UTC, affiché à la minute."""
    if not value:
        return "aucun"
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


def batch_hours(report):
    return {site: hours["batch"]["covered_hours"] for site, hours in report["g1"]["site_hours"].items()}


def value_hours(report):
    """Heures avec une valeur, par site et par mesure. Un lot reçu peut arriver sans nombre de patients."""
    return {site: {name: hours[name]["covered_hours"] for name in MEASURES[1:] if name in hours}
            for site, hours in report["g1"]["site_hours"].items()}


def g1_decision(path=REGISTRY):
    """Référence de la décision qui a ouvert la porte des prévisions, sinon None."""
    try:
        settings = json.loads(path.read_text(encoding="utf-8")).get("forecasting") or {}
    except (OSError, ValueError):
        return None
    return settings.get("g1_decision") if settings.get("enabled") is True else None


def history_line(report, run_id, code_version, import_code):
    g1, latest = report["g1"], report.get("latest_readable_snapshot") or {}
    line = {
        "v": 1,
        "at": report["as_of"]["at"],
        "run_id": run_id,
        "code_version": code_version,
        "import_code": import_code,
        "integrity": report["integrity"]["status"],
        "g1": g1["status"],
        "review_points": g1["review_points"],
        "missed_intervals": g1["polling"]["missed_intervals"],
        "batch_hours": batch_hours(report),
        "value_hours": value_hours(report),
        "expected_hours": g1["job_hours"]["expected_hours"],
        "online_runs": (report.get("online_runs") or {}).get("counts", {}),
        "raw_snapshots": report["raw_snapshots"],
        "latest_received_at": latest.get("received_at"),
        "latest_provider_batch_at": latest.get("provider_batch_at"),
    }
    return (json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


SCOPES = {
    "branche": ("# État de l'archive en ligne",
                "La base est reconstruite à partir de cette branche seulement : seules les captures de la collecte "
                "en ligne y figurent."),
    "service": ("# État de la base en service",
                "Base de la VM : captures de son collecteur et captures importées depuis la branche archive."),
}


def summary(report, names, run_id, code_version, import_code, scope="branche", decision=None):
    title, origin = SCOPES[scope]
    g1, latest = report["g1"], report.get("latest_readable_snapshot") or {}
    runs = (report.get("online_runs") or {}).get("counts", {})
    points = [POINT_LABELS.get(p, p) for p in g1["review_points"]] or ["aucun"]
    status = STATUS_LABELS.get(g1["status"], g1["status"])
    accepted = decision is not None and g1["status"] != "FAIL"
    rows = [
        ("Statut G1", f"Accepté par décision ({decision})" if accepted else status),
        *([("Résultat du calcul", status)] if accepted else []),
        ("Points à surveiller" if accepted else "Points de revue", " ; ".join(points)),
        ("Fenêtre examinée", f"du {moment(g1['start_utc'])} au {moment(g1['end_exclusive_utc'])}"),
        ("Échéances de 15 minutes manquées", str(g1["polling"]["missed_intervals"])),
        ("Exécutions en ligne importées", ", ".join(f"{k} {v}" for k, v in sorted(runs.items())) or "aucune"),
        ("Captures brutes", f"{report['raw_snapshots']} ; intégrité {report['integrity']['status']} "
                            f"({report['integrity'].get('verified_distinct_gzip', 0)} gzip relus)"),
        ("Dernière capture reçue", moment(latest.get("received_at"))),
        ("Dernier lot du fournisseur", moment(latest.get("provider_batch_at"))),
        ("Import de la branche", "complet" if import_code == 0 else f"lignes à reprendre (code {import_code})"),
    ]
    expected = g1["job_hours"]["expected_hours"]
    lines = [
        title,
        "",
        f"Contrôle du {moment(report['as_of']['at'])}, exécution `{run_id}`, code `{(code_version or 'local')[:7]}`.",
        origin,
        "",
        "| Élément | Valeur |",
        "| --- | --- |",
        *[f"| {label} | {value} |" for label, value in rows],
        "",
        f"## Heures couvertes par site, sur {expected}",
        "",
        "| Site | Établissement | Heures avec un lot | Occupation | Patients en attente | Patients présents |",
        "| --- | --- | --- | --- | --- | --- |",
        *[f"| {site} | {names.get(site, 'inconnu')} | " + " | ".join(
            str(hours[name]["covered_hours"]) if name in hours else "non compté" for name in MEASURES) + " |"
          for site, hours in sorted(g1["site_hours"].items())],
        "",
        "Les trois dernières colonnes comptent les heures avec une valeur : un lot peut arriver sans nombre de patients.",
        "",
        "La décision G1 est une revue humaine documentée ; ce contrôle ne l'ouvre ni ne la ferme.",
        "",
    ]
    return "\n".join(lines).encode("utf-8")


def read_report(connect=psycopg.connect):
    options = "-c default_transaction_read_only=on -c timezone=UTC -c search_path=public,pg_catalog"
    with connect(user=ROLE, options=options, connect_timeout=10, row_factory=dict_row) as db:
        db.isolation_level = IsolationLevel.REPEATABLE_READ
        db.read_only = True
        report = verify(db)
        names = {row["id"]: row["name"] for row in db.execute("SELECT id,name FROM site ORDER BY id")}
    return report, names


def changes_for(store, report_bytes, summary_bytes, line):
    previous = store.read(HISTORY) or b""
    if previous and not previous.endswith(b"\n"):
        previous += b"\n"
    changes = {REPORT: report_bytes, SUMMARY: summary_bytes, HISTORY: previous + line}
    readme = store.read("README.md")
    if readme is not None and b"controle/ETAT.md" not in readme:
        changes["README.md"] = readme.rstrip(b"\n") + b"\n" + README_SECTION.encode("utf-8")
    return changes


def publish(store, report_bytes, summary_bytes, line, message, attempts=PUSH_ATTEMPTS, sleep=time.sleep):
    try:
        for attempt in range(1, attempts + 1):
            if attempt > 1:
                sleep(5 * 2 ** (attempt - 2))
            store.prepare()
            try:
                return store.publish(changes_for(store, report_bytes, summary_bytes, line), message)
            except PushRejected:
                if attempt == attempts:
                    raise
    finally:
        store.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--remote", help="URL du dépôt dont la branche reçoit le contrôle")
    target.add_argument("--out-dir", type=Path, help="Répertoire local, pour un essai sans Git")
    parser.add_argument("--branch", default="archive")
    parser.add_argument("--work-dir", type=Path, help="Répertoire parent du clone temporaire")
    parser.add_argument("--run-id", help="Identifiant de l'exécution (par défaut : local-<instant UTC>)")
    parser.add_argument("--import-code", type=int, default=0, help="Code de sortie de l'import qui précède")
    parser.add_argument("--code-version", help="Commit du code exécuté (par défaut : GITHUB_SHA)")
    parser.add_argument("--scope", choices=sorted(SCOPES), default="branche",
                        help="Base contrôlée : reconstruite depuis la branche, ou base en service de la VM")
    args = parser.parse_args(argv)
    run_id = args.run_id or "local-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    code_version = args.code_version or os.environ.get("GITHUB_SHA")
    try:
        report, names = read_report()
    except (ValueError, OSError, psycopg.Error) as exc:
        print(json.dumps({"status": "BLOCKED", "error": type(exc).__name__,
                          "sqlstate": getattr(exc, "sqlstate", None)}), flush=True)
        return 2
    report_bytes = (json.dumps(report, default=utc_text, ensure_ascii=False, indent=2, allow_nan=False)
                    + "\n").encode("utf-8")
    report = json.loads(report_bytes)
    summary_bytes = summary(report, names, run_id, code_version, args.import_code, args.scope, g1_decision())
    line = history_line(report, run_id, code_version, args.import_code)
    store = DirectoryStore(args.out_dir) if args.out_dir else GitStore(args.remote, args.branch, args.work_dir)
    try:
        commit = publish(store, report_bytes, summary_bytes, line, f"Contrôle {moment(report['as_of']['at'])}")
    except (GitError, OSError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"status": "publication_failed", "error": type(exc).__name__,
                          "detail": str(exc)[-300:]}), flush=True)
        return 2
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write(summary_bytes.decode("utf-8"))
    print(json.dumps({"g1": report["g1"]["status"], "integrity": report["integrity"]["status"],
                      "batch_hours": batch_hours(report), "commit": commit}, ensure_ascii=False), flush=True)
    return int(report["integrity"]["status"] == "FAIL")


if __name__ == "__main__":
    raise SystemExit(main())
