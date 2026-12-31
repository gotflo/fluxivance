"""Outils en lecture seule de l'agent Fluxivance.

Chaque outil renvoie des faits structurés (valeur, unité, instant, preuve). Les calculs (moyennes,
écarts, comparaisons) sont faits ici en Python, jamais par le modèle de langage. Aucun outil n'écrit,
n'exécute de SQL libre ni ne consulte le Web.
"""
import math
import re
import statistics
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, Field

from apps.api.archive import get_history, get_latest, get_sites
from apps.api.db import source_registry
from apps.api.ledger import get_proof, ledger_ready, list_forecasts, validation_metrics
from services.context.calendar import civil_day, holiday_on

Metric = Literal["patients_waiting", "patients_present", "occupancy_pct"]
SUBJECT = {"patients_waiting": "personnes en attente", "patients_present": "personnes présentes",
           "occupancy_pct": "occupation des civières"}
# Modèle de référence du service tant qu'aucun champion n'est désigné : celui que le site affiche en premier.
REFERENCE = "persistence-v1"
MODEL_NAMES = {"persistence-v1": "dernier chiffre répété", "daily-naive-v2": "même heure la veille",
               "weekly-naive-v2": "même heure la semaine précédente", "lightgbm": "LightGBM"}


SOURCE_NAMES = {"patient_quebec": "Temps aux Urgences (patient.quebec), qui reprend les données du ministère de la Santé"}


class SitesArgs(BaseModel):
    site_ids: list[str] = Field(default_factory=list, max_length=3)
    metric: Metric = "patients_waiting"


class HistoryArgs(BaseModel):
    site_id: str
    metric: Metric = "patients_waiting"
    start: AwareDatetime
    end: AwareDatetime


class ForecastArgs(BaseModel):
    site_id: str
    metric: Metric = "patients_waiting"
    horizon: Literal[1, 3, 6, 12, 24] | None = None


class ProofArgs(BaseModel):
    forecast_id: UUID


class MetricsArgs(BaseModel):
    site_id: str | None = None
    metric: Metric | None = None
    horizon: Literal[1, 3, 6, 12, 24] | None = None


class ContextArgs(BaseModel):
    day: date


class NoArgs(BaseModel):
    pass


SPECS = {
    "get_latest": (SitesArgs, "Dernier relevé publié par établissement, avec fraîcheur et preuve."),
    "compare_sites": (SitesArgs, "Comparer le dernier relevé des établissements pour un indicateur."),
    "get_usual": (SitesArgs, "Comparer le dernier relevé aux 30 derniers jours, à la même heure."),
    "get_history": (HistoryArgs, "Résumé daté d'un historique (premier, dernier, min, max, moyenne)."),
    "get_forecasts": (ForecastArgs, "Prévisions enregistrées dans le registre prospectif."),
    "get_proof": (ProofArgs, "Fiche de preuve d'une prévision : entrées, observation, erreur."),
    "get_metrics": (MetricsArgs, "Scores de validation prospective (MAE, couverture, baseline)."),
    "get_model_comparison": (NoArgs, "Comparaison des modèles sur les mêmes cibles échues."),
    "get_context": (ContextArgs, "Calendrier civil local : jour, saison, jour férié."),
    "get_source_status": (NoArgs, "Registre des sources et état de qualification."),
}


# Même seuil que le site : en dessous de dix relevés à la même heure, « d'habitude » ne veut rien dire.
HABIT_MIN = 10


def number(value):
    if value is None:
        return "non disponible"
    rounded = round(float(value), 1)
    return (f"{rounded:g}" if rounded != int(rounded) else str(int(rounded))).replace(".", ",")


def amount(value, metric):
    """« 1 personne en attente », « 22 personnes présentes », « 71 % des civières occupées »."""
    if metric == "occupancy_pct":
        return f"{number(value)} % des civières occupées"
    s = "s" if abs(value) >= 2 else ""
    return f"{number(value)} personne{s} " + ("en attente" if metric == "patients_waiting" else f"présente{s}")


MONTHS = ("janv.", "févr.", "mars", "avril", "mai", "juin", "juill.", "août", "sept.", "oct.", "nov.", "déc.")


