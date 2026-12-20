"""Apprentissage de service : modèles LightGBM appris sur tout l'historique disponible, puis mis en paquet.

Exemples :
  python -m ml.classical.train --synthetic --out DOSSIER
  python -m ml.classical.train --archives boussole=A.csv github=B.csv --database --allow-real-data

`--database` ajoute les relevés de la base désignée par les variables PG* (lecture seule). Un relevé n'est retenu que
s'il était connu à `--until`, dans sa révision d'alors : un paquet peut ainsi être rejoué à une date passée sans
voir la suite. Les archives historiques étiquettent chaque lot à l'heure pile (le lot de 04 h 50 y porte 04 h 00) ;
les relevés de la base sont donc ramenés à l'heure pile avant la réunion.

Même recette que le comparatif G6 : arrêt anticipé, puis calibration, sur le dernier quart de l'historique, et
réapprentissage sur le tout. Avant de rendre la main, le paquet est relu et ses prévisions comparées à celles des
modèles en mémoire.
"""
import argparse
import hashlib
import json
import math
import subprocess
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from ml.baselines.hospital import HORIZONS
from ml.classical import bundle
from ml.classical.boosting import QuantileBoosting, features
from ml.evaluation.backtest import context_window, hourly_grid
from ml.evaluation.run_backtest import SITES, merge_points, parse_archive, read_points, synthetic_series
from packages.features.hospital import METRICS, as_utc, digest, observations, valid_value

SOURCE = "patient_quebec"
SERVICE = Path("data/models/lightgbm")
CONTEXT = 168
TRAIN_SHARE = 0.75
# Les archives n'ont pas d'heure de première disponibilité : délai prudent entre l'heure du lot et sa diffusion.
PUBLICATION = timedelta(hours=2)


def splits(size, purge):
    """Trois quarts pour apprendre, un quart pour l'arrêt anticipé et la calibration, sans plage de test."""
    start = int(size * TRAIN_SHARE)
    return range(0, max(0, start - purge)), range(start, size)


def floor_hour(stamp):
    return stamp.replace(minute=0, second=0, microsecond=0)


def database_points(db, site, metric, until, source=SOURCE):
    """Relevés connus à `until`, à l'heure pile. Une valeur périmée ou incohérente reste un trou."""
    points = {}
    for row in observations(db, source, site, metric, datetime(2000, 1, 1, tzinfo=UTC), until, until):
        usable = not row.stale and valid_value(row.value, row.flags, metric)
        hour = floor_hour(row.observed_at)
        if usable or hour not in points:
            points[hour] = float(row.value) if usable else None
    return points


def real_series(archives, db, until):
    """Séries par (site, mesure), archives et base réunies heure par heure comme dans le comparatif.

    Rend aussi, pour chaque série, les heures présentes dans plusieurs origines et celles où elles se contredisent :
    un décalage d'horaire entre les archives et la base s'y verrait aussitôt.
    """
    zone = ZoneInfo("America/Toronto")
    result, overlaps = {}, {}
    for metric in sorted(METRICS):
        parts = []
        for fmt, path in archives:
            points, _ = read_points(path, fmt, metric, SITES, zone)
            parts.append({site: {t: v for t, v in values.items() if t + PUBLICATION <= until}
                          for site, values in points.items()})
        if db is not None:
            parts.append({site: database_points(db, site, metric, until) for site in SITES})
        merged, stats = merge_points(parts, SITES)
        for site, values in merged.items():
            if values:
                result[site, metric] = hourly_grid(values.items(), site=site, metric=metric)
                overlaps[site, metric] = stats[site]
    return result, overlaps


def fit(series, horizons, learner=None):
    """Modèles par (site, mesure, horizon). Un horizon sans assez d'historique n'a pas de modèle."""
    learner = learner or QuantileBoosting()
    fitted = {}
    for (site, metric), values in sorted(series.items()):
        train, validation = splits(len(values.values), max(horizons))
        if len(train) == 0 or len(validation) < 2:
            continue
        for horizon in horizons:
            model = learner.fit_horizon(values, train, validation, horizon, CONTEXT)
            if model is not None:
                fitted[site, metric, horizon] = model
    return fitted


def check(path, series, fitted):
    """Relit le paquet et vérifie qu'il prévoit comme les modèles en mémoire, au dernier relevé observé."""
    opened = bundle.load(path)
    for (site, metric, horizon), model in fitted.items():
        values = series[site, metric]
        origin = max(i for i, v in enumerate(values.values) if v is not None)
        window = context_window(values.values, origin, CONTEXT)
        expected = model.predict([features(window, horizon, values.at(origin))], [window[-1]])[0]
        found = opened.compute(opened.entries[site, metric, horizon], window, values.at(origin))
        if not all(math.isclose(getattr(found, q), getattr(expected, q), rel_tol=1e-9, abs_tol=1e-9)
                   for q in ("q10", "q50", "q90")):
            raise bundle.BundleError("reloaded_model_differs")
    return opened


