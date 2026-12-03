"""Fluxivance: diagnostic initial; not a source qualification or production collector."""
import argparse
import csv
import hashlib
import io
import json
import re
import time
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError, URLError


def utc_now():
    return datetime.now(timezone.utc).isoformat()


class HTTPSOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlparse(newurl).scheme != "https":
            raise ValueError("Redirection non HTTPS refusée")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def inspect_payload(data, fmt, required=()):
    if not data:
        raise ValueError("Réponse vide")
    if data.lstrip().lower().startswith((b"<!doctype html", b"<html", b"<head")):
        raise ValueError("Réponse HTML au lieu de données")
    if fmt == "json":
        obj = json.loads(data)
        if not isinstance(obj, dict):
            raise ValueError("Objet JSON attendu")
        missing = set(required) - obj.keys()
        if missing:
            raise ValueError(f"Clés absentes : {sorted(missing)}")
        return {"keys": sorted(obj), "encoding": "JSON Unicode", "hospitals_count": len(obj['hospitals']) if isinstance(obj.get('hospitals'), list) else None,
                "msssUpdatedAt": obj.get('msssUpdatedAt'), "stale": obj.get('stale')}
    if fmt == "csv":
        for encoding in ("utf-8-sig", "cp1252"):
            try:
                text = data.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ValueError("Encodage non reconnu")
        dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t")
        reader = csv.reader(io.StringIO(text), dialect)
        cols = next(reader)
        if len(cols) < 2 or len(set(cols)) != len(cols):
            raise ValueError("En-tête CSV invalide")
        missing = set(required) - set(cols)
        if missing:
            raise ValueError(f"Colonnes absentes : {sorted(missing)}")
        rows = bad = 0
        for row in reader:
            if not row:
                continue
            rows += 1
            bad += len(row) != len(cols)
        if not rows or bad:
            raise ValueError(f"CSV vide ou lignes incohérentes : {rows}, {bad}")
        return {"columns": cols, "rows": rows, "encoding": encoding, "delimiter": dialect.delimiter}
    raise ValueError(f"Format non pris en charge : {fmt}")


def probe(source, out, timeout, max_bytes):
    result = {"id": source['id'], "url": source['url'], "checked_at": utc_now(), "format": source['format'],
              "licence_hint": source.get('licence_hint'), "documentation": source.get('documentation'),
              "qualification_status": "pending", "enabled": False}
    if source['format'] == 'catalog':
        result.update(status='catalog_only', detail='Consulter le catalogue et ajouter une URL de données directe après contrôle des droits.')
        return result
    if not re.fullmatch(r'[A-Za-z0-9_-]+', source['id']) or urlparse(source['url']).scheme != 'https':
        result.update(status='failed', detail='Identifiant ou URL non autorisés')
        return result
    try:
        request = Request(source['url'], headers={'User-Agent':'Fluxivance/0.1 (public-data-access-audit)', 'Accept':'application/json,text/csv,*/*;q=0.5'})
        opener = build_opener(HTTPSOnly())
        with opener.open(request, timeout=timeout) as response:
            result.update(http_status=response.status, final_url=response.geturl(), content_type=response.headers.get('Content-Type'))
            if response.status != 200:
                raise ValueError(f"Statut HTTP inattendu : {response.status}")
            chunks = []
            total = 0
            start = time.monotonic()
            while True:
                chunk = response.read(min(65536, max_bytes+1-total))
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes or time.monotonic()-start > 180:
                    raise ValueError("Limite de taille ou de durée atteinte")
                chunks.append(chunk)
            result['fetched_at'] = utc_now()
            advertised = response.headers.get('Content-Length')
            if advertised is not None and total != int(advertised):
                raise ValueError("Réponse incomplète selon Content-Length")
            data = b''.join(chunks)
        result.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        if 'text/html' in (result.get('content_type') or '').lower():
            raise ValueError('Content-Type HTML')
        result['schema_probe'] = inspect_payload(data, source['format'], source.get('expected_keys', []))
        payload = out / 'quarantine' / (source['id']+'_'+result['sha256'][:16]+'.'+source['format'])
        payload.parent.mkdir(parents=True, exist_ok=True)
        payload.write_bytes(data)
        result.update(status='parsed_not_qualified', path=str(payload), detail='Droits, couverture, sémantique et recette à vérifier avant activation.')
    except HTTPError as exc:
        result.update(status='failed', http_status=exc.code, detail=str(exc))
    except (HTTPException, URLError, OSError, ValueError, csv.Error) as exc:
        result.update(status='failed', detail=str(exc))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=Path('config/sources.yaml'))
    parser.add_argument('--out', type=Path, default=Path('reports/data_audit'))
    parser.add_argument('--timeout', type=float, default=20)
    parser.add_argument('--max-mib', type=int, default=96)
    parser.add_argument('--source', action='append', help='Limiter aux identifiants spécifiés')
    args=parser.parse_args()
    if args.timeout <= 0 or args.max_mib <= 0:
        parser.error('Limites strictement positives requises')
    config=json.loads(args.config.read_text(encoding='utf-8'))
    selected=[s for s in config['sources'] if not args.source or s['id'] in args.source]
    if not selected:
        parser.error('Aucune source sélectionnée')
    # Unique directory: preserve audit history, no accidental overwrites.
    out=args.out / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True, exist_ok=False)
    results=[]
    for source in selected:
        r=probe(source,out,args.timeout,args.max_mib*1024*1024)
        results.append(r)
        print(f"{r['id']}: {r['status']}")
        (out/'audit.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    summary=['# Audit de téléchargement initial', '', 'Aucune source automatiquement qualifiée. Les fichiers en quarantaine ne sont pas des jeux d’apprentissage validés.', '']
    for r in results:
        summary.append(f"- {r['id']} : {r['status']} — {r.get('detail','')}")
    (out/'summary.md').write_text('\n'.join(summary)+'\n',encoding='utf-8')
    print(f'Rapport : {out}')
    return int(any(r['status']=='failed' for r in results))


if __name__=='__main__':
    raise SystemExit(main())
