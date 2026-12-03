"""Capture les ressources publiques sélectionnées dans le répertoire d'audit local."""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "reports/data_audit/routes"
RAW = ROOT / "data/audit/routes"


def capture(name, url):
    destination = RAW / name
    partial = destination.with_suffix(destination.suffix + ".part")
    def stamp():
        return datetime.now(timezone.utc).isoformat()
    record = {"name": name, "url": url, "started_at": stamp()}
    try:
        request = Request(url, headers={"User-Agent": "Fluxivance/6.0 (public data audit)"})
        with urlopen(request, timeout=45) as response, partial.open("wb") as out:
            digest = hashlib.sha256()
            record.update(http=response.status, final_url=response.url, content_type=response.headers.get("Content-Type"),
                          last_modified=response.headers.get("Last-Modified"), server_date=response.headers.get("Date"))
            size = 0
            while chunk := response.read(262144):
                size += len(chunk)
                if size > 160 * 1024 * 1024:
                    raise ValueError("Limite de 160 Mio par ressource atteinte")
                out.write(chunk)
                digest.update(chunk)
            if (length := response.headers.get("Content-Length")) and size != int(length):
                raise ValueError(f"Réponse incomplète ({size} octets, {length} attendus)")
            record.update(bytes=size, sha256=digest.hexdigest())
        os.replace(partial, destination)
    except (HTTPError, URLError, OSError, ValueError) as error:
        record.update(error=str(error), http=getattr(error, "code", record.get("http")))
        partial.unlink(missing_ok=True)
    record.update(finished_at=stamp())
    with (REPORTS / "requests.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False))
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("url")
    args = parser.parse_args()
    sys.exit("error" in capture(args.name, args.url))
