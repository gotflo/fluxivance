"""Rapprocher un lot du miroir et les CSV du MSSS à la même heure de diffusion."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.profile_hospitals import MIRROR, iso, raw_time_and_metrics, unambiguous_utc, value
from scripts.verify_archive import read_body
from services.collectors.hospital import parse_batch


def compare_file(source, audit, item, sites, published_at, tz):
    path = audit.parent / "quarantine" / Path(item["path"].replace("\\", "/")).name
    body = path.read_bytes()
    if hashlib.sha256(body).hexdigest() != item["sha256"]:
        raise ValueError(f"Empreinte incorrecte pour {source}")
    schema = item["schema_probe"]
    selected = {site: [] for site in sites}
    with path.open(encoding=schema["encoding"], newline="") as handle:
        for row in csv.DictReader(handle, delimiter=schema["delimiter"]):
            site = row["No_permis_installation"]
            if site in selected and unambiguous_utc(datetime.fromisoformat(row["Mise_a_jour"]), tz) == published_at:
                selected[site].append(row)
    report = {}
    for site, candidates in selected.items():
        if len(candidates) != 1:
            report[site] = {"status": "publication_absente_ou_ambigue", "matching_rows": len(candidates)}
            continue
        stamp, fields, mapping = raw_time_and_metrics(source, candidates[0])
        instant = unambiguous_utc(stamp, tz)
        measures = {metric: value(fields[col], metric) for metric, col in mapping.items()}
        capacity, occupied = measures["stretchers_functional"], measures["stretchers_occupied"]
        measures["occupancy_pct"] = 100 * occupied / capacity if capacity and occupied is not None else None
        comparisons = {}
        for metric, official in measures.items():
            mirror = sites[site][MIRROR[metric]]
            if official is None or mirror is None:
                status = "mesure_absente"
            else:
                tolerance = 0.500001 if metric == "occupancy_pct" else 0
                status = "concordant" if abs(official - mirror) <= tolerance else "different"
            comparisons[metric] = {"msss": official, "miroir": mirror, "status": status}
        counts = Counter(x["status"] for x in comparisons.values())
        status = "concordant" if instant is not None and counts["concordant"] == len(measures) else "a_revoir"
        report[site] = {"status": status, "portrait_msss_utc": iso(instant) if instant else None,
                        "counts": counts, "measures": comparisons}
    return {"sha256_csv": item["sha256"], "checked_at": item["checked_at"],
            "fetched_at": item.get("fetched_at"), "sites": report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, required=True, help="Manifeste contenant les deux CSV ministériels")
    parser.add_argument("--verification", type=Path, required=True, help="Preuve de relecture du lot du miroir")
    args = parser.parse_args()
    registry = json.loads(Path("config/sources.yaml").read_bytes())
    proof = json.loads(args.verification.read_bytes())
    if proof["integrity"]["status"] != "PASS":
        raise ValueError("La preuve du miroir contient une erreur d’intégrité")
    snap = proof["latest_readable_snapshot"]
    sha = snap["sha256"]
    body = read_body({"sha256": sha, "uri": f"data/archive/patient_quebec/{sha[:2]}/{sha}.json.gz"})
    batch, selected, _ = parse_batch(body, proof["configured_sites"], datetime.fromisoformat(snap["received_at"]))
    sites = {site.id: site.emergency.model_dump(by_alias=True) for site in selected}
    items = {r["id"]: r for r in json.loads(args.audit.read_bytes())}
    output = {"mirror_sha256": sha, "mirror_received_at": snap["received_at"],
              "mirror_msssUpdatedAt": iso(batch.msssUpdatedAt), "timezone": registry["timezone"], "comparisons": {}}
    for source in ("msss_people", "msss_stretchers"):
        output["comparisons"][source] = compare_file(source, args.audit, items[source], sites,
                                                     batch.msssUpdatedAt, ZoneInfo(registry["timezone"]))
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return int(any(site["status"] != "concordant" for source in output["comparisons"].values()
                   for site in source["sites"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
