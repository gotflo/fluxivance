"""Reconstituer hors ligne la couverture des quatre contrôles MSSS du 3 décembre."""
import csv
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.profile_hospitals import COVERAGE_FIELDS, profile


REVIEW = Path(__file__).resolve().parent
AUDIT = REVIEW.parent
RUNS = (
    AUDIT / "20261203T060351511184Z",
    AUDIT / "hopitaux/recontrole_msss/20261203T084824511657Z",
    REVIEW / "reseau/20261203T153554263791Z",
    REVIEW / "reseau/20261203T203038126318Z",
)
SOURCES = ("msss_people", "msss_stretchers")


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=COVERAGE_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    scope = json.loads((AUDIT.parents[1] / "config/archive_legacy_scope.json").read_bytes())
    sites, tz = scope["site_ids"], ZoneInfo(scope["timezone"])
    summaries, coverage = {}, []
    for source in SOURCES:
        manifests, rows = [], []
        for run in RUNS:
            item = next(r for r in json.loads((run / "audit.json").read_bytes()) if r["id"] == source)
            file = run / "quarantine" / Path(item["path"].replace("\\", "/")).name
            if hashlib.sha256(file.read_bytes()).hexdigest() != item["sha256"]:
                raise ValueError(f"Empreinte différente du manifeste pour {file.name}")
            schema = item["schema_probe"]
            with file.open(encoding=schema["encoding"], newline="") as stream:
                records = list(csv.DictReader(stream, delimiter=schema["delimiter"]))
            item_summary = {"manifest": (run / "audit.json").relative_to(AUDIT).as_posix(),
                            "checked_at": item["checked_at"], "fetched_at": item.get("fetched_at"),
                            "sha256": item["sha256"]}
            profile(source, records, sites, tz, item_summary)
            manifests.append(item_summary)
            rows.extend(records)
        summary = {"captures": manifests}
        result, _ = profile(source, rows, sites, tz, summary)
        summaries[source] = summary
        coverage.extend(result)
    with (AUDIT / "hopitaux/coverage.csv").open(encoding="utf-8", newline="") as stream:
        historical = [r for r in csv.DictReader(stream) if r["source_id"] not in SOURCES]
    combined = historical + coverage
    keys = {(r["source_id"], r["site_id"], r["metric"]) for r in combined}
    if len(combined) != len(keys):
        raise ValueError("Clé de couverture dupliquée")
    write_csv(REVIEW / "msss/couverture_cumulee.csv", coverage)
    (REVIEW / "msss/qualite_cumulee.json").write_text(
        json.dumps(summaries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(AUDIT / "coverage.csv", combined)
    print(f"{len(combined)} séries distinctes, dont {len(coverage)} ministérielles.")


if __name__ == "__main__":
    main()