def _code():
    """Commit du code d'apprentissage ; `modified` signale un arbre de travail non validé."""
    try:
        run = {"cwd": Path(__file__).parent, "capture_output": True, "text": True, "check": True, "timeout": 30}
        commit = subprocess.run(["git", "rev-parse", "HEAD"], **run).stdout.strip()
        return {"commit": commit, "modified": bool(subprocess.run(["git", "status", "--porcelain"], **run).stdout)}
    except (OSError, subprocess.SubprocessError):
        return {"commit": None, "modified": None}


def _instant(text):
    return as_utc(datetime.fromisoformat(text))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--archives", nargs="+", type=parse_archive, default=[], metavar="FORMAT=CHEMIN")
    parser.add_argument("--database", action="store_true", help="Ajouter les relevés de la base (variables PG*)")
    parser.add_argument("--synthetic", action="store_true", help="Série synthétique étiquetée, sans donnée réelle")
    parser.add_argument("--until", type=_instant, help="Instant ISO 8601 avec fuseau ; par défaut, maintenant")
    parser.add_argument("--horizons", default="1,3,6")
    parser.add_argument("--allow-real-data", action="store_true")
    parser.add_argument("--allow-modified-code", action="store_true",
                        help="Essai : apprendre sans que le code soit validé dans Git")
    parser.add_argument("--out", type=Path, help=f"Par défaut {SERVICE}, sauf avec --synthetic")
    args = parser.parse_args(argv)
    horizons = tuple(sorted({int(h) for h in args.horizons.split(",")}))
    if not set(horizons) <= set(HORIZONS):
        parser.error("Horizons hors du protocole V6.")
    if args.synthetic == bool(args.archives or args.database):
        parser.error("Choisir --synthetic, ou des données réelles avec --archives et --database.")
    if not args.synthetic and not args.allow_real_data:
        parser.error("Données réelles : ajouter --allow-real-data après décision explicite.")
    if args.synthetic and args.out is None:
        parser.error("Un paquet synthétique ne va pas dans le répertoire du service : choisir --out.")
    code = _code()
    if not args.synthetic and code["modified"] and not args.allow_modified_code:
        parser.error("Code non validé dans Git : le paquet ne désignerait pas le code qui l'a produit. "
                     "Valider d'abord, ou ajouter --allow-modified-code pour un essai.")
    now = datetime.now(UTC)
    until = args.until or now
    if until > now:
        parser.error("--until est dans le futur.")

    started = time.perf_counter()
    overlaps = {}
    if args.synthetic:
        series = {(site, s.metric): s for site, s in synthetic_series().items()}
    elif args.database:
        import psycopg

        with psycopg.connect(options="-c default_transaction_read_only=on -c timezone=UTC") as db:
            series, overlaps = real_series(args.archives, db, until)
    else:
        series, overlaps = real_series(args.archives, None, until)
    fitted = fit(series, horizons)
    if not fitted:
        raise SystemExit("Historique insuffisant : aucun modèle appris.")
    files = []
    for fmt, path in args.archives:
        with open(path, "rb") as stream:
            files.append({"format": fmt, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()})
    provenance = {
        "kind": "synthetic" if args.synthetic else "real", "code": code, "archives": files,
        "database": args.database,
        "series": [{"site": s.site, "metric": s.metric, "start": s.start.isoformat(),
                    "end": s.at(len(s.values) - 1).isoformat(), "hours": len(s.values),
                    "observed": sum(v is not None for v in s.values),
                    **overlaps.get(key, {}),
                    "sha256": digest([s.start.isoformat(), list(s.values)])} for key, s in sorted(series.items())],
    }
    path = bundle.write(args.out or SERVICE, fitted, data_until=until, context=CONTEXT, provenance=provenance)
    opened = check(path, series, fitted)
    missing = [f"{site} {metric} +{h} h" for site, metric in sorted(series) for h in horizons
               if (site, metric, h) not in fitted]
    print(json.dumps({
        "version": opened.version, "path": str(path), "models": len(fitted), "sans_modele": missing,
        "bytes": sum(p.stat().st_size for p in path.iterdir()), "seconds": round(time.perf_counter() - started, 1),
        "series": [{k: v for k, v in s.items() if k != "sha256"} for s in provenance["series"]],
    }, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
