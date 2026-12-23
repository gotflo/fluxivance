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
UNITS = {"patients_waiting": "personnes en attente", "patients_present": "personnes présentes",
         "occupancy_pct": "% d'occupation des civières"}
SHORT = {"patients_waiting": "en attente", "patients_present": "présents", "occupancy_pct": "% d'occupation"}
SUBJECT = {"patients_waiting": "personnes en attente", "patients_present": "personnes présentes",
           "occupancy_pct": "occupation des civières"}
# Modèle de référence du service tant qu'aucun champion n'est désigné : celui que le site affiche en premier.
REFERENCE = "persistence-v1"
MODEL_NAMES = {"persistence-v1": "persistance", "daily-naive-v2": "même heure la veille",
               "weekly-naive-v2": "même heure la semaine précédente", "lightgbm": "LightGBM"}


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


def stamp(value, zone):
    return value.astimezone(zone).strftime("%d/%m à %H h %M")


def evidence_id(site_id, raw_sha256, revision):
    return f"{site_id}:{raw_sha256}:r{revision}"


def site_name(site):
    """Nom court affiché : « HÔPITAL DE LA BAIE » devient « La Baie »."""
    return re.split(r"\b(?:DE|DU|de|du)\s+|\b[Dd]['\u2019]", site["name"])[-1].strip().title()


def error_unit(metric):
    return "points" if metric == "occupancy_pct" else "personnes"


def _result(tool, args, status="ok", facts=(), evidence=(), limits=(), statements=()):
    return {"tool": tool, "args": args, "status": status, "facts": list(facts), "evidence": list(evidence),
            "limitations": list(limits), "statements": list(statements)}


def _sites(db, territory, ids):
    sites = get_sites(db, territory)
    if ids:
        unknown = set(ids) - {s["id"] for s in sites}
        if unknown:
            raise HTTPException(422, "Au moins un permis ne relève pas du territoire.")
        sites = [s for s in sites if s["id"] in ids]
    return sites


def latest_values(db, ctx, args: SitesArgs):
    facts, evidence, limits = [], [], []
    for site in _sites(db, ctx["territory"], args.site_ids):
        try:
            point = get_latest(db, site["id"])
        except HTTPException as exc:
            if exc.status_code != 404:
                raise
            limits.append(f"{site_name(site)} : aucun relevé archivé.")
            continue
        value = point["values"].get(args.metric)
        if value is None:
            limits.append(f"{site_name(site)} : mesure absente au dernier relevé.")
            continue
        ident = evidence_id(site["id"], point["raw_sha256"], point["revision"])
        facts.append({"site": site_name(site), "site_id": site["id"], "metric": args.metric, "value": value,
                      "at": point["observed_at"], "stale": bool(point.get("stale")), "evidence": ident})
        evidence.append(ident)
    return facts, evidence, limits


def tool_get_latest(db, ctx, args: SitesArgs):
    facts, evidence, limits = latest_values(db, ctx, args)
    zone = ctx["zone"]
    statements = [f"{f['site']} : {number(f['value'])} {UNITS[f['metric']]} au relevé du {stamp(f['at'], zone)}."
                  + (" Ce relevé est périmé." if f["stale"] else "") for f in facts]
    return _result("get_latest", args.model_dump(), "ok" if facts else "no_data", facts, evidence, limits, statements)


def tool_compare_sites(db, ctx, args: SitesArgs):
    facts, evidence, limits = latest_values(db, ctx, args)
    zone = ctx["zone"]
    statements = [f"{f['site']} : {number(f['value'])} {SHORT[f['metric']]} ({stamp(f['at'], zone)})."
                  for f in facts]
    if len(facts) >= 2:
        high = max(facts, key=lambda f: f["value"])
        low = min(facts, key=lambda f: f["value"])
        gap = high["value"] - low["value"]
        facts.append({"derived": "difference", "value": gap})
        statements.append(f"Écart observé entre {high['site']} et {low['site']} : {number(gap)} "
                          f"{'points' if args.metric == 'occupancy_pct' else 'personnes'}. "
                          "Cette comparaison décrit des stocks publiés, pas une recommandation.")
    if any(f.get("stale") for f in facts):
        limits.append("Au moins un relevé comparé est périmé.")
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
        now = f"{fact['site']} : {number(fact['value'])} {UNITS[args.metric]} au relevé du {stamp(fact['at'], zone)}"
        if len(same) < HABIT_MIN:
            statements.append(now + ".")
            limits.append(f"{fact['site']} : pas assez de jours archivés pour parler d'habitude.")
            continue
        low, _, high = statistics.quantiles(same, n=4, method="inclusive")
        # Relevés entiers : l'entier intérieur garde le même verdict, et la fourchette ne contredit pas la phrase.
        low, high = math.ceil(low), math.floor(high)
        verdict = "plus que" if fact["value"] > high else "moins que" if fact["value"] < low else "comme"
        facts += [{"site": fact["site"], "value": v} for v in (low, high, len(same))]
        usual = f"à {number(low)}" if low == high else f"entre {number(low)} et {number(high)}"
        statements.append(f"{now}, {verdict} d'habitude. À cette heure, la moitié des {len(same)} jours d'avant "
                          f"était {usual}.")
    return _result("get_usual", args.model_dump(), "ok" if facts else "no_data", facts, evidence, limits, statements)