def day_name(value):
    return f"{'1er' if value.day == 1 else value.day} {MONTHS[value.month - 1]}"


def clock(value, zone):
    local = value.astimezone(zone)
    return f"{local.hour} h {local.minute:02d}"


def stamp(value, zone):
    """« 31 déc. à 14 h 50 », à l'heure du territoire."""
    return f"{day_name(value.astimezone(zone))} à {clock(value, zone)}"


def evidence_id(site_id, raw_sha256, revision):
    return f"{site_id}:{raw_sha256}:r{revision}"


def site_name(site):
    """Nom court affiché : « HÔPITAL DE LA BAIE » devient « La Baie »."""
    return re.split(r"\b(?:DE|DU|de|du)\s+|\b[Dd]['\u2019]", site["name"])[-1].strip().title()


def error_unit(metric, value=2):
    return ("point" if metric == "occupancy_pct" else "personne") + ("s" if abs(value) >= 2 else "")


def _result(tool, args, status="ok", facts=(), evidence=(), limits=(), statements=()):
    return {"tool": tool, "args": args, "status": status, "facts": list(facts), "evidence": list(evidence),
            "limitations": list(limits), "statements": list(statements)}


def west_to_east(sites):
    """L'ordre du site : jamais selon la valeur."""
    return sorted(sites, key=lambda s: s.get("lon") or 0)


def _sites(db, territory, ids):
    sites = get_sites(db, territory)
    if ids:
        unknown = set(ids) - {s["id"] for s in sites}
        if unknown:
            raise HTTPException(422, "Au moins un permis ne relève pas du territoire.")
        sites = [s for s in sites if s["id"] in ids]
    return west_to_east(sites)


def latest_values(db, ctx, args: SitesArgs):
    facts, evidence, limits = [], [], []
    for site in _sites(db, ctx["territory"], args.site_ids):
        try:
            point = get_latest(db, site["id"])
        except HTTPException as exc:
            if exc.status_code != 404:
                raise
            limits.append(f"{site_name(site)} : aucun chiffre publié.")
            continue
        value = point["values"].get(args.metric)
        if value is None:
            limits.append(f"{site_name(site)} : ce chiffre manque dans la dernière publication.")
            continue
        ident = evidence_id(site["id"], point["raw_sha256"], point["revision"])
        facts.append({"site": site_name(site), "site_id": site["id"], "metric": args.metric, "value": value,
                      "at": point["observed_at"], "stale": bool(point.get("stale")), "evidence": ident})
        evidence.append(ident)
    return facts, evidence, limits


def sentences(facts, zone):
    """Une phrase par hôpital ; l'heure n'est dite qu'une fois si elle est la même pour tous."""
    late = " Rien de plus récent n'a été publié."
    if len(facts) > 1 and len({(f["at"], f["stale"]) for f in facts}) == 1:
        return [f"{f['site']} : {amount(f['value'], f['metric'])}." for f in facts] + [
            f"Chiffres du {stamp(facts[0]['at'], zone)}." + (late if facts[0]["stale"] else "")]
    return [f"{f['site']} : {amount(f['value'], f['metric'])}, le {stamp(f['at'], zone)}." + (late if f["stale"] else "")
            for f in facts]


def tool_get_latest(db, ctx, args: SitesArgs):
    facts, evidence, limits = latest_values(db, ctx, args)
    statements = sentences(facts, ctx["zone"])
    return _result("get_latest", args.model_dump(), "ok" if facts else "no_data", facts, evidence, limits, statements)


def tool_compare_sites(db, ctx, args: SitesArgs):
    facts, evidence, limits = latest_values(db, ctx, args)
    statements = sentences(facts, ctx["zone"])
    if len(facts) >= 2:
        high = max(facts, key=lambda f: f["value"])
        low = min(facts, key=lambda f: f["value"])
        gap = high["value"] - low["value"]
        facts.append({"derived": "difference", "value": gap})
        statements.append(f"Écart entre {high['site']} et {low['site']} : {number(gap)} {error_unit(args.metric, gap)}. "
                          "Cela ne dit pas où consulter.")
    return _result("compare_sites", args.model_dump(), "ok" if facts else "no_data", facts, evidence, limits,
                   statements)


