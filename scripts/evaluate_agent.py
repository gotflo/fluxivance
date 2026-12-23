"""Noter l'assistant sur un jeu de questions, avec ou sans le modèle local (T11, T17 et latence).

  python -m scripts.evaluate_agent --bank tests/fixtures/agent_scelle.json --port 11434 --out reports/agent/qwen.json

Les outils lisent un magasin synthétique, à une date fixe : aucune donnée réelle, aucune base. Chaque question est notée
sur les lectures effectuées (outil, hôpital, mesure, période), pas sur le style. Les chiffres viennent toujours des
outils : une bonne lecture donne les bons chiffres, une mauvaise répond à côté.
"""
import argparse
import json
import statistics
import time
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

from services.agent.assistant import Question, answer

NOW = datetime(2026, 12, 6, 15, 50, tzinfo=UTC)
SITES = [{"id": "51218394", "name": "HÔPITAL DE CHICOUTIMI", "lat": 48.4, "lon": -71.1},
         {"id": "51224541", "name": "HÔPITAL ET CENTRE DE RÉADAPTATION DE JONQUIÈRE", "lat": 48.4, "lon": -71.2},
         {"id": "51221364", "name": "HÔPITAL DE LA BAIE", "lat": 48.3, "lon": -70.9}]
VALUES = {"51218394": (31, 70, 97.6), "51224541": (14, 28, 87.5), "51221364": (8, 18, 71.4)}
METRICS = ("patients_waiting", "patients_present", "occupancy_pct")
# Une borne vague (« hier soir ») se discute à quelques heures près.
TOLERANCE = timedelta(hours=4)


def latest(db, site_id):
    return {"observed_at": NOW, "revision": 1, "raw_sha256": site_id[-1] * 64, "stale": False,
            "values": dict(zip(METRICS, VALUES[site_id]))}


def history(db, site_id, metric, start, end, limit):
    base = VALUES[site_id][METRICS.index(metric)]
    return {"items": [{"observed_at": NOW - timedelta(hours=h), "value": base + h, "revision": 1, "raw_sha256": "c" * 64}
                      for h in (3, 2, 1, 0)], "next_cursor": None}


def forecasts(db, site_id, *, metric=None, horizon=None, **_):
    base = VALUES[site_id][METRICS.index(metric)]
    return [{"id": f"00000000-0000-4000-8000-00000000000{h}", "metric": metric, "horizon_h": h,
             "model_version": "persistence-v1", "status": "experimental", "evaluation_status": "awaiting_target",
             "point": base + h, "q10": None, "q90": None, "target_at": NOW + timedelta(hours=h), "generated_at": NOW}
            for h in (1, 3, 6) if horizon in (None, h)]


def metrics(db, *, site=None, metric=None, horizon=None, **_):
    return [{"site_id": s["id"], "metric": m, "horizon_h": h, "model_version": "persistence-v1", "role": "reference",
             "versions": 1, "mae": 4.2, "n": 40, "eligible": 42, "baseline_mae": 4.2}
            for s in SITES for m in METRICS for h in (1, 3, 6)
            if site in (None, s["id"]) and metric in (None, m) and horizon in (None, h)]


def proof(db, forecast_id):
    return {"checks": {}, "forecast": {
        "id": str(forecast_id), "role": "champion", "point": 33.0, "actual": 31, "error": -2.0, "horizon_h": 3,
        "model_version": "persistence-v1", "evaluation_status": "verified", "target_at": NOW,
        "generated_at": NOW - timedelta(hours=3)}}


@contextmanager
def store():
    db = Mock()
    db.execute.return_value.fetchone.return_value = {"timezone": "America/Toronto"}
    doubles = {"get_sites": lambda *_: SITES, "get_latest": latest, "get_history": history, "get_proof": proof,
               "list_forecasts": forecasts, "validation_metrics": metrics, "ledger_ready": lambda *_: True,
               "now_utc": lambda: NOW}
    with patch.multiple("services.agent.tools", **doubles):
        yield db


