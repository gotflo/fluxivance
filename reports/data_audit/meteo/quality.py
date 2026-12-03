"""Rejoue les contrôles sur les preuves locales, sans accès réseau."""
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def utc(value):
    ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    # Le champ UTC_DATE de GeoMet climat et les champs date/heure UTC
    # d'Hydro-Québec sont explicitement UTC, même sans suffixe de fuseau.
    return ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts.astimezone(timezone.utc)


def stamp(ts):
    return ts.isoformat().replace("+00:00", "Z")


def main():
    records = [json.loads(line) for line in (ROOT / "requests.jsonl").read_text("utf8").splitlines()]
    data = {}
    for record in records:
        if record.get("status") != 200:
            continue
        raw = (ROOT / record["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == record["sha256"], record["path"]
        assert len(raw) == record["bytes"], record["path"]
        if "json" in record["content_type"]:
            data[record["name"]] = json.loads(raw)
    summaries = []

    def series(source, station, group, points, variables, cadence_min):
        by_time = defaultdict(list)
        for ts, values in points:
            by_time[ts].append(values)
        start, end = min(by_time), max(by_time)
        expected = int((end-start).total_seconds() // (60*cadence_min)) + 1
        for key, unit in variables.items():
            present = [row[key] for _, row in points if row.get(key) is not None]
            valid_times = {ts for ts, row in points if row.get(key) is not None}
            conflicts = sum(len({row.get(key) for row in rows}) > 1 for rows in by_time.values())
            summaries.append(dict(source=source, station=station, group=group, variable=key,
                                  unit=unit, from_utc=stamp(start), to_utc=stamp(end),
                                  step_minutes=cadence_min, rows=len(points), timestamps=len(by_time),
                                  expected_slots=expected, missing_slots=expected-len(by_time),
                                  nonnull_slots=len(valid_times), coverage_pct=round(100*len(valid_times)/expected, 3),
                                  duplicate_timestamps=len(points)-len(by_time), conflicting_timestamps=conflicts,
                                  nulls=len(points)-len(present), zeroes=present.count(0),
                                  minimum=min(present, default=None), maximum=max(present, default=None)))

    swob = data["swob_bagotville"]["features"] + data["swob_bagotville_p2"]["features"]
    assert len(swob) == len({f["id"] for f in swob}) == data["swob_bagotville"]["numberMatched"]
    swob_vars = {"air_temp": "°C", "rel_hum": "%", "pcpn_amt_pst1hr": "mm"}
    for label, suffix, step in [("AUTO horaire", "-AUTO-swob.xml", 60), ("AUTO-minute", "-AUTO-minute-swob.xml", 1)]:
        points = []
        for f in swob:
            if not f["id"].endswith(suffix):
                continue
            row = f["properties"]
            assert row["clim_id-value"] == "7060390" and row["tc_id-value"] == "MBE" and row["stn_nam-value"] == "BAGOTVILLE AIRPORT"
            for key, unit in swob_vars.items():
                assert row.get(key) is None or row[key+"-uom"] == unit
            points.append((utc(row["date_tm-value"]), row))
        series("eccc_swob_sample", "7060390", label, points, swob_vars, step)

    climate_vars = {"TEMP": "°C", "PRECIP_AMOUNT": "mm", "RELATIVE_HUMIDITY": "%",
                    "STATION_PRESSURE": "kPa", "WIND_SPEED": "km/h", "WIND_DIRECTION": "dizaines de degrés",
                    "VISIBILITY": "km", "DEW_POINT_TEMP": "°C", "WINDCHILL": "indice", "HUMIDEX": "indice"}
    flags = {}
    for key, station in [("climate_bagotville_mbe", "7060390"), ("climate_bagotville_ybg", "7060400")]:
        result = data[key]
        points = []
        assert len(result["features"]) == result["numberMatched"]
        for f in result["features"]:
            row = f["properties"]
            assert row["CLIMATE_IDENTIFIER"] == station and row["LOCAL_MONTH"] == 11 and row["LOCAL_YEAR"] == 2026
            points.append((utc(row["UTC_DATE"]), row))
        series("eccc_climate_sample", station, "novembre 2026 (heure normale locale)", points, climate_vars, 60)
        flags[station] = {var: dict(Counter(str(row[var+"_FLAG"]) for _, row in points)) for var in climate_vars}

    hydro = data["hydro_local_sample"]["results"]
    hydro_vars = {"t": "°C", "td": "°C", "hr": "%", "vv": "km/h", "vd": "degrés",
                  "psta": "hPa", "rf1e": "kJ/m²/h"}
    for station in ["BAGOTVILLE", "JONQUIERE"]:
        points = [(utc(f"{r['date_utc']}T{r['heure_utc']:02d}:00:00"), r) for r in hydro if r["station"] == station]
        series("hydro_meteo", station, "50 dernières observations reçues", points, hydro_vars, 60)
        flags[station] = {var: dict(Counter(str(row["err_"+var]) for _, row in points)) for var in hydro_vars}
    with (ROOT / "coverage.csv").open("w", encoding="utf8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=summaries[0].keys())
        writer.writeheader()
        writer.writerows(summaries)
    live = data["swob_live"]["features"][0]["properties"]
    climate = data["climate_live"]["features"][0]["properties"]
    result = {
        "verified_http_files": sum(r.get("status") == 200 for r in records),
        "swob_sample_features": len(swob), "swob_sample_ids": len({f["id"] for f in swob}),
        "swob_unique_timestamps_combined": len({f["properties"]["date_tm-value"] for f in swob}),
        "swob_coordinates_lon_lat_elevation_m": sorted({tuple(f["geometry"]["coordinates"]) for f in swob}),
        "station_metadata": data["climate_stations"]["features"],
        "swob_last_observed_at": live["date_tm-value"], "swob_provider_processed_at": live.get("processed_date_tm"),
        "climate_last_observed_at": stamp(utc(climate["UTC_DATE"])),
        "hydro_server_groups": data["hydro_bounds"]["results"],
        "flag_counts_per_station_and_variable": flags,
        "fields_received": {
            "eccc_swob_sample_latest": sorted(live), "eccc_swob_sample_day_projection": sorted(set().union(*(f["properties"] for f in swob))),
            "eccc_climate_sample": sorted(climate), "hydro_meteo": sorted(hydro[0]),
        },
    }
    (ROOT / "quality.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    print(f"{result['verified_http_files']} fichiers HTTP vérifiés ; {len(summaries)} séries par station, cadence et variable.")


if __name__ == "__main__":
    main()
