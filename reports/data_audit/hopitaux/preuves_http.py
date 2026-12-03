"""Conserver les documents de provenance publiés et les métadonnées HTTP."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

BASE = Path(__file__).resolve().parent
PAGES = {
    "patient_conditions": "https://patient.quebec/donnees",
    "boussole_conditions": "https://sante.handled.tools/donnees",
    "msss_metadonnees": "https://www.donneesquebec.ca/recherche/api/3/action/package_show?id=fichier-horaire-des-donnees-de-la-situation-a-l-urgence",
    "patient_51218394": "https://patient.quebec/en/hospitals/51218394-hopital-de-chicoutimi",
    "patient_51224541": "https://patient.quebec/hopitaux/51224541-hopital-et-centre-de-readaptation-de-jonquiere",
    "patient_51221364": "https://patient.quebec/hopitaux/51221364-hopital-de-la-baie",
}


class TLSRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != "https":
            raise ValueError("Redirection non chiffrée")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def capture(item):
    key, url = item
    meta = {"id": key, "url": url, "requested_at": datetime.now(timezone.utc).isoformat()}
    try:
        req = Request(url, headers={"User-Agent": "Fluxivance/0.1 (public-data-access-audit)"})
        with build_opener(TLSRedirect()).open(req, timeout=20) as resp:
            meta.update(http=resp.status, final_url=resp.geturl(), mime=resp.headers.get("Content-Type"),
                        server_date=resp.headers.get("Date"))
            payload = resp.read(4_000_001)
            if len(payload) > 4_000_000:
                raise ValueError("Limite de document dépassée")
        meta.update(fetched_at=datetime.now(timezone.utc).isoformat(), size=len(payload),
                    sha256=hashlib.sha256(payload).hexdigest())
        extension = ".json" if "json" in meta["mime"] else ".html"
        if "pdf" in meta["mime"]:
            extension = ".pdf"
        dst = BASE / "provenance" / (key + "_" + meta["sha256"][:12] + extension)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(payload)
        meta["path"] = dst.relative_to(BASE).as_posix()
    except HTTPError as exc:
        meta.update(http=exc.code, error=str(exc))
    except (OSError, ValueError) as exc:
        meta.update(error=str(exc))
    return meta


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(capture, PAGES.items()))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    name = BASE / ("preuves_http_" + stamp + ".json")
    name.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(name)
