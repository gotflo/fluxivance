"""Mesurer l'assistant sous dix questions simultanées (T18) : premier événement, réponse finale, mémoire vidéo.

  python -m scripts.load_agent --url http://127.0.0.1:8190 --out reports/agent/charge.json

Dix tournures que les règles seules ne comprennent pas, donc confiées au modèle local, partent en même temps. Chaque tour
est suivi d'une pause. À lancer sur un service local, jamais sur le site en ligne.
"""
import argparse
import json
import statistics
import subprocess
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

QUESTIONS = (
    "ya tu foule rendu là à La Baie", "pourriez-vous m'éclairer sur le remplissage des civières à Jonquière",
    "à Chicoutimi, ça ressemble à quoi côté monde présent", "l'achalandage à Jonquière hier soir, ça donnait quoi",
    "vos chiffres d'avance, on peut s'y fier", "ça va grossir l'attente à La Baie dans trois heures",
    "laquelle des trois places déborde le plus de civières", "ça a tu slacké à Chicoutimi depuis vendredi midi",
    "Which hospital has the most people waiting", "le congé qui s'en vient, c'est lequel",
)


def ask(url, question):
    started, first, kinds, final = time.perf_counter(), None, [], None
    with httpx.Client(timeout=60, trust_env=False) as client, client.stream(
            "POST", f"{url}/api/v1/assistant/query", json={"question": question},
            headers={"Accept": "text/event-stream"}) as reply:
        event = None
        for line in reply.iter_lines():
            if line.startswith("event: "):
                event = line[7:]
                kinds.append(event)
                first = first or time.perf_counter() - started
            elif line.startswith("data: ") and event in ("done", "error"):
                final = json.loads(line[6:])
    return {"question": question, "first": first, "total": time.perf_counter() - started, "end": kinds[-1] if kinds else None,
            "status": final.get("status") if final else None, "mode": final.get("mode") if final else None}


def video_memory():
    try:
        reply = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=10, check=True)
        return int(reply.stdout.split()[0])
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def spread(values):
    values = sorted(values)
    return {"médiane": round(statistics.median(values), 3), "p95": round(values[round(0.95 * (len(values) - 1))], 3),
            "max": round(values[-1], 3)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", required=True)
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    alone = [ask(args.url, question) for question in QUESTIONS]
    rows, memory = [], []
    for _ in range(args.rounds):
        with ThreadPoolExecutor(len(QUESTIONS)) as pool:
            pending = [pool.submit(ask, args.url, question) for question in QUESTIONS]
            time.sleep(1)
            memory.append(video_memory())
            rows += [task.result() for task in pending]
        time.sleep(1)
    report = {
        "simultanées": len(QUESTIONS), "tours": args.rounds,
        "une à la fois": {"premier événement (s)": spread([r["first"] for r in alone]),
                          "réponse finale (s)": spread([r["total"] for r in alone])},
        "dix à la fois": {"premier événement (s)": spread([r["first"] for r in rows]),
                          "réponse finale (s)": spread([r["total"] for r in rows])},
        "issues": dict(Counter(f"{r['end']}, {r['status']}, {r['mode']}" for r in rows)),
        "mémoire vidéo utilisée (Mio)": max((m for m in memory if m is not None), default=None),
    }
    text = json.dumps(report, ensure_ascii=False, indent=1)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