def tool_get_history(db, ctx, args: HistoryArgs):
    site = _sites(db, ctx["territory"], [args.site_id])[0]
    series = get_history(db, site["id"], args.metric, args.start, args.end, 2000)
    points = [p for p in series["items"] if p["value"] is not None]
    args_dump = args.model_dump(mode="json")
    if len(points) < 2 or series["next_cursor"]:
        return _result("get_history", args_dump, "no_data",
                       limits=[f"{site_name(site)} : historique insuffisant ou période trop étendue."])
    zone = ctx["zone"]
    values = [p["value"] for p in points]
    first, last = points[0], points[-1]
    mean = math.fsum(values) / len(values)
    expected = max(1, round((args.end - args.start) / timedelta(hours=1)))
    facts = [{"site": site_name(site), "value": v} for v in (first["value"], last["value"], min(values),
                                                             max(values), round(mean, 1), len(points))]
    ids = [evidence_id(site["id"], p["raw_sha256"], p["revision"]) for p in (first, last)]
    statements = [f"{site_name(site)} : {number(first['value'])} {UNITS[args.metric]} le {stamp(first['observed_at'], zone)}, "
                  f"puis {number(last['value'])} le {stamp(last['observed_at'], zone)}. "
                  f"Sur {len(points)} relevés : minimum {number(min(values))}, maximum {number(max(values))}, "
                  f"moyenne {number(round(mean, 1))}."]
    limits = []
    if len(points) < 0.8 * expected:
        limits.append(f"{site_name(site)} : {len(points)} relevés pour environ {expected} heures, des trous existent.")
    return _result("get_history", args_dump, "ok", facts, ids, limits, statements)


def _gated(tool, args):
    return _result(tool, args, "awaiting_g1", limits=[
        "Le registre prospectif attend la revue G1 : aucune prévision ni mesure de performance n'est publiée."])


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
        interval = (f", intervalle {number(r['q10'])} à {number(r['q90'])}" if r["q10"] is not None else "")
        statements.append(f"{site_name(site)}, +{r['horizon_h']} h : {number(r['point'])} {UNITS[r['metric']]} selon la "
                          f"prévision pour le {stamp(r['target_at'], zone)}{interval} "
                          f"(modèle {MODEL_NAMES.get(r['model_version'], r['model_version'])}, émise le "
                          f"{stamp(r['generated_at'], zone)}).")
    return _result("get_forecasts", dump, "ok", facts, [f"forecast:{r['id']}" for r in rows],
                   ["Prévision expérimentale : aucune qualification prédictive n'est encore prononcée."], statements)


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
    text = (f"Prévision {f['id']} : {number(f['point'])} pour le {stamp(f['target_at'], zone)}, "
            f"émise le {stamp(f['generated_at'], zone)} ({f['model_version']}).")
    if f["actual"] is not None:
        text += f" Observé : {number(f['actual'])}, erreur {number(f['error'])}."
    else:
        text += f" État du rapprochement : {f['evaluation_status']}."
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
        by_site[r["site_id"]].append(f"{number(r['mae'])} {error_unit(metric)} à +{r['horizon_h']} h "
                                     f"({r['n']} vérifiées sur {r['eligible']} éligibles)")
    statements = [f"{names.get(site, 'Établissement')}, {SUBJECT[metric]}, erreur moyenne (MAE) des prévisions : "
                  + ", ".join(parts) + "." for site, parts in by_site.items()]
    return _result("get_metrics", dump, "ok", facts, ["validation:metrics"],
                   [f"Modèle de référence : {MODEL_NAMES[REFERENCE]}."], statements)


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
                           " en ombre" if rows[0]["role"] == "shadow" else ""))
        facts += [{"value": v} for mae, n, *_ in scores for v in (mae, n)]
        statements.append(f"À +{horizon} h, erreur moyenne (MAE) sur l'attente, trois hôpitaux réunis : " + ", ".join(
            f"{MODEL_NAMES.get(name, name)}{shadow} {number(mae)} ({n} vérifiées)"
            for mae, n, name, shadow in sorted(scores)) + ".")
    limits = ["Bilan en cours : aucun champion n'est désigné. Un modèle en ombre est à l'essai et n'est pas publié."]
    if left_out:
        limits.append("Trop peu de prévisions vérifiées pour comparer : " + ", ".join(sorted(left_out)) + ".")
    return _result("get_model_comparison", {}, "ok", facts, ["validation:metrics"], limits, statements)


def tool_get_context(db, ctx, args: ContextArgs):
    day = civil_day(args.day, ctx["zone"].key)
    holiday = day["holiday"] or "aucun jour férié"
    coming = next(d for d in (args.day + timedelta(days=n) for n in range(1, 366)) if holiday_on(d)[0])
    statement = (f"Le {args.day.strftime('%d/%m/%Y')} est un {day['weekday']} ({day['season']}), {holiday}. "
                 f"Prochain jour férié : {holiday_on(coming)[0]}, le {coming.strftime('%d/%m/%Y')}. "
                 f"Journée de {day['hours_in_day']} heures, "
                 f"{'sans' if day['hours_in_day'] == 24 else 'avec'} changement d'heure.")
    return _result("get_context", args.model_dump(mode="json"), "ok", [{"value": day["hours_in_day"]}],
                   ["calendrier:" + args.day.isoformat()], [], [statement])


def tool_get_source_status(db, ctx, args: NoArgs):
    sources = source_registry()
    active = [s["id"] for s in sources if s["enabled"] and s["qualification_status"] == "qualified"]
    statement = ("Source de collecte active : " + ", ".join(active) + "." if active else "La collecte est désactivée.")
    others = len(sources) - len(active)
    if others:
        statement += f" {others} autres ressources sont documentées mais désactivées."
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
