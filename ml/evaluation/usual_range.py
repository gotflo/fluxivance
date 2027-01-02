"""La fourchette « d'habitude » du site est-elle plus juste avec plus d'historique ?

  python -m ml.evaluation.usual_range --archives boussole=A.csv github=B.csv --site-url https://ADRESSE \
      --allow-real-data

Le site annonce qu'un jour sur deux, à la même heure, le chiffre tombe entre les quartiles des 30 derniers jours. Pour
chaque relevé depuis `--start`, la fourchette est refaite avec les seuls jours précédents, sur des fenêtres de
longueurs différentes, puis comparée au chiffre publié. Les relevés en direct viennent de l'API publique, les plus
anciens des archives qualifiées. Lecture seule : rien n'est écrit en base.
"""
import argparse
import json
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from ml.evaluation.backtest import block_bootstrap_ci
from ml.evaluation.run_backtest import SITES, merge_points, read_points

WINDOWS = {"14": 14, "30": 30, "60": 60, "90": 90, "tout": None}
SHOWN = "30"
METRICS = ("patients_waiting", "patients_present", "occupancy_pct")
# Comme le site : en dessous, aucune habitude n'est annoncée.
MIN_DAYS = 10


def usual_ranges(series, zone, start, windows=WINDOWS):
    """Pour chaque relevé depuis `start` : fourchette de chaque fenêtre, si toutes ont assez de jours.

    Rend des lignes (jour, {fenêtre: (dedans, largeur, erreur)}). L'erreur est la perte quantile des deux bornes :
    elle punit une fourchette trop étroite comme une fourchette trop large.
    """
    by_hour = defaultdict(dict)
    for stamp, value in series.items():
        if value is not None:
            local = stamp.astimezone(zone)
            by_hour[local.hour][local.date()] = value
    rows = []
    for days in by_hour.values():
        for day, value in days.items():
            if day < start:
                continue
            row = {}
            for name, length in windows.items():
                past = [v for d, v in days.items() if d < day and (length is None or (day - d).days <= length)]
                if len(past) < MIN_DAYS:
                    break
                low, high = np.quantile(past, (0.25, 0.75))
                loss = (max(0.25 * (value - low), 0.75 * (low - value))
                        + max(0.75 * (value - high), 0.25 * (high - value)))
                row[name] = (bool(low <= value <= high), float(high - low), float(loss))
            else:
                rows.append((day, row))
    return rows


def summarize(rows, windows=WINDOWS, shown=SHOWN):
    """Part des relevés dans la fourchette, largeur et erreur, puis gain sur la fenêtre affichée, par jour entier."""
    out = {}
    days = sorted({day for day, _ in rows})
    for name in windows:
        inside, width, loss = (np.array([row[name][i] for _, row in rows], dtype=float) for i in range(3))
        out[name] = {"n": len(rows), "inside": round(float(inside.mean()), 4), "width": round(float(width.mean()), 2),
                     "loss": round(float(loss.mean()), 4)}
        if name != shown:
            daily = {day: [] for day in days}
            for day, row in rows:
                daily[day].append(row[name][2] - row[shown][2])
            # Un jour chargé l'est à toutes ses heures : le tirage se fait par semaines de jours entiers.
            out[name]["loss_change_ci90"] = block_bootstrap_ci([float(np.mean(daily[d])) for d in days], block=7)
    return out


def live_points(base, site, metric):
    """Relevés publiés par le site, ramenés à l'heure pleine comme dans les archives."""
    points, cursor = {}, None
    while True:
        query = {"metric": metric, "limit": 1000, **({"cursor": cursor} if cursor else {})}
        url = f"{base.rstrip('/')}/api/v1/sites/{site}/history?{urllib.parse.urlencode(query)}"
        with urllib.request.urlopen(url, timeout=30) as response:
            page = json.load(response)
        for item in page["items"]:
            points[datetime.fromisoformat(item["observed_at"]).replace(minute=0, second=0)] = item["value"]
        cursor = page["next_cursor"]
        if not cursor:
            return points


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--archives", nargs="+", required=True, metavar="FORMAT=CHEMIN")
    parser.add_argument("--site-url", required=True)
    parser.add_argument("--start", type=date.fromisoformat, default=date(2026, 11, 10))
    parser.add_argument("--timezone", default="America/Toronto")
    parser.add_argument("--allow-real-data", action="store_true")
    args = parser.parse_args()
    if not args.allow_real_data:
        parser.error("Données réelles : ajouter --allow-real-data.")
    zone = ZoneInfo(args.timezone)
    sources = [(name, Path(path)) for name, path in (item.split("=", 1) for item in args.archives)]
    report = {"start": args.start.isoformat(), "metrics": {}}
    for metric in METRICS:
        merged, _ = merge_points([read_points(path, fmt, metric, SITES, zone)[0] for fmt, path in sources], SITES)
        rows = []
        for site in SITES:
            live = live_points(args.site_url, site, metric)
            common = [t for t in live if live[t] is not None and merged[site].get(t) is not None]
            if any(live[t] != merged[site][t] for t in common):
                raise SystemExit(f"{site}, {metric} : les archives et le site se contredisent.")
            rows += usual_ranges({**merged[site], **live}, zone, args.start)
        report["metrics"][metric] = summarize(rows)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
