"""Lecture déterministe des périodes en français : « hier soir », « depuis vendredi midi », « entre lundi et mercredi ».

Les bornes sont des heures civiles locales. Une tournure non reconnue rend None : l'appelant demande de préciser. Aucune
date ne vient du modèle de langage. Un jour de la semaine désigne toujours le plus récent déjà passé.
"""
import re
from datetime import date, datetime, time, timedelta

MONTHS = ("janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre", "octobre", "novembre",
          "decembre")
WEEKDAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
NUMBERS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "dix": 10,
           "douze": 12, "quinze": 15, "vingt-quatre": 24, "trente": 30, "quarante-huit": 48}
PARTS = {"matin": (6, 12), "matinee": (6, 12), "avant-midi": (6, 12), "midi": (12, 12), "apres-midi": (12, 18),
         "soir": (18, 24), "soiree": (18, 24), "nuit": (0, 6)}
COUNT = rf"(\d{{1,3}}|{'|'.join(NUMBERS)})"
PART = r"(?:\s+(?:(?:en |dans l'|dans la |au |le |l'|a )?(matinee|matin|avant-midi|apres-midi|midi|soiree|soir|nuit)|a (\d{1,2}) ?h\b))?"
DAY = re.compile(
    rf"\b(?:(?:(?:{'|'.join(WEEKDAYS)}) )?(\d{{1,2}})(?:er)? ({'|'.join(MONTHS)})(?: (20\d\d))?"
    rf"|(aujourd'hui|avant-hier|hier|{'|'.join(WEEKDAYS)})(?: dernier| passe)?){PART}"
    rf"|\b(?:ce|cet|cette|a|la) (matin|avant-midi|apres-midi|soir|nuit)(?: passee| derniere)?\b(?! (?:de|du)\b)")
SPAN = re.compile(rf"\b(?:{COUNT} (?:derniere?s? )?|derniere?s? {COUNT} )(h|heures?|jours?|semaines?)\b")
HOURS = re.compile(r"\b(?:de|entre) (\d{1,2}) ?h(?:eures?)? (?:a|et) (\d{1,2}) ?h(?:eures?)?\b")
FEASTS = {"noel": "25 decembre", "jean": "24 juin", "nationale": "24 juin", "canada": "1 juillet", "an": "1 janvier"}
FEAST = re.compile(r"\bnoel\b|\bjour de l'? ?an\b|\bsaint[- ]jean\b|\bfete nationale\b|\bfete du canada\b")
EARLY = r"(?:d'avance|a l'avance|d'horizon|ahead)"
UNITS = {"h": 1, "j": 24, "s": 168}
# Une question en anglais est ramenée aux mêmes tournures avant lecture.
ENGLISH = (
    (r"\blast night\b", "hier soir"), (r"\byesterday (morning|afternoon|evening|night)\b", r"hier \1"), (r"\byesterday\b", "hier"),
    (r"\b(?:this|the) (morning|afternoon|evening)\b", r"ce \1"), (r"\btoday\b", "aujourd'hui"), (r"\btomorrow\b", "demain"),
    (r"\blast week\b", "la semaine derniere"), (r"\bthis week\b", "cette semaine"),
    (r"\b(?:last|past) (\w+) (hours|days|weeks)\b", r"\1 derniers \2"), (r"\bin (?:the next )?(\w+) (hours?|days|weeks)\b", r"dans \1 \2"),
    (r"\b(\w+) (hours?|days|weeks) from now\b", r"dans \1 \2"),
    (r"\bbetween (.+?) and\b", r"entre \1 et"), (r"\bfrom (.+?) (?:to|until|through)\b", r"de \1 a"),
    (r"day, (?=[a-z]+ \d)", "day "), (r"\bsince\b", "depuis"),
    (r"\b(january|february|march|april|may|june|july|august|september|october|november|december) (\d{1,2})(?:st|nd|rd|th)?\b", r"\2 \1"),
)
ENGLISH_WORDS = dict(zip(
    "january february march april may june july august september october november december monday tuesday wednesday thursday friday "
    "saturday sunday morning afternoon evening night noon hours hour days weeks one two three four five seven eight ten twelve".split(),
    (*MONTHS, *WEEKDAYS, "matin", "apres-midi", "soir", "nuit", "midi", "heures", "heure", "jours", "semaines", "une", "deux", "trois",
     "quatre", "cinq", "sept", "huit", "dix", "douze")))


