"""Profiler hors ligne les bruts hospitaliers d'une exécution de l'audit V6."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo


TARGETS = ["patients_waiting", "patients_present", "occupancy_pct"]
METRICS = TARGETS + ["stretchers_functional", "stretchers_occupied", "over24h", "over48h",
                     "stay_ambulatory_h", "stay_stretcher_h"]
MIRROR = dict(zip(METRICS, ["patientsWaitingForPhysician", "patientsTotal", "occupancyPct",
    "functionalStretchers", "occupiedStretchers", "patientsOver24h", "patientsOver48h",
    "avgStayAmbulatoryHours", "avgStayStretcherHours"]))
BOUSSOLE = dict(zip(METRICS, ["waiting", "present", "occ_pct", "civ_fonct", "civ_occ",
                              "p24h", "p48h", "dms_amb_min", "dms_civ_min"]))
GITHUB = dict(zip(TARGETS, ["waiting", "present", "stretcher_occupancy_pct"]))
MSSS = dict(zip(METRICS[3:7], ["Nombre_de_civieres_fonctionnelles", "Nombre_de_civieres_occupees",
    "Nombre_de_patients_sur_civiere_plus_de_24_heures", "Nombre_de_patients_sur_civiere_plus_de_48_heures"]))
SOURCES = ["patient_quebec", "msss_stretchers", "msss_people", "boussole_archive",
           "boussole_sites", "github_archive", "github_sites"]
HOUR = timedelta(hours=1)
UTC = timezone.utc
COVERAGE_FIELDS = (
    "source_id", "site_id", "metric", "start_utc", "end_utc", "expected_hours", "valid_hours", "coverage",
    "duplicates", "missing", "known_at_quality", "time_basis", "absent_hours", "null_or_absent_metric_hours",
    "conflicting_hours", "ambiguous_local_rows_excluded", "min_value", "max_value", "zero_hours",
    "above_100_hours", "seasonal_valid_expected",
)


def value(raw, metric, unit_minutes=False):
    if raw is None or raw in ("", "pas d'information disponible"):
        return None
    if isinstance(raw, bool):
        raise ValueError("Booléen au lieu d'une mesure")
    try:
        number = Decimal(str(raw).replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError(f"Valeur inconnue pour {metric} : {raw!r}") from exc
    if not number.is_finite() or number < 0:
        raise ValueError(f"Mesure invalide pour {metric}")
    if metric not in ("occupancy_pct", "stay_ambulatory_h", "stay_stretcher_h"):
        if number != number.to_integral_value():
            raise ValueError(f"Compte fractionnaire pour {metric}")
        return int(number)
    return float(number / 60 if unit_minutes and metric.startswith("stay_") else number)


def unambiguous_utc(stamp, tz):
    if stamp.tzinfo is not None:
        return stamp.astimezone(UTC)
    first = stamp.replace(tzinfo=tz, fold=0)
    if first.utcoffset() != stamp.replace(tzinfo=tz, fold=1).utcoffset():
        return None
    return first.astimezone(UTC)


def season(stamp, tz):
    month = stamp.astimezone(tz).month
    return ("hiver", "printemps", "été", "automne")[(month % 12) // 3]


def iso(stamp):
    return stamp.isoformat().replace("+00:00", "Z")


def official_image(row):
    published = datetime.fromisoformat(row["Mise_a_jour"])
    column = next(key for key in row if key.startswith("Heure_de_l"))
    image = datetime.fromisoformat(f"{published.date()}T{row[column]}")
    return image if image <= published else image - timedelta(days=1)


def raw_time_and_metrics(source, row):
    if source == "patient_quebec":
        return row["instant"], row["emergency"], MIRROR
    if source.startswith("msss_"):
        mapping = MSSS.copy()
        if source == "msss_people":
            mapping.update(patients_waiting="Nombre_total_de_patients_en_attente_de_PEC",
                           patients_present="Nombre_total_de_patients_presents_a_lurgence",
                           stay_stretcher_h="DMS_sur_civiere", stay_ambulatory_h="DMS_ambulatoire")
        return official_image(row), row, mapping
    if source == "github_archive":
        return datetime.fromisoformat(row["ts_local"]), row, GITHUB
    return datetime.fromisoformat(row["ts"]), row, BOUSSOLE


def profile(source, rows, sites, tz, summary):
    referential = source.endswith("_sites")
    site_col = {"boussole_sites": "facility_id", "github_sites": "id", "patient_quebec": "id"}.get(
        source, "No_permis_installation" if source.startswith("msss_") else "facility_id")
    ids = Counter()
    sample = {}
    data = {site: defaultdict(list) for site in sites}
    ambiguous = Counter()
    bounds = []
    warnings = {site: Counter() for site in sites}
    for row in rows:
        site = row[site_col]
        ids[site] += 1
        if referential:
            if site in sites:
                sample[site] = row
            continue
        if site not in sites and source != "msss_people":
            continue
        stamp, fields, mapping = raw_time_and_metrics(source, row)
        instant = unambiguous_utc(stamp, tz)
        if instant is not None:
            bounds.append(instant)
        if site not in sites:
            continue
        if instant is None:
            ambiguous[site] += 1
            continue
        metrics = {k: value(fields[v], k, source == "boussole_archive") for k, v in mapping.items()}
        numerator, denominator = metrics.get("stretchers_occupied"), metrics.get("stretchers_functional")
        if denominator and numerator is not None:
            ratio = 100 * numerator / denominator
            if source.startswith("msss_"):
                metrics["occupancy_pct"] = ratio
            elif metrics.get("occupancy_pct") is not None and abs(metrics["occupancy_pct"] - ratio) > 0.500001:
                warnings[site]["occupation_ecart_ratio_superieur_a_0_5_point"] += 1
        if denominator == 0:
            warnings[site]["denominateur_nul"] += 1
        if metrics.get("patients_waiting") is not None and metrics.get("patients_present") is not None:
            if metrics["patients_waiting"] > metrics["patients_present"]:
                warnings[site]["attente_superieure_aux_presents"] += 1
        data[site][instant].append(metrics)
    summary.update(rows=sum(ids.values()), distinct_site_ids=len(ids.keys() - {""}),
                   no_site_id=ids[""], rows_by_pilot={s: ids[s] for s in sites},
                   validation_flags=warnings)
    if referential:
        summary.update(pilot_entries=sample, duplicate_ids=sum(n - 1 for n in ids.values() if n > 1))
        return [], data
    if not bounds:
        raise ValueError(f"Aucune date de référence pour {source}")
    start, end = min(bounds), max(bounds)
    count = int((end - start) / HOUR) + 1
    summary.update(start_utc=iso(start), end_utc=iso(end), ambiguous_local_rows=dict(ambiguous))
    expected = Counter(season(start + k * HOUR, tz) for k in range(count))
    coverage = []
    for site, by_time in data.items():
        applicable = set(TARGETS)
        for records in by_time.values():
            for point in records:
                applicable.update(point)
        for metric in [m for m in METRICS if m in applicable]:
            valid = []
            valid_by_season = Counter()
            nulls = conflicts = 0
            for instant, revisions in by_time.items():
                values = {r.get(metric) for r in revisions}
                if len(values) > 1:
                    conflicts += 1
                elif values == {None}:
                    nulls += 1
                else:
                    valid.append(values.pop())
                    valid_by_season[season(instant, tz)] += 1
            stamp_kind = ("miroir_lot" if source == "patient_quebec" else
                          "portrait_ministeriel" if source.startswith("msss_") else "heure_locale_archive")
            historical = source.endswith("_archive")
            coverage.append(dict(source_id=source, site_id=site, metric=metric,
                start_utc=iso(start), end_utc=iso(end), expected_hours=count, valid_hours=len(valid),
                coverage=round(len(valid) / count, 8), duplicates=sum(len(v)-1 for v in by_time.values()),
                missing=count - len(valid), known_at_quality="historical_unavailable" if historical
                else "audit_snapshot_only", time_basis=stamp_kind,
                absent_hours=count-len(by_time), null_or_absent_metric_hours=nulls,
                conflicting_hours=conflicts, ambiguous_local_rows_excluded=ambiguous[site],
                min_value=min(valid, default=None), max_value=max(valid, default=None),
                zero_hours=valid.count(0), above_100_hours=sum(x > 100 for x in valid) if metric == "occupancy_pct" else None,
                seasonal_valid_expected=json.dumps({s: [valid_by_season[s], n] for s, n in expected.items()},
                                                   ensure_ascii=False)))
    return coverage, data


def compare(left, right):
    results = []
    for site, series in left.items():
        common = series.keys() & right[site].keys()
        for metric in TARGETS:
            stats = Counter()
            for instant in common:
                a = {v[metric] for v in series[instant]}
                b = {v[metric] for v in right[site][instant]}
                if len(a) != 1 or len(b) != 1:
                    stats["conflicting_key"] += 1
                elif a == b == {None}:
                    stats["both_null"] += 1
                elif None in (a | b):
                    stats["one_null"] += 1
                elif a == b:
                    stats["equal"] += 1
                else:
                    stats["different"] += 1
            results.append(dict(site_id=site, metric=metric, common_utc_hours=len(common), counts=stats))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="Répertoire contenant audit.json et quarantine")
    parser.add_argument("--config", type=Path, default=Path("config/sources.yaml"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source", choices=SOURCES, action="append",
                        help="Profiler uniquement ces ressources du manifeste")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    audit = {i["id"]: i for i in json.loads((args.run / "audit.json").read_bytes())}
    summaries, coverage, archives = {}, [], {}
    for source in dict.fromkeys(args.source or SOURCES):
        if source not in audit or not audit[source].get("path"):
            parser.error(f"{source} : aucun fichier vérifiable dans ce manifeste")
        item = audit[source]
        filename = Path(item["path"].replace("\\", "/")).name
        path = args.run / "quarantine" / filename
        payload = path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != item["sha256"]:
            raise ValueError(f"Empreinte incorrecte pour {source}")
        summary = {k: item[k] for k in ("format", "sha256", "bytes", "schema_probe", "url", "final_url", "checked_at")}
        summaries[source] = summary
        if source == "patient_quebec":
            doc = json.loads(payload)
            summary["envelope"] = {k: v for k, v in doc.items() if k != "hospitals"}
            if len(doc["hospitals"]) != doc["count"]:
                raise ValueError("Nombre de sites différent du décompte déclaré")
            instant = datetime.fromisoformat(doc["msssUpdatedAt"].replace("Z", "+00:00"))
            rows = [dict(h, instant=instant) for h in doc["hospitals"]]
            result, data = profile(source, rows, config["site_ids"], ZoneInfo(config["timezone"]), summary)
            summary["pilot_entries"] = {h["id"]: h for h in doc["hospitals"] if h["id"] in config["site_ids"]}
        else:
            with path.open(encoding=item["schema_probe"]["encoding"], newline="") as handle:
                rows = csv.DictReader(handle, delimiter=item["schema_probe"]["delimiter"])
                result, data = profile(source, rows, config["site_ids"], ZoneInfo(config["timezone"]), summary)
        coverage.extend(result)
        if source.endswith("_archive"):
            archives[source] = data
    audit_result = {"sources": summaries}
    if "boussole_archive" in archives and "github_archive" in archives:
        audit_result["boussole_github_overlap"] = compare(archives["boussole_archive"], archives["github_archive"])
    args.out.mkdir(exist_ok=True, parents=True)
    (args.out / "quality_hospital.json").write_text(
        json.dumps(audit_result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (args.out / "coverage.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COVERAGE_FIELDS)
        writer.writeheader()
        writer.writerows(coverage)
    print(f"{len(coverage)} séries contrôlées pour {len(summaries)} ressources.")


if __name__ == "__main__":
    main()
