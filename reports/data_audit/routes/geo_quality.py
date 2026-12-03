"""Mesure la qualité des deux instantanés routiers déjà téléchargés."""

import json
from collections import Counter
from datetime import datetime
from math import isfinite

from capture import RAW, REPORTS


def summarize(source):
    municipal = source == "saguenay_road"
    file = json.loads((RAW / f"{source}.geojson").read_text(encoding="utf-8"))
    assert file["type"] == "FeatureCollection"
    features = file["features"]
    id_key = "id" if municipal else "identifiant"
    start_key, end_key = ("date_debut", "date_fin") if municipal else ("debut", "fin")
    properties = [feature["properties"] for feature in features]
    columns = sorted({key for record in properties for key in record})
    empty = {key: sum(r.get(key) in ("", None) for r in properties) for key in columns}
    ids = Counter(r[id_key] for r in properties)
    local = []
    dates = {}
    date_keys = [start_key, end_key] if municipal else [start_key, end_key, "miseAJour"]
    for key in date_keys:
        values = [datetime.fromisoformat(r[key].replace("/", "-")) for r in properties if r[key]]
        dates[key] = {"min": min(values).isoformat(), "max": max(values).isoformat(),
                      "without_offset": sum(t.tzinfo is None for t in values)}
    invalid_geometry = 0
    for feature in features:
        g = feature["geometry"] or {}
        coords = g.get("coordinates") or []
        lines = [coords] if g.get("type") == "LineString" else coords if g.get("type") == "MultiLineString" else []
        if not lines or any(len(line) < 2 for line in lines) or not all(
            len(p) >= 2 and all(map(isfinite, p[:2])) and -180 <= p[0] <= 180 and -90 <= p[1] <= 90
            for line in lines for p in line
        ):
            invalid_geometry += 1
        props = feature["properties"]
        if municipal or any(name in props["localisation"].casefold() for name in
                            ("saguenay", "chicoutimi", "la baie", "jonquière")):
            local.append({k: props.get(k) for k in (id_key, start_key, end_key,
                                                    "arrondissement" if municipal else "localisation")})
    return {"rows": len(features), "number_matched": file.get("numberMatched"),
            "columns": columns, "blank_by_column": empty,
            "duplicate_ids": sum(n-1 for key, n in ids.items() if key and n > 1),
            "geometry_types": dict(Counter(f["geometry"]["type"] for f in features)),
            "invalid_line_geometry": invalid_geometry, "dates": dates,
            "ends_before_start": sum(r[end_key] < r[start_key] for r in properties if r[end_key] and r[start_key]),
            "local_records": local,
            "municipal_area_counts": dict(Counter(r["arrondissement"] for r in properties)) if municipal else {},
            "municipal_codes": dict(Counter(r["municipalite"] for r in properties)) if municipal else {}}


if __name__ == "__main__":
    result = {source: summarize(source) for source in ("mtmd", "saguenay_road")}
    (REPORTS / "geo_quality.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
