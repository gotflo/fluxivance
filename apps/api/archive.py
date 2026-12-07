"""Lectures transactionnelles communes à l'API et aux outils de consultation."""
import base64
import binascii
from datetime import UTC
from typing import Annotated

from fastapi import HTTPException
from psycopg import sql
from pydantic import AwareDatetime, BaseModel, Field, ValidationError

from .db import SOURCE
from .models import Metric, UNITS


def require_site(db, site_id):
    if not db.execute("SELECT 1 FROM site WHERE source_id=%s AND id=%s", (SOURCE, site_id)).fetchone():
        raise HTTPException(404, detail={"status": "unknown_site", "message": "Permis hospitalier inconnu."})


def get_sites(db, territory="saguenay"):
    return db.execute("""SELECT id,name,lat,lon FROM site WHERE source_id=%s AND territory_id=%s
                         ORDER BY name,id""", (SOURCE, territory)).fetchall()


def get_health(db):
    row = db.execute("""SELECT transaction_timestamp() AS as_of,
           (SELECT max(observed_at) FROM ed_observation WHERE source_id=%(source)s) AS latest_observed_at,
           latest.fetched_at AS latest_collection_at,latest.stale_at_fetch,job.status AS latest_job_status
        FROM (SELECT 1) seed
        LEFT JOIN LATERAL (SELECT fetched_at,stale_at_fetch FROM raw_snapshot WHERE source_id=%(source)s
                            ORDER BY fetched_at DESC,id DESC LIMIT 1) latest ON true
        LEFT JOIN LATERAL (SELECT status FROM job_run WHERE source_id=%(source)s AND finished_at IS NOT NULL
                            ORDER BY id DESC LIMIT 1) job ON true""", {"source": SOURCE}).fetchone()
    is_stale = row.pop("stale_at_fetch") or row["latest_job_status"] not in ("ok", "stale")
    if row["latest_observed_at"] is None:
        row["status"] = "no_data"
    elif is_stale or (row["as_of"]-row["latest_observed_at"]).total_seconds() > 7200:
        row["status"] = "stale"
    else:
        row["status"] = "ok"
    return row


def get_latest(db, site_id):
    require_site(db, site_id)
    row = db.execute("""SELECT o.*,r.sha256 AS raw_sha256,
                         coalesce(c.registry_entry->>'attribution',s.attribution) AS attribution
              FROM ed_observation o JOIN raw_snapshot r ON o.raw_id=r.id
              JOIN source s ON o.source_id=s.id LEFT JOIN source_contract c ON c.sha256=r.contract_sha256
              WHERE o.source_id=%s AND o.site_id=%s ORDER BY o.observed_at DESC,o.revision DESC LIMIT 1""",
              (SOURCE, site_id)).fetchone()
    if not row:
        raise HTTPException(404, detail={"status": "no_observation", "message": "Aucun relevé archivé pour ce permis."})
    health = get_health(db)
    age = (health["as_of"]-row["observed_at"]).total_seconds()/60
    return {"site_id": site_id, "observed_at": row["observed_at"], "known_at": row["known_at"],
            "age_min": age, "stale": age > 120 or health["status"] != "ok",
            "values": {key: row[key] for key in UNITS}, "units": UNITS, "source_id": SOURCE,
            "attribution": row["attribution"], "quality_flags": row["quality_flags"],
            "revision": row["revision"], "raw_sha256": row["raw_sha256"]}


class Cursor(BaseModel):
    site: str
    metric: Metric
    start: AwareDatetime | None
    end: AwareDatetime | None
    after: AwareDatetime
    watermark: Annotated[int, Field(ge=0, le=2**63-1)]

    def encode(self):
        return base64.urlsafe_b64encode(self.model_dump_json().encode()).decode().rstrip("=")

    @classmethod
    def decode(cls, token):
        try:
            raw = base64.b64decode(token + "="*(-len(token)%4), altchars=b"-_", validate=True)
            return cls.model_validate_json(raw)
        except (ValueError, ValidationError, binascii.Error):
            raise HTTPException(422, detail="Curseur de pagination invalide.") from None


def get_history(db, site_id, metric, start, end, limit, token=None):
    if metric not in UNITS:
        raise HTTPException(422, detail="Indicateur inconnu.")
    require_site(db, site_id)
    after = None
    if token:
        cursor = Cursor.decode(token)
        if ((cursor.site, cursor.metric) != (site_id, metric) or (start and cursor.start != start)
                or (end and cursor.end != end)):
            raise HTTPException(422, detail="Le curseur correspond à une autre sélection.")
        start, end, after, watermark = cursor.start, cursor.end, cursor.after, cursor.watermark
    else:
        watermark = db.execute("SELECT coalesce(max(id),0) AS id FROM ed_observation WHERE source_id=%s",
                               (SOURCE,)).fetchone()["id"]
    if start and end and start >= end:
        raise HTTPException(422, detail="La borne de fin doit suivre la borne de début.")
    # Le plafond d'identifiant stabilise les révisions entre les pages du collecteur sérialisé.
    conditions = [sql.SQL("o.source_id=%s AND o.site_id=%s AND o.id<=%s")]
    params = [SOURCE, site_id, watermark]
    for stamp, clause in [(start,"o.observed_at >= %s"), (end,"o.observed_at < %s"), (after,"o.observed_at > %s")]:
        if stamp is not None:
            conditions.append(sql.SQL(clause))
            params.append(stamp)
    query = sql.SQL("""SELECT DISTINCT ON (o.observed_at) o.observed_at,o.known_at,o.{} AS value,
                          o.revision,r.sha256 AS raw_sha256,o.quality_flags,
                          coalesce(c.registry_entry->>'attribution',s.attribution) AS attribution
                       FROM ed_observation o JOIN raw_snapshot r ON r.id=o.raw_id
                       JOIN source s ON s.id=o.source_id LEFT JOIN source_contract c ON c.sha256=r.contract_sha256
                       WHERE {} ORDER BY o.observed_at ASC,o.revision DESC LIMIT %s""").format(
                       sql.Identifier(metric), sql.SQL(" AND ").join(conditions))
    rows = db.execute(query, (*params,limit+1)).fetchall()
    next_cursor = None
    if len(rows) > limit:
        rows.pop()
        next_cursor = Cursor(site=site_id, metric=metric, start=start, end=end,
                             after=rows[-1]["observed_at"].astimezone(UTC), watermark=watermark).encode()
    return {"items": rows, "metric": metric, "unit": UNITS[metric], "site_id": site_id,
            "source_id": SOURCE, "next_cursor": next_cursor}
