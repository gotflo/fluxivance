"""Télécharge une preuve HTTPS en lecture seule et en journalise l'empreinte."""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parent


class SecureRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != "https":
            raise ValueError("Redirection hors HTTPS")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(name, url):
    if urlsplit(url).scheme != "https":
        raise ValueError("HTTPS requis")
    request = Request(url, headers={"User-Agent": "Fluxivance/0.1 (public-data-access-audit)"})
    entry = {"name": name, "url": url, "requested_at": datetime.now(timezone.utc).isoformat()}
    begin = monotonic()
    try:
        with build_opener(SecureRedirect()).open(request, timeout=25) as response:
            entry.update(status=response.status, final_url=response.geturl(),
                         content_type=response.headers.get("Content-Type"),
                         http_date=response.headers.get("Date"),
                         last_modified=response.headers.get("Last-Modified"))
            body = response.read(8 * 1024**2 + 1)
            if len(body) > 8 * 1024**2:
                raise ValueError("Taille supérieure à 8 Mio")
            digest = hashlib.sha256(body).hexdigest()
            suffix = ".json" if "json" in entry["content_type"].lower() else ".html"
            target = ROOT / "raw" / (name + "_" + digest[:16] + suffix)
            target.parent.mkdir(exist_ok=True)
            if not target.exists():
                target.write_bytes(body)
            entry.update(path=target.relative_to(ROOT).as_posix(), bytes=len(body), sha256=digest)
    except HTTPError as e:
        entry.update(status=e.code, detail=str(e), final_url=e.geturl())
        print(e.read(1024).decode("utf8", errors="replace"))
    except (URLError, ValueError, OSError) as e:
        entry.update(detail=str(e))
    entry.update(finished_at=datetime.now(timezone.utc).isoformat(), elapsed_s=round(monotonic()-begin, 3))
    with (ROOT / "requests.jsonl").open("a", encoding="utf8") as log:
        log.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(json.dumps(entry, ensure_ascii=True), flush=True)
    return entry


if __name__ == "__main__":
    fetch(*sys.argv[1:])
