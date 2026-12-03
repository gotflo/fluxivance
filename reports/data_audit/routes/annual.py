"""Contrôle les CSV de la SAAQ en mémoire et conserve uniquement des comptes."""

import csv
import hashlib
import io
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from urllib.request import Request, urlopen

from capture import RAW, REPORTS


def read_year(resource):
    year = resource["name"].rsplit(" ", 1)[-1]
    url = resource["url"]
    receipt = {"name": f"saaq_{year}.csv", "url": url,
               "started_at": datetime.now(timezone.utc).isoformat()}
    try:
        request = Request(url, headers={"User-Agent": "Fluxivance/6.0 (public data audit)"})
        with urlopen(request, timeout=45) as response:
            receipt.update(http=response.status, final_url=response.url, content_type=response.headers.get("Content-Type"),
                           last_modified=response.headers.get("Last-Modified"), server_date=response.headers.get("Date"))
            data = response.read(160 * 1024 * 1024 + 1)
            if len(data) > 160 * 1024 * 1024:
                raise ValueError("Limite de 160 Mio dépassée")
            if (length := response.headers.get("Content-Length")) and len(data) != int(length):
                raise ValueError("Fichier incomplet")
            receipt.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        enc = "utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf-8"
        try:
            decoded = data.decode(enc)
        except UnicodeDecodeError:
            enc = "cp1252"
            decoded = data.decode(enc)
        # Le producteur insère trois tabulations devant certains guillemets de l'en-tête.
        source = io.StringIO(decoded, newline="")
        header = source.readline().replace(',\t\t\t"', ',"')
        dialect = csv.Sniffer().sniff(header, delimiters=",;\t")
        columns = next(csv.reader([header], dialect=dialect))
        reader = csv.DictReader(source, fieldnames=columns, dialect=dialect)
        required = {"AN", "NO_SEQ_COLL", "MS_ACCDN", "HR_ACCDN", "REG_ADM", "GRAVITE"}
        if missing := required - set(reader.fieldnames or []):
            raise ValueError("Colonnes absentes : " + ", ".join(sorted(missing)))
        profiles = Counter()
        unique = set()
        months = set()
        regions = Counter()
        blanks = Counter()
        duplicates = invalid_year = missing_id = irregular = rows = 0
        for row in reader:
            rows += 1
            irregular += None in row or None in row.values()
            identifier = row["NO_SEQ_COLL"]
            if not identifier:
                missing_id += 1
            elif identifier in unique:
                duplicates += 1
            else:
                unique.add(identifier)
            invalid_year += row["AN"] != year
            region = row["REG_ADM"].strip()
            regions[region] += 1
            if region.endswith("(02)"):
                month, hour, severity = (row[c].strip() for c in ("MS_ACCDN", "HR_ACCDN", "GRAVITE"))
                months.add(month)
                profiles[(year, month, hour, severity)] += 1
                for column in required:
                    if not row[column].strip():
                        blanks[column] += 1
        result = {"year": year, "resource_id": resource["id"], "encoding": enc, "delimiter": dialect.delimiter,
                  "columns": reader.fieldnames, "rows": rows, "regional_rows": sum(profiles.values()),
                  "region_values": list(r for r in regions if r.endswith("(02)")),
                  "region_months": sorted(months), "region_missing": blanks,
                  "missing_region_qc": regions[""], "duplicate_ids_qc": duplicates,
                  "missing_ids_qc": missing_id, "irregular_rows_qc": irregular, "year_mismatches_qc": invalid_year,
                  "sha256": receipt["sha256"]}
        return result, profiles
    except (ValueError, OSError, csv.Error) as error:
        receipt.update(error=str(error), http=getattr(error, "code", receipt.get("http")))
        return {"year": year, "error": str(error)}, {}
    finally:
        receipt["finished_at"] = datetime.now(timezone.utc).isoformat()
        with (REPORTS / "requests.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(receipt, ensure_ascii=False) + "\n")
        print(json.dumps(receipt, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    resources = json.loads((RAW / "saaq_catalog.json").read_bytes())["result"]["resources"]
    results = []
    aggregate = Counter()
    for resource in resources:
        if resource["format"] != "CSV":
            continue
        quality, groups = read_year(resource)
        results.append(quality)
        aggregate.update(groups)
    (REPORTS / "saaq_years.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    with (REPORTS / "saaq_region.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["annee", "mois", "tranche_horaire", "gravite", "nb_rapports_region_02"])
        for key, value in sorted(aggregate.items()):
            writer.writerow([*key, value])
    sys.exit(any("error" in result for result in results))