def tool_get_usual(db, ctx, args: SitesArgs):
    """Dernier relevé face aux relevés de la même heure : la moitié centrale des jours compte comme habituelle."""
    facts, evidence, limits = latest_values(db, ctx, args)
    zone, statements = ctx["zone"], []
    for fact in list(facts):
        series = get_history(db, fact["site_id"], args.metric, fact["at"] - timedelta(days=30), fact["at"], 2000)
        hour = fact["at"].astimezone(zone).hour
        same = [p["value"] for p in series["items"] if p["value"] is not None and p["observed_at"] < fact["at"]
                and p["observed_at"].astimezone(zone).hour == hour]
        now = f"{fact['site']} : {amount(fact['value'], args.metric)} le {stamp(fact['at'], zone)}"
        if len(same) < HABIT_MIN:
            statements.append(now + ".")
            limits.append(f"{fact['site']} : pas encore assez de jours pour parler d'habitude.")
            continue
        low, _, high = statistics.quantiles(same, n=4, method="inclusive")
        # Relevés entiers : l'entier intérieur garde le même verdict, et la fourchette ne contredit pas la phrase.
        low, high = math.ceil(low), math.floor(high)
        verdict = "plus que" if fact["value"] > high else "moins que" if fact["value"] < low else "comme"
        facts += [{"site": fact["site"], "value": v} for v in (low, high, len(same))]
        usual = f"à {number(low)}" if low == high else f"entre {number(low)} et {number(high)}"
        statements.append(f"{now}, {verdict} d'habitude. À la même heure, un jour sur deux, c'était {usual} "
                          f"({len(same)} jours comptés).")
    return _result("get_usual", args.model_dump(), "ok" if facts else "no_data", facts, evidence, limits, statements)


def tool_get_history(db, ctx, args: HistoryArgs):
    site = _sites(db, ctx["territory"], [args.site_id])[0]
    series = get_history(db, site["id"], args.metric, args.start, args.end, 2000)
    points = [p for p in series["items"] if p["value"] is not None]
    args_dump = args.model_dump(mode="json")
    if len(points) < 2 or series["next_cursor"]:
        return _result("get_history", args_dump, "no_data",
                       limits=[f"{site_name(site)} : pas assez de chiffres sur cette période, ou période trop longue."])
    zone = ctx["zone"]
    values = [p["value"] for p in points]
    first, last = points[0], points[-1]
    mean = math.fsum(values) / len(values)
    expected = max(1, round((args.end - args.start) / timedelta(hours=1)))
    facts = [{"site": site_name(site), "value": v} for v in (first["value"], last["value"], min(values),
                                                             max(values), round(mean, 1), len(points))]
    ids = [evidence_id(site["id"], p["raw_sha256"], p["revision"]) for p in (first, last)]
    statements = [f"{site_name(site)} : {amount(first['value'], args.metric)} le {stamp(first['observed_at'], zone)}, "
                  f"puis {number(last['value'])} le {stamp(last['observed_at'], zone)}. "
                  f"Sur {len(points)} chiffres publiés : entre {number(min(values))} et {number(max(values))}, "
                  f"{number(round(mean, 1))} en moyenne."]
    limits = []
    if len(points) < 0.8 * expected:
        limits.append(f"{site_name(site)} : {len(points)} chiffres publiés pour environ {expected} heures, il en manque.")
    return _result("get_history", args_dump, "ok", facts, ids, limits, statements)


def _gated(tool, args):
    return _result(tool, args, "awaiting_g1", limits=[
        "Les prévisions n'ont pas encore commencé (revue G1 en attente)."])