def in_french(q):
    """Remplacer les mots de temps anglais d'une question normalisée ; le reste ne change pas."""
    for pattern, french in ENGLISH:
        q = re.sub(pattern, french, q)
    return re.sub(r"[a-z]+", lambda m: ENGLISH_WORDS.get(m.group(), m.group()), q)


def number(text):
    return NUMBERS.get(text) or int(text)


def at(day, hour, zone):
    """Heure civile locale ; 24 h est le début du lendemain."""
    return datetime.combine(day + timedelta(days=hour // 24), time(hour % 24), zone)


def anchor(match, today):
    """(jour, première heure, dernière heure) d'une mention de jour, ou None si la date n'existe pas."""
    number_, month, year, word, part, hour, near = match.groups()
    if near:
        return today, *PARTS[near]
    if word in WEEKDAYS:
        day = today - timedelta(days=(today.weekday() - WEEKDAYS.index(word) - 1) % 7 + 1)
    elif word:
        day = today - timedelta(days={"aujourd'hui": 0, "hier": 1, "avant-hier": 2}[word])
    else:
        try:
            day = date(int(year or today.year), MONTHS.index(month) + 1, int(number_))
            if day > today and not year:
                day = day.replace(year=day.year - 1)
        except ValueError:
            return None
    if hour is not None:
        return (day, int(hour), int(hour)) if int(hour) <= 24 else None
    return day, *(PARTS[part] if part else (0, 24))


def calendar_day(q, today):
    """Jour visé par une question de calendrier : une date sans année désigne la prochaine."""
    ahead = re.search(rf"\bdans {COUNT} (jours?|semaines?)\b", q)
    if ahead:
        return today + timedelta(days=number(ahead.group(1)) * (7 if ahead.group(2)[0] == "s" else 1))
    if re.search(r"\bdemain\b", q):
        return today + timedelta(days=2 if "apres-demain" in q else 1)
    if FEAST.search(q):
        # Fêtes à date fixe ; pour les autres, l'assistant s'abstient.
        eve = 1 if "veille" in q else 0
        q = FEAST.sub(lambda m: next(day for word, day in FEASTS.items() if word in m.group()), q)
        q = re.sub(r"\bveille\b", " ", q)
        day = calendar_day(q, today) if "lendemain" not in q else None
        return day and day - timedelta(days=eve)
    if re.search(r"\bveille\b|\blendemain\b|paques|action de grace|fete du travail|patriotes", q):
        return None
    found = list(DAY.finditer(q))
    if not found:
        return today
    day, month, year, word = found[0].groups()[:4]
    if len(found) > 1 or word in WEEKDAYS:
        return None
    if word:
        return anchor(found[0], today)[0]
    if not day:
        return today
    try:
        wanted = date(int(year or today.year), MONTHS.index(month) + 1, int(day))
        past = re.match(r" (?:dernier|passe)\b", q[found[0].end():])
        if past:
            return wanted if wanted <= today else wanted.replace(year=wanted.year - 1)
        return wanted if year or wanted >= today else wanted.replace(year=wanted.year + 1)
    except ValueError:
        return None


def hours_until(q, now):
    """Heures d'ici l'heure visée (« pour 17 h »), ou None si la question n'en donne pas."""
    clock = re.search(r"\b(?:pour|vers|a|by|at|d'ici) (?:(\d{1,2}) ?(?:h|heures?|(pm|am))\b(?: (\d\d)\b)?"
                      r"(?! d'(?:avance|horizon)| a l'avance)|(midi|minuit)\b)", q)
    minutes = int(clock.group(3) or 0) if clock else 0
    if clock and clock.group(4):
        hour = 12 if clock.group(4) == "midi" else 24
    elif clock and int(clock.group(1)) <= 24:
        hour = int(clock.group(1))
        # « Ce soir vers 9 h » veut dire 21 h ; « cet après-midi à 2 h », 14 h.
        if hour < 12 and (clock.group(2) == "pm" or hour > 4 and re.search(r"\bsoir", q)
                          or 0 < hour < 7 and "apres-midi" in q):
            hour += 12
    elif "fin de l'apres-midi" in q or "fin d'apres-midi" in q:
        hour = 17
    else:
        return None
    return (at(now.date(), hour, now.tzinfo) - now).total_seconds() / 3600 + minutes / 60


def still_ahead(q, now):
    """Début d'un « cet après-midi » ou « ce soir » encore à venir : la question porte alors sur une prévision."""
    near = re.search(r"\b(?:ce|cet|a) (apres-midi|soir)\b", q)
    start = near and at(now.date(), PARTS[near.group(1)][0], now.tzinfo)
    return start if start and start > now else None


def spans(q):
    """Durées de la question ; « vers 14 h » est une heure, pas une durée."""
    return [m for m in SPAN.finditer(q) if not (m.group(3).startswith("h") and "dernier" not in m.group() and re.search(
        r"\b(?:a|vers|pour|de|dans|entre|et|avant|apres|by|at)\s*$", q[:m.start()])) and not re.match(rf" (?:{EARLY}|\d\d\b)", q[m.end():])]


def mentions_time(q):
    """Vrai si la question parle d'un moment, compris ou non : la période par défaut ne s'applique alors pas."""
    return bool(DAY.search(q) or spans(q) or HOURS.search(q) or re.search(
        r"\b(?:semaines?|mois|20\d\d|annees?|weeks?|months?|depuis m\w+|depuis (?:que|la|le))\b", q))


def bounded(start, end, now):
    end = min(end, now)
    return (start, end) if start < end else None


def parse(q, now):
    """Bornes (début, fin) d'une question normalisée (minuscules, sans accents), ou None."""
    zone, today = now.tzinfo, now.date()
    # « du 23 au 27 novembre » : le mois vaut pour les deux jours.
    q = re.sub(rf"\b(\d{{1,2}})(?:er)?( (?:au|et|a)(?: le)? (?:(?:{'|'.join(WEEKDAYS)}) )?\d{{1,2}}(?:er)? ({'|'.join(MONTHS)}))",
               r"\1 \3\2", q)
    clock = HOURS.search(q)
    found = list(DAY.finditer(HOURS.sub(" ", q) if clock else q))
    anchors = [anchor(m, today) for m in found]
    if None in anchors or len(found) > 2:
        return None
    if clock:
        first, last = int(clock.group(1)), int(clock.group(2))
        if len(found) > 1 or not first < last <= 24 or (found and anchors[0][1:] != (0, 24)):
            return None
        return bounded(at(anchors[0][0] if found else today, first, zone), at(anchors[0][0] if found else today, last, zone), now)
    if not found:
        ago = re.search(rf"\b(?:il y a|ya|y a) {COUNT} (jours?|semaines?)\b", q)
        if ago:
            day = today - timedelta(days=number(ago.group(1)) * (7 if ago.group(2)[0] == "s" else 1))
            return bounded(at(day, 0, zone), at(day, 24, zone), now)
        lengths = [m.groups() for m in spans(q)]
        if len(lengths) == 1:
            count, other, unit = lengths[0]
            return now - timedelta(hours=number(count or other) * UNITS[unit[0]]), now
        if lengths:
            return None
        if re.search(r"depuis (?:minuit|midi)\b", q):
            return bounded(at(today, 0 if "depuis minuit" in q else 12, zone), now, now)
        if "depuis le debut du mois" in q:
            return bounded(at(today.replace(day=1), 0, zone), now, now)
        monday = today - timedelta(days=today.weekday())
        if re.search(r"\bfin de semaine (?:derniere|passee)\b", q):
            # Le samedi et le dimanche de la dernière fin de semaine terminée.
            return at(monday - timedelta(days=2), 0, zone), at(monday, 0, zone)
        if re.search(r"\bsemaine (?:derniere|passee)\b", q):
            return at(monday - timedelta(days=7), 0, zone), at(monday, 0, zone)
        return (at(monday, 0, zone), now) if re.search(r"(?<!fin de )cette semaine|depuis lundi", q) else None
    day, first, last = anchors[0]
    before = q[:found[0].start()]
    if len(found) == 1:
        around = before + " " + q[found[0].end():]
        if spans(around) or re.search(r"\b(?:entre|avant|apres|jusqu'\w+|d'ici|vers)\b", around):
            return None
        if re.search(r"depuis (?:le |la )?$", before):
            start, end = at(day, first, zone), now
        elif first == last:
            return None
        else:
            start, end = at(day, first, zone), at(day, last, zone)
    else:
        other, _, other_last = anchors[1]
        link = q[found[0].end():found[1].start()]
        if re.search(r"\bnuit (?:de |du )?$", before) and re.fullmatch(r"\s*(?:a|au|et)\s*", link):
            start, end = at(other, 0, zone), at(other, 6, zone)
        elif re.search(r"(?:entre|depuis|de|du) (?:le )?$", before) and re.fullmatch(r"\s*(?:a|au|et|jusqu'a|jusqu'au)(?: le)?\s*", link):
            start, end = at(day, first, zone), at(other, other_last, zone)
        else:
            return None
    return bounded(start, end, now)
