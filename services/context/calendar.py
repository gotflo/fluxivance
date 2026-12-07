"""Calendrier civil du Québec attaché au fuseau du territoire."""
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from dateutil.easter import easter


VERSION = "qc-cnesst-2026.1"
SOURCE = "https://www.cnesst.gouv.qc.ca/fr/conditions-travail/conges/jours-feries/liste-jours-feries"
WEEKDAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
SEASONS = ("hiver", "printemps", "été", "automne")


def holiday_on(day: date):
    year = day.year
    may24 = date(year, 5, 24)
    september1 = date(year, 9, 1)
    october1 = date(year, 10, 1)
    july1 = date(year, 7, 1)
    june24 = date(year, 6, 24)
    easter_sunday = easter(year)
    dates = {
        date(year, 1, 1): ("Jour de l’An", "civil"),
        easter_sunday - timedelta(days=2): ("Vendredi saint", "choix_employeur"),
        easter_sunday + timedelta(days=1): ("Lundi de Pâques", "choix_employeur"),
        may24 - timedelta(days=may24.weekday()): ("Journée nationale des patriotes", "civil"),
        june24: ("Fête nationale du Québec", "civil"),
        july1 + timedelta(days=int(july1.weekday() == 6)): ("Fête du Canada", "civil"),
        september1 + timedelta(days=(-september1.weekday()) % 7): ("Fête du Travail", "civil"),
        october1 + timedelta(days=7 + (-october1.weekday()) % 7): ("Action de grâces", "civil"),
        date(year, 12, 25): ("Noël", "civil"),
    }
    if june24.weekday() == 6:
        dates[june24 + timedelta(days=1)] = ("Fête nationale du Québec", "report_conditionnel")
    return dates.get(day, (None, None))


def civil_day(day: date, timezone: str) -> dict:
    zone = ZoneInfo(timezone)
    start = datetime.combine(day, time.min, zone).astimezone(UTC)
    end = datetime.combine(day + timedelta(days=1), time.min, zone).astimezone(UTC)
    holiday, rule = holiday_on(day)
    return {"date": day, "weekday": WEEKDAYS[day.weekday()], "is_weekend": day.weekday() >= 5,
            "season": SEASONS[day.month % 12 // 3], "holiday": holiday, "holiday_rule": rule,
            "start_utc": start, "end_utc": end, "hours_in_day": int((end - start).total_seconds() / 3600)}