def tool_get_forecasts(db, ctx, args: ForecastArgs):
    dump = args.model_dump()
    if not ledger_ready(db):
        return _gated("get_forecasts", dump)
    site = _sites(db, ctx["territory"], [args.site_id])[0]
    rows = [r for r in list_forecasts(db, site["id"], metric=args.metric, horizon=args.horizon, limit=50)
            if r["status"] != "abstained" and r["evaluation_status"] == "awaiting_target"]
    if not rows:
        return _result("get_forecasts", dump, "no_data", limits=[f"{site_name(site)} : aucune prévision à venir."])
    zone = ctx["zone"]
    # Une ligne par échéance : le modèle de référence, à sa dernière émission.
    rows = [r for r in rows if r["model_version"] == REFERENCE] or rows
    latest = {}
    for r in sorted(rows, key=lambda r: r["generated_at"]):
        latest[r["horizon_h"]] = r
    rows = [latest[h] for h in sorted(latest)]
    facts, statements = [], []
    for r in rows:
        facts += [{"value": v} for v in (r["point"], r["q10"], r["q90"], r["horizon_h"]) if v is not None]
        interval = (f", entre {number(r['q10'])} et {number(r['q90'])} huit fois sur dix" if r["q10"] is not None else "")
        steady = " si rien ne change" if r["model_version"] == REFERENCE else ""
        statements.append(f"{site_name(site)}, vers {clock(r['target_at'], zone)} le "
                          f"{day_name(r['target_at'].astimezone(zone))} : {amount(r['point'], r['metric'])}{steady}{interval}. "
                          f"Prévision faite à {clock(r['generated_at'], zone)}.")
    return _result("get_forecasts", dump, "ok", facts, [f"forecast:{r['id']}" for r in rows],
                   ["Les prévisions sont encore à l'essai."], statements)


def tool_get_proof(db, ctx, args: ProofArgs):
    dump = args.model_dump(mode="json")
    if not ledger_ready(db):
        return _gated("get_proof", dump)
    proof = get_proof(db, args.forecast_id)
    f, zone = proof["forecast"], ctx["zone"]
    if f["role"] == "shadow":
        return _result("get_proof", dump, "no_data", limits=[
            "Cette prévision vient d'un modèle en ombre, encore à l'essai : seuls ses scores sont présentés."])
    facts = [{"value": v} for v in (f["point"], f["actual"], f["error"], f["horizon_h"]) if v is not None]
    text = (f"Prévu : {number(f['point'])} pour le {stamp(f['target_at'], zone)}, "
            f"prévision faite le {stamp(f['generated_at'], zone)}.")
    if f["actual"] is not None:
        text += f" Arrivé : {number(f['actual'])}, soit un écart de {number(f['error'])}."
    else:
        text += " Le vrai chiffre n'est pas encore publié." if f["evaluation_status"] in (
            "awaiting_target", "pending") else " Aucun chiffre ne permet de la vérifier."
    failed = [k for k, v in proof["checks"].items() if v is False]
    limits = [f"Contrôle non satisfait : {k}." for k in failed]
    return _result("get_proof", dump, "ok", facts, [f"forecast:{f['id']}"], limits, [text])


def tool_get_metrics(db, ctx, args: MetricsArgs):
    dump = args.model_dump()
    if not ledger_ready(db):
        return _gated("get_metrics", dump)
    metric = args.metric or "patients_waiting"
    rows = [r for r in validation_metrics(db, site=args.site_id, metric=metric, horizon=args.horizon)
            if r["n"] and r["model_version"] == REFERENCE]
    if not rows:
        return _result("get_metrics", dump, "no_data", limits=["Aucune prévision échue n'a encore été vérifiée."])
    names = {s["id"]: site_name(s) for s in get_sites(db, ctx["territory"])}
    facts, by_site = [], defaultdict(list)
    for r in rows:
        facts += [{"value": v} for v in (r["mae"], r["n"], r["eligible"], r["horizon_h"])]
        by_site[r["site_id"]].append(f"{number(r['mae'])} {error_unit(metric, r['mae'])} à {r['horizon_h']} h "
                                     f"({r['n']} comparées sur {r['eligible']})")
    statements = [f"{names.get(site, 'Hôpital')}, {SUBJECT[metric]} : la prévision se trompe en moyenne de "
                  + ", ".join(parts) + "." for site, parts in by_site.items()]
    return _result("get_metrics", dump, "ok", facts, ["validation:metrics"],
                   [f"Méthode affichée sur le site : {MODEL_NAMES[REFERENCE]}."], statements)


