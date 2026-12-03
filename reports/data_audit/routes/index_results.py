"""Rassemble les mesures d'audit et les décisions de qualification routière."""

import csv
import json

from capture import RAW, REPORTS

DECISIONS = {
    "saaq": "Profils historiques de la région 02 uniquement. Aucune municipalité, date précise ou position de sinistre. Écarter des prédicteurs locaux et en temps réel.",
    "mtmd": "Géométries et dates reçues. Fuseau source à confirmer, découpage territorial à valider et sept jours de suivi manquants.",
    "saguenay_road": "Jeu municipal exploitable pour un instantané descriptif. Horodatages sans fuseau, fins ouvertes, secteurs supplémentaires et sept jours de suivi à traiter avant activation.",
}

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    receipts = [json.loads(line) for line in (REPORTS / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
    valid = {r["name"]: r for r in receipts if not r.get("error")}
    index = {}
    geo = read(REPORTS / "geo_quality.json")
    years = read(REPORTS / "saaq_years.json")
    for source, reason in DECISIONS.items():
        catalog = read(RAW / f"{source}_catalog.json")["result"]
        catalog_url = valid[f"{source}_catalog.json"]["url"]
        annual = source == "saaq"
        name = f"{source}_catalog.json" if annual else f"{source}.geojson"
        receipt = valid[name]
        entry = {
            "url": receipt["url"], "format": "json",
            "expected_keys": ["result", "success"] if annual else ["features", "type"],
            "documentation": f"https://www.donneesquebec.ca/recherche/dataset/{catalog['name']}",
            "licence_hint": catalog["license_title"], "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "attribution": f"{catalog['organization']['title']}, {catalog['title']}, Données Québec. Indiquer la consultation, la licence et les transformations.",
            "evidence": {"report": "reports/data_audit/routes/qualification.md",
                         "manifest": "reports/data_audit/routes/requests.jsonl",
                         "coverage": "reports/data_audit/routes/coverage.csv",
                         "sample_sha256": receipt["sha256"], "retrieved_at": receipt["finished_at"],
                         "license_metadata": catalog_url},
            "qualification_status": "rights_verified", "enabled": False, "decision_reason": reason,
            "known_at_policy": "Première réception locale complète de chaque version. Disponibilité antérieure inconnue.",
        }
        if annual:
            entry["url_role"] = "Catalogue machine des CSV annuels. Audit agrégé uniquement."
            entry["annual_resources"] = {r["name"].rsplit(" ", 1)[-1]: r["url"] for r in catalog["resources"] if r["format"] == "CSV"}
        index[source] = entry
    (REPORTS / "registry_patch.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (REPORTS / "coverage.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["source", "geographie", "indicateur", "debut", "fin", "precision", "effectif", "limite"])
        for r in sorted(years, key=lambda y: y["year"]):
            for area, key in (("Québec", "rows"), ("Saguenay–Lac-Saint-Jean (02)", "regional_rows")):
                writer.writerow(["saaq", area, "rapports d'accident", r["year"]+"-01", r["year"]+"-12",
                                 "mois", r[key], "Douze mois pour la région 02. Unité de la source : un rapport."])
        for source, record in geo.items():
            observed = valid[f"{source}.geojson"]["finished_at"]
            groups = {"Québec": record["rows"], "mention Saguenay ou ses trois arrondissements pilotes": len(record["local_records"])}
            if source == "saguenay_road":
                groups = {"Ville de Saguenay (94068)": record["rows"], **record["municipal_area_counts"]}
            for area, rows in groups.items():
                writer.writerow([source, area, "objets routiers retournés", observed, observed, "instantané UTC", rows,
                                 "Inclut les événements planifiés ; aucune mesure du trafic hospitalier."])
