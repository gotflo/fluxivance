"""Refaire chaque prévision du registre à partir des captures brutes et comparer les empreintes (F23).

  python -m scripts.reconstruct_forecasts --copy data/local/copies_vm/20261223T0317Z --out reports/...

Pour chaque prévision scellée, les relevés sont relus dans les fichiers d'origine, le contexte est reconstruit, le
modèle est rappelé et l'erreur recalculée. Rien n'est repris des valeurs de la base : elle ne sert qu'à dire quels
relevés, quel modèle et quels instants ont servi. La copie est restaurée dans une base jetable, lue seulement.
"""
import argparse
import bisect
import json
import math
import sys
import zlib
from collections import Counter
from datetime import UTC, datetime, timedelta
from functools import cached_property
from pathlib import Path

from psycopg.rows import dict_row

from ml.baselines.hospital import MODELS, predict
from packages.features.hospital import FEATURE_VERSION, METRICS, Observation, as_utc, assemble, digest, valid_value
from scripts.verify_archive import read_body
from services.collectors.hospital import collection_scope, parse_batch, reading_hash
from services.forecasting.ledger import seal
from services.validation.ledger import TOLERANCE, VERSION
from services.validation.ledger import seal as seal_evaluation

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "patient_quebec"
WEEK = timedelta(hours=168)
CLOSE = 1e-9
MAX_EXAMPLES = 40


def raw_readings(db, archive_root, default_scope, report):
    """Relevés relus dans les captures, par (site, lot, révision). Une révision naît quand les mesures changent."""
    readings, latest = {}, {}
    raws = db.execute("""SELECT r.id,r.sha256,r.uri,r.fetched_at,c.registry_entry
                         FROM raw_snapshot r LEFT JOIN source_contract c ON c.sha256=r.contract_sha256
                         WHERE r.source_id=%s ORDER BY r.fetched_at,r.id""", (SOURCE,)).fetchall()
    for raw in raws:
        scope = (raw["registry_entry"] or {}).get("collection_scope")
        sites = collection_scope(scope)["site_ids"] if scope else default_scope
        fetched = as_utc(raw["fetched_at"])
        try:
            batch, hospitals, stale = parse_batch(read_body(raw, archive_root), sites, fetched)
        except (ValueError, OSError, EOFError, zlib.error) as exc:
            report.note("captures", "illisible", id=raw["id"], erreur=type(exc).__name__)
            continue
        report.note("captures", "relue")
        for hospital in hospitals:
            key = (hospital.id, as_utc(batch.msssUpdatedAt))
            mark = reading_hash(hospital.emergency)
            revision, known = latest.get(key, (0, None))
            if known == mark:
                continue
            latest[key] = (revision + 1, mark)
            readings[(*key, revision + 1)] = {"known_at": fetched, "stale": stale, "flags": hospital.emergency.flags(),
                                              **{metric: getattr(hospital.emergency, metric) for metric in METRICS}}
    return readings


class Shelf:
    """Modèles rappelés par leur version, chacun ouvert et contrôlé une seule fois."""

    def __init__(self, root):
        self.root = root
        self.known = {}

    def predictor(self, version):
        if version not in self.known:
            self.known[version] = self._open(version)
        return self.known[version]

    def _open(self, version):
        # Importé ici : sans modèle appris au registre, LightGBM n'est pas nécessaire.
        from ml.classical import bundle

        class Loaded(bundle.Bundle):
            @cached_property
            def boosters(self):
                return {}

            def _booster(self, entry):
                if entry["name"] not in self.boosters:
                    self.boosters[entry["name"]] = super()._booster(entry)
                return self.boosters[entry["name"]]

        try:
            found = bundle.load(self.root / "lightgbm" / version)
        except bundle.BundleError as exc:
            if (self.root / "lightgbm" / version).is_dir():
                raise
            print(f"Modèle absent du poste : {version} ({exc})", file=sys.stderr)
            return None
        found.verify()
        return Loaded(found.path, found.version, found.manifest)


class Report:
    def __init__(self):
        self.counts = {part: Counter() for part in ("captures", "contextes", "prévisions", "évaluations")}
        self.examples = []

    def note(self, part, outcome, **details):
        self.counts[part][outcome] += 1
        if details and len(self.examples) < MAX_EXAMPLES:
            self.examples.append({"partie": part, "constat": outcome, **details})