def tool_get_model_comparison(db, ctx, args: NoArgs):
    """Erreur moyenne de chaque modèle sur l'attente, tous hôpitaux réunis, échéance par échéance."""
    if not ledger_ready(db):
        return _gated("get_model_comparison", {})
    sites = {s["id"] for s in get_sites(db, ctx["territory"])}
    groups = defaultdict(lambda: defaultdict(list))
    for r in validation_metrics(db, metric="patients_waiting"):
        if r["n"] and r["site_id"] in sites:
            groups[r["horizon_h"]][r["model_version"]].append(r)
    if not groups:
        return _result("get_model_comparison", {}, "no_data",
                       limits=["Aucune prévision échue n'a encore été vérifiée."])
    facts, statements, left_out = [], [], set()
    for horizon, models in sorted(groups.items()):
        totals = {name: sum(r["n"] for r in rows) for name, rows in models.items()}
        scores = []
        for name, rows in models.items():
            # Un modèle jugé sur bien moins d'échéances que les autres ne se compare pas.
            if totals[name] < 0.9 * max(totals.values()):
                left_out.add(MODEL_NAMES.get(name, name))
                continue
            scores.append((sum(r["mae"] * r["n"] for r in rows) / totals[name], totals[name], name,
                           " (à l'essai)" if rows[0]["role"] == "shadow" else ""))
        facts += [{"value": horizon}] + [{"value": v} for mae, n, *_ in scores for v in (mae, n)]
        statements.append(f"À {horizon} h, erreur moyenne sur l'attente, tous hôpitaux réunis : " + ", ".join(
            f"{MODEL_NAMES.get(name, name)}{shadow} {number(mae)} sur {n} prévisions"
            for mae, n, name, shadow in sorted(scores)) + ".")
    limits = ["Le bilan est en cours : aucun modèle n'est encore choisi. Un modèle à l'essai n'est pas affiché."]
    if left_out:
        limits.append("Trop peu de prévisions comparées pour juger : " + ", ".join(sorted(left_out)) + ".")
    return _result("get_model_comparison", {}, "ok", facts, ["validation:metrics"], limits, statements)


def tool_get_context(db, ctx, args: ContextArgs):
    day = civil_day(args.day, ctx["zone"].key)
    holiday = f"jour férié ({day['holiday']})" if day["holiday"] else "pas un jour férié"
    coming = next(d for d in (args.day + timedelta(days=n) for n in range(1, 366)) if holiday_on(d)[0])
    statement = (f"Le {day_name(args.day)} {args.day.year} est un {day['weekday']}, {day['season']}, {holiday}. "
                 f"Prochain jour férié : {holiday_on(coming)[0]}, le {day_name(coming)} {coming.year}.")
    if day["hours_in_day"] != 24:
        statement += f" Changement d'heure ce jour-là : {day['hours_in_day']} heures."
    return _result("get_context", args.model_dump(mode="json"), "ok", [{"value": day["hours_in_day"]}],
                   ["calendrier:" + args.day.isoformat()], [], [statement])


def tool_get_source_status(db, ctx, args: NoArgs):
    sources = source_registry()
    active = [s["id"] for s in sources if s["enabled"] and s["qualification_status"] == "qualified"]
    names = ", ".join(SOURCE_NAMES.get(s, s) for s in active)
    statement = f"Les chiffres viennent de {names}." if active else "Aucune source n'est lue en ce moment."
    others = len(sources) - len(active)
    if others:
        statement += f" {others} autres sources ont été étudiées, sans être utilisées."
    return _result("get_source_status", {}, "ok", [{"value": len(active)}, {"value": others}], ["registre:sources"],
                   [], [statement])


HANDLERS = {
    "get_latest": tool_get_latest, "compare_sites": tool_compare_sites, "get_history": tool_get_history,
    "get_usual": tool_get_usual,
    "get_forecasts": tool_get_forecasts, "get_proof": tool_get_proof, "get_metrics": tool_get_metrics,
    "get_model_comparison": tool_get_model_comparison, "get_context": tool_get_context,
    "get_source_status": tool_get_source_status,
}


def run(db, ctx, name, raw_args):
    if name not in HANDLERS:
        raise ValueError("Outil non autorisé.")
    args = SPECS[name][0].model_validate(raw_args)
    return HANDLERS[name](db, ctx, args)


def now_utc():
    return datetime.now(UTC)
