"""Calendrier civil du territoire et disponibilité des sources contextuelles."""
from datetime import UTC, date, datetime, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime

from apps.api.db import connection, source_registry
from services.context.calendar import SOURCE, VERSION, civil_day

router = APIRouter(tags=["contexte"])
Db = Annotated[object, Depends(connection)]
CONTEXT_PREFIXES = ("eccc_", "hydro_", "saaq", "mtmd", "saguenay_road")


def calendar_days(timezone, day=None, start=None, end=None):
    zone = ZoneInfo(timezone)
    first = last = day or datetime.now(UTC).astimezone(zone).date()
    if start is not None or end is not None:
        if day or not start or not end or start >= end:
            raise HTTPException(422, "Indiquer une date ou un intervalle UTC complet et ordonné.")
        try:
            first, last = start.astimezone(zone).date(), (end - timedelta(microseconds=1)).astimezone(zone).date()
        except OverflowError:
            raise HTTPException(422, "Date hors du calendrier grégorien.") from None
    if first.year < 1583 or last.year > 9998 or (last - first).days > 365:
        raise HTTPException(422, "La plage du calendrier grégorien est limitée à 366 jours par requête.")
    return [civil_day(first + timedelta(days=k), zone.key) for k in range((last - first).days + 1)]


def context_sources():
    return [{key: item[key] for key in ("id", "enabled", "qualification_status")}
            for item in source_registry() if item["id"].startswith(CONTEXT_PREFIXES)]


@router.get("/context")
def context(db: Db, territory: str = "saguenay", day: Annotated[date | None, Query(alias="date")] = None,
            start: Annotated[AwareDatetime | None, Query(alias="from")] = None,
            end: Annotated[AwareDatetime | None, Query(alias="to")] = None):
    row = db.execute("SELECT timezone FROM territory WHERE id=%s", (territory,)).fetchone()
    if not row:
        raise HTTPException(404, "Territoire inconnu.")
    days = calendar_days(row["timezone"], day, start, end)
    return {**days[0], "territory": territory, "timezone": row["timezone"], "version": VERSION,
            "calendar_source": SOURCE, "days": days, "sources": context_sources()}