def rebuild_contexts(db, readings, report):
    """Contexte de chaque prévision, refait depuis le brut. Seuls ceux à l'empreinte identique servent ensuite."""
    index, by_site = {}, {}
    for row in db.execute("""SELECT id,site_id,observed_at,revision,ingested_at FROM ed_observation
                             WHERE source_id=%s""", (SOURCE,)):
        key = (row["site_id"], as_utc(row["observed_at"]), row["revision"])
        if key in readings:
            index[row["id"]] = key
            by_site.setdefault(row["site_id"], []).append((*key[1:], row["id"], as_utc(row["ingested_at"])))
    for rows in by_site.values():
        rows.sort()
    contexts = {}
    for row in db.execute("SELECT * FROM feature_snapshot WHERE source_id=%s ORDER BY id", (SOURCE,)):
        site, metric = row["site_id"], row["metric"]
        origin, cutoff = as_utc(row["origin_at"]), as_utc(row["cutoff_at"])
        used = row["source_revision_ids"]
        if row["feature_version"] != FEATURE_VERSION:
            report.note("contextes", "autre version des variables", id=row["id"], version=row["feature_version"])
            continue
        if not all(number in index for number in used):
            report.note("contextes", "relevé introuvable dans le brut", id=row["id"])
            continue
        # Ce que la base savait au moment du calcul : dernière révision reçue de chaque lot de la semaine.
        known = {}
        week = by_site[site]
        for observed, revision, number, ingested in week[bisect.bisect_left(week, (origin - WEEK,)):]:
            if observed > origin:
                break
            if readings[site, observed, revision]["known_at"] <= cutoff and ingested <= cutoff:
                known[observed] = number
        if sorted(known.values()) != sorted(used):
            report.note("contextes", "choix des relevés différent", id=row["id"])
            continue
        history = []
        for number in used:
            _, observed, revision = index[number]
            reading = readings[index[number]]
            history.append(Observation(number, observed, reading["known_at"], revision, reading[metric],
                                       reading["flags"], reading["stale"]))
        snapshot = assemble(SOURCE, site, metric, origin, cutoff, sorted(history, key=lambda r: r.observed_at))
        if digest(snapshot) != row["sha256"]:
            report.note("contextes", "empreinte différente", id=row["id"])
            continue
        report.note("contextes", "identique")
        contexts[row["id"]] = snapshot
    return index, contexts


def answer(snapshot, generated, horizon, version, shelf):
    if version in MODELS:
        point, reason = predict(snapshot, generated, horizon, version)
        return point, None, None, reason
    model = shelf.predictor(version)
    if model is None:
        raise LookupError(version)
    found, reason = model.predict(snapshot, generated, horizon)
    return (None, None, None, reason) if reason else (found.q50, found.q10, found.q90, None)


def same(left, right):
    return left == right or (None not in (left, right) and math.isclose(left, right, rel_tol=CLOSE, abs_tol=CLOSE))


def rebuild_forecasts(db, contexts, shelf, report):
    for row in db.execute("SELECT * FROM forecast WHERE source_id=%s ORDER BY generated_at,id", (SOURCE,)):
        details = {"id": str(row["id"]), "modèle": row["model_version"]}
        snapshot = contexts.get(row["feature_id"])
        if snapshot is None:
            report.note("prévisions", "contexte non refait", **details)
            continue
        generated, horizon = as_utc(row["generated_at"]), row["horizon_h"]
        try:
            point, lower, upper, reason = answer(snapshot, generated, horizon, row["model_version"], shelf)
        except LookupError:
            report.note("prévisions", "modèle absent")
            continue
        baseline = predict(snapshot, generated, horizon, "persistence-v1")[0]

        def mark(point, lower, upper, baseline, reason):
            return seal(run_id=row["run_id"], context=digest(snapshot), generated_at=generated,
                        target_at=as_utc(row["origin_at"]) + timedelta(hours=horizon), horizon=horizon,
                        model=row["model_version"], point=point, lower=lower, upper=upper, baseline=baseline,
                        status="abstained" if reason else "experimental", reason=reason)

        # L'empreinte seule ne suffit pas : une valeur changée après coup sans toucher à l'empreinte doit se voir.
        rebuilt = [point, lower, upper, baseline, reason]
        stored = [row[key] for key in ("point", "q10", "q90", "baseline", "abstention_reason")]
        # La base rend 9.0 pour un entier 9 : à valeur égale, l'empreinte se recalcule sur la forme d'origine.
        sealed = [new if new == old else old for new, old in zip(rebuilt, stored)]
        if mark(*sealed) != row["sha256"] or reason != stored[-1] or not all(map(same, rebuilt[:-1], stored[:-1])):
            report.note("prévisions", "différente", **details, refait=rebuilt, inscrit=stored)
        elif rebuilt == stored:
            report.note("prévisions", "abstention identique" if reason else "identique")
        else:
            # Un autre processeur peut arrondir autrement la toute dernière décimale d'un modèle appris.
            report.note("prévisions", "même valeur, dernière décimale différente")