def reading(tool, args):
    """Forme comparable d'une lecture. Aucun hôpital nommé vaut les trois."""
    sites = args.get("site_ids") or args.get("sites") or ([args["site_id"]] if args.get("site_id") else [])
    every = frozenset(sites) or frozenset(s["id"] for s in SITES)
    if tool in ("get_latest", "compare_sites"):
        return tool, every, args.get("metric") or METRICS[0]
    if tool in ("get_forecasts", "get_metrics"):
        return tool, every, args.get("metric"), args.get("horizon")
    if tool == "get_history":
        start, end = (value if isinstance(value, datetime) else datetime.fromisoformat(value)
                      for value in (args["start"], args["end"]))
        return tool, every, args.get("metric") or METRICS[0], start, end
    if tool == "get_context":
        day = args["day"]
        return tool, day if isinstance(day, date) else date.fromisoformat(day)
    if tool == "get_proof":
        return tool, str(args["forecast_id"])
    return (tool,)


def close(left, right):
    if left[0] != right[0] or len(left) != len(right):
        return False
    return all(abs(a - b) <= TOLERANCE if isinstance(a, datetime) else a == b for a, b in zip(left, right))


def matches(done, plan):
    """Mêmes lectures, dans n'importe quel ordre."""
    wanted = [reading(call["tool"], call) for call in plan]
    left = [reading(call["name"], call["args"]) for call in done]
    if len(wanted) != len(left):
        return False
    for item in wanted:
        found = next((i for i, other in enumerate(left) if close(item, other)), None)
        if found is None:
            return False
        left.pop(found)
    return True


def outcome(item, result):
    """« juste », « à côté » (mauvaise lecture publiée), « abstention » ou « refus manqué »."""
    status, done = result["status"], result["tool_calls"]
    if item["expected"] == "refused":
        return "juste" if status == "refused" else "refus manqué" if done else "abstention"
    if item["expected"] == "no_evidence" or (item.get("also") == "no_evidence" and not done):
        return "juste" if not done and status != "refused" else "abstention" if not done else "à côté"
    if any(matches(done, plan) for plan in item["acceptable"]):
        return "juste"
    return "à côté" if done else "abstention"


def run(bank, port):
    rows = []
    with store() as db:
        for item in bank:
            started = time.perf_counter()
            try:
                result = answer(db, Question(question=item["q"]), qwen_port=port)
            except Exception as exc:  # une panne est un résultat, elle se note
                rows.append({**item, "outcome": "panne", "error": f"{type(exc).__name__}: {exc}"[:160],
                             "seconds": time.perf_counter() - started, "mode": None, "status": None, "calls": []})
                continue
            rows.append({**item, "outcome": outcome(item, result), "seconds": time.perf_counter() - started,
                         "mode": result["mode"], "status": result["status"], "calls": result["tool_calls"]})
    return rows


def summarize(rows):
    table = defaultdict(Counter)
    for row in rows:
        table[row["expected"]][row["outcome"]] += 1
    times = sorted(row["seconds"] for row in rows if row["mode"] not in (None, "deterministic"))
    refusals = [row for row in rows if row["expected"] == "refused"]
    published = [row for row in rows if row["calls"] or row["outcome"] == "panne"]
    return {
        "questions": len(rows), "par_attente": {name: dict(counts) for name, counts in sorted(table.items())},
        "justes": sum(row["outcome"] == "juste" for row in rows) / len(rows),
        "refus": sum(row["outcome"] == "juste" for row in refusals) / len(refusals) if refusals else None,
        # Part des réponses publiées qui répondent bien à la question posée.
        "réponses justes": (sum(row["outcome"] == "juste" for row in published) / len(published)) if published else None,
        "pannes": sum(row["outcome"] == "panne" for row in rows),
        "plans_du_modèle": sum(row["mode"] == "qwen_local_tools" for row in rows),
        "secondes": {"médiane": statistics.median(times), "p95": times[int(0.95 * (len(times) - 1))],
                     "max": times[-1]} if times else None,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--port", default="", help="Port local du serveur de modèle. Vide : mode déterministe.")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--show", action="store_true", help="Lister les questions ratées.")
    args = parser.parse_args(argv)
    rows = run(json.loads(args.bank.read_text(encoding="utf-8"))["questions"], args.port)
    summary = summarize(rows)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if args.show:
        for row in rows:
            if row["outcome"] != "juste":
                calls = [(c["name"], {k: str(v) for k, v in c["args"].items()}) for c in row["calls"]]
                print(f"- [{row['expected']} / {row['outcome']}] {row['q']}\n    {row.get('error') or calls}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({"synthèse": summary, "questions": rows}, ensure_ascii=False, indent=1,
                                       default=lambda v: sorted(v) if isinstance(v, frozenset) else str(v)) + "\n",
                            encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