def rebuild_evaluations(db, index, readings, report):
    """Erreur de chaque échéance vérifiée, refaite depuis le brut. Les autres états sont comparés par leur empreinte."""
    for row in db.execute("""SELECT e.*,f.site_id,f.metric,f.generated_at,f.target_at,f.point,f.q10,f.q90
                             FROM evaluation e JOIN forecast f ON f.id=e.forecast_id
                             WHERE f.source_id=%s ORDER BY e.id""", (SOURCE,)):
        details = {"id": row["id"], "prévision": str(row["forecast_id"])}
        actual = delta = error = covered = None
        if row["evaluator_version"] != VERSION:
            report.note("évaluations", "autre version de l'évaluateur", **details)
            continue
        if row["status"] == "verified":
            key = index.get(row["observation_id"])
            reading = readings.get(key)
            if reading is None:
                report.note("évaluations", "relevé introuvable dans le brut", **details)
                continue
            target, generated = as_utc(row["target_at"]), as_utc(row["generated_at"])
            actual, gap = reading[row["metric"]], key[1] - target
            if (key[0] != row["site_id"] or not valid_value(actual, reading["flags"], row["metric"])
                    or abs(gap) > TOLERANCE or not generated < reading["known_at"] <= as_utc(row["matched_at"])):
                report.note("évaluations", "relevé non recevable", **details)
                continue
            delta, error = gap.total_seconds(), row["point"] - actual
            covered = row["q10"] <= actual <= row["q90"] if row["q10"] is not None else None
        mark = seal_evaluation(row["status"], row["reason"], row["observation_id"], actual, delta, error, covered)
        if mark != row["sha256"] or [actual, delta, error, covered] != [
                row[key] for key in ("actual", "delta_seconds", "error", "covered")]:
            report.note("évaluations", "différente", **details)
        else:
            report.note("évaluations", "identique" if row["status"] == "verified" else "état sans relevé, identique")


ACCEPTED = {"relue", "identique", "abstention identique", "état sans relevé, identique",
            "même valeur, dernière décimale différente"}
INCOMPLETE = {"modèle absent"}


def reconstruct(db, archive_root, model_root, default_scope):
    report = Report()
    with db.cursor(row_factory=dict_row) as cursor:
        readings = raw_readings(cursor, archive_root, default_scope, report)
        index, contexts = rebuild_contexts(cursor, readings, report)
        rebuild_forecasts(cursor, contexts, Shelf(model_root), report)
        rebuild_evaluations(cursor, index, readings, report)
    found = {outcome for counts in report.counts.values() for outcome in counts}
    empty = not report.counts["prévisions"]
    status = ("FAIL" if found - ACCEPTED - INCOMPLETE else "INCOMPLET" if empty or found & INCOMPLETE else "PASS")
    return {"statut": status, "relevés": len(readings),
            **{part: dict(sorted(counts.items())) for part, counts in report.counts.items()},
            "exemples": report.examples}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--copy", type=Path, required=True, help="Copie rapportée par scripts.cloud.fetch_backup.")
    parser.add_argument("--models", type=Path, default=ROOT / "data/models")
    parser.add_argument("--out", type=Path, help="Fichier JSON à écrire.")
    args = parser.parse_args(argv)
    from scripts.check_archive_restore import restored

    scope = json.loads((ROOT / "config/archive_legacy_scope.json").read_bytes())
    bundle = args.copy / "bundle"
    with restored(bundle / "fluxivance.dump") as db:
        result = reconstruct(db, bundle, args.models, collection_scope(scope)["site_ids"])
    result = {"sauvegarde": args.copy.name, "contrôlé_le": datetime.now(UTC).isoformat(timespec="seconds"), **result}
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return int(result["statut"] == "FAIL")


if __name__ == "__main__":
    raise SystemExit(main())
