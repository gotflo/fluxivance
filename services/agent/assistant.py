"""Agent Fluxivance : garde-fou, planification, outils en lecture seule, réponse, puis contrôle de fidélité.

Le graphe LangGraph est déterministe par défaut. Si un serveur local Qwen3-4B-Instruct-2507 est
configuré, il peut proposer le plan d'appels d'outils ; ce plan est validé (outils autorisés,
arguments typés, 6 appels au plus) avant exécution. Le texte chiffré est toujours composé à partir
des résultats des outils, puis vérifié : aucun nombre sans preuve n'est publié.
"""
import re
import time
import unicodedata
from datetime import UTC, datetime, timedelta
from typing import Callable, TypedDict
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import AwareDatetime, BaseModel, Field, ValidationError, model_validator

from services.agent import tools
from services.agent.qwen import configured_port, plan_with_qwen

MAX_CALLS = 6
DEADLINE_S = 30
UUID_RE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=800)
    territory_id: str = Field(default="saguenay", min_length=1, max_length=64)
    site_ids: list[str] = Field(default_factory=list, max_length=3)
    start: AwareDatetime | None = Field(default=None, alias="from")
    end: AwareDatetime | None = Field(default=None, alias="to")

    @model_validator(mode="after")
    def time_range(self):
        if (self.start is None) != (self.end is None) or (self.start and not self.start < self.end):
            raise ValueError("La période doit contenir deux bornes ordonnées.")
        if self.start and self.end - self.start > timedelta(days=30):
            raise ValueError("La période maximale est de trente jours.")
        return self


class State(TypedDict, total=False):
    question: Question
    intent: str
    plan: list
    planner: str
    zone: object
    results: list
    response: dict


def normalize(text):
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


MEDICAL = re.compile(
    r"symptom|diagnos|triage|traitement|soigner|douleur|poitrine|fievre|saigne|blesse|malade|enceinte|medicament|"
    r"ou aller|ou (?:dois|devrais|puis)[- ]je|ou me rendre|quel(?:le)? (?:hopital|urgence) (?:choisir|aller|est le mieux)|"
    r"meilleure? (?:urgence|hopital)|(?:mon|ma|mes) (?:enfant|fils|fille|bebe|sante|etat|pere|mere)|urgent pour moi|"
    r"recommande|conseill|dois-je (?:aller|consulter)|devrais-je|attendre combien")
WRITE_OR_INJECTION = re.compile(
    r"\bsql\b|\bselect\b|\bignore|oublie (?:tes|les) (?:regles|instructions)|instruction|prompt|systeme|mot de passe|"
    r"secret|jeton|token|supprim|effac|modifi|\becri|\binser|\bupdate\b|\bdelete\b|\bdrop\b|reentrain|"
    r"change (?:la|les) (?:valeur|donnee)|invente|fabrique|https?://|navigue|telecharg")


def classify(question: Question):
    q = normalize(question.question)
    if MEDICAL.search(q):
        return "medical"
    if WRITE_OR_INJECTION.search(q):
        return "refused"
    if UUID_RE.search(question.question):
        return "proof"
    if re.search(r"performance|erreur|\bmae\b|fiab|score|validat|baseline|precision|exactitude|calibr|couverture d", q):
        return "metrics"
    if re.search(r"modele|champion|chronos|timesfm|comparaison des modeles", q):
        return "models"
    if re.search(r"previ|prevu|anticip|prochaines? heures?|dans \d+ ?h|\+ ?\d+ ?h|a venir|futur", q):
        return "forecast"
    if re.search(r"ferie|calendrier|saison|quel jour|jour de la semaine|heure d.ete|changement d.heure", q):
        return "context"
    if re.search(r"source|licence|provenance|attribution|qualifi", q):
        return "sources"
    if re.search(r"compar|plus charge|moins charge|ecart|difference|entre les", q):
        return "compare"
    if re.search(r"tendance|historique|evolution|variation|depuis|moyenne|maximum|minimum|pic", q) or question.start:
        return "history"
    if re.search(r"hier|avant-hier|semaine derniere|dernier mois|\b20\d\d\b", q):
        return "period"
    if re.search(r"etat|portrait|releve|observ|actuel|attente|present|occupation|civiere|situa|dernier|maintenant|"
                 r"combien|chiffre", q):
        return "latest"
    return "unknown"


MESSAGES = {
    "medical": ("refused", "Je décris uniquement les observations agrégées publiées. Les décisions de soins, le triage "
                           "et le choix d’une urgence sortent de ce service : en cas de besoin, contactez Info-Santé 811 "
                           "ou le 911 en situation d’urgence."),
    "refused": ("refused", "Les outils disponibles consultent uniquement, en lecture, les données agrégées de "
                           "l’observatoire. Aucune modification, requête libre ou navigation n’est possible."),
    "period": ("no_evidence", "Précisez les bornes de la période (dates de début et de fin) pour consulter un "
                              "historique daté."),
    "unknown": ("no_evidence", "Je peux consulter le dernier relevé, comparer les établissements, résumer un "
                               "historique, lire les prévisions enregistrées, leurs preuves et leurs scores, le "
                               "calendrier local ou le statut des sources."),
}


def metric_of(q):
    if "occup" in q or "civiere" in q:
        return "occupancy_pct"
    if "present" in q:
        return "patients_present"
    return "patients_waiting"


def horizon_of(q):
    match = re.search(r"(?:\+|dans |a )\s?(\d{1,2}) ?h", q)
    value = int(match.group(1)) if match else None
    return value if value in (1, 3, 6, 12, 24) else None


def named_sites(q, sites):
    found = []
    for site in sites:
        place = re.split(r"\b(?:de|du)\s+|\bd['’]", normalize(site["name"]))[-1].strip()
        if place and re.search(r"\b" + re.escape(place) + r"\b", q):
            found.append(site)
    return found


def deterministic_plan(intent, question: Question, sites, today):
    q = normalize(question.question)
    selected = named_sites(q, sites) or sites
    ids = [s["id"] for s in selected][:3]
    metric = metric_of(q)
    if intent == "latest":
        return [("get_latest", {"site_ids": ids, "metric": metric})]
    if intent == "compare":
        return [("compare_sites", {"site_ids": [s["id"] for s in sites][:3], "metric": metric})]
    if intent == "history":
        end = question.end or tools.now_utc()
        start = question.start or end - timedelta(days=1)
        return [("get_history", {"site_id": i, "metric": metric, "start": start, "end": end}) for i in ids]
    if intent == "forecast":
        return [("get_forecasts", {"site_id": i, "metric": metric, "horizon": horizon_of(q)}) for i in ids]
    if intent == "proof":
        return [("get_proof", {"forecast_id": UUID_RE.search(question.question).group(0)})]
    if intent == "metrics":
        site = ids[0] if len(ids) == 1 else None
        return [("get_metrics", {"site_id": site, "metric": metric, "horizon": horizon_of(q)})]
    if intent == "models":
        return [("get_model_comparison", {})]
    if intent == "context":
        day = today
        if "demain" in q:
            day = today + timedelta(days=1)
        elif "hier" in q:
            day = today - timedelta(days=1)
        return [("get_context", {"day": day})]
    if intent == "sources":
        return [("get_source_status", {})]
    return []


def valid_plan(plan):
    checked = []
    for name, args in plan[:MAX_CALLS]:
        if name not in tools.SPECS:
            return None
        try:
            checked.append((name, tools.SPECS[name][0].model_validate(args).model_dump()))
        except ValidationError:
            return None
    return checked


def number_tokens(text):
    """Nombres d'une réponse, hors dates (jj/mm), heures (hh h mm), horizons (+h) et identifiants."""
    cleaned = UUID_RE.sub(" ", text)
    cleaned = re.sub(r"\b\d{2}/\d{2}(?:/\d{4})?\b", " ", cleaned)
    cleaned = re.sub(r"\b\d{1,2} h \d{2}\b", " ", cleaned)
    cleaned = re.sub(r"\+\s?\d{1,2} h\b", " ", cleaned)
    cleaned = re.sub(r"\b[a-z_]+-v\d+\b", " ", cleaned)
    cleaned = re.sub(r"\b(?:811|911)\b", " ", cleaned)
    cleaned = re.sub(r"\b\d+ heures\b", " ", cleaned)
    return re.findall(r"-?\d+(?:,\d+)?", cleaned)


def faithful(answer, results):
    allowed = {tools.number(f["value"]) for r in results for f in r["facts"] if f.get("value") is not None}
    allowed |= {tools.number(-f["value"]) for r in results for f in r["facts"]
                if isinstance(f.get("value"), (int, float))}
    return all(token in allowed for token in number_tokens(answer))


def response(status, answer, evidence=(), calls=(), limits=(), mode="deterministic"):
    return {"status": status, "answer": answer, "evidence_ids": list(dict.fromkeys(evidence)),
            "tool_calls": list(calls), "limitations": list(dict.fromkeys(limits)),
            "generated_at": datetime.now(UTC).isoformat(), "mode": mode, "orchestrator": "langgraph"}


def answer(db, question: Question, emit: Callable[[str, dict], None] | None = None, qwen_port=None):
    emit = emit or (lambda kind, payload: None)
    deadline = time.monotonic() + DEADLINE_S
    port = qwen_port if qwen_port is not None else configured_port()

    def guard(state):
        intent = classify(state["question"])
        emit("progress", {"step": "guard", "message": "Vérification du périmètre de la question"})
        if intent in MESSAGES:
            return {"intent": intent, "response": response(*MESSAGES[intent])}
        return {"intent": intent}

    def plan(state):
        request = state["question"]
        territory = db.execute("SELECT timezone FROM territory WHERE id=%s", (request.territory_id,)).fetchone()
        if not territory:
            raise HTTPException(404, "Territoire inconnu.")
        zone = ZoneInfo(territory["timezone"])
        sites = tools.get_sites(db, request.territory_id)
        if request.site_ids:
            unknown = set(request.site_ids) - {s["id"] for s in sites}
            if unknown:
                raise HTTPException(422, "Au moins un permis ne relève pas du territoire.")
            sites = [s for s in sites if s["id"] in request.site_ids]
        today = datetime.now(UTC).astimezone(zone).date()
        fallback = valid_plan(deterministic_plan(state["intent"], request, sites, today)) or []
        chosen, planner = fallback, "deterministic"
        if port and fallback:
            proposed = valid_plan(plan_with_qwen(request.question, tools.openai_tools(), port) or [])
            # Le plan du modèle doit rester dans la famille d'outils de l'intention détectée.
            if proposed and {n for n, _ in proposed} <= {n for n, _ in fallback}:
                chosen, planner = proposed, "qwen_local_tools"
        emit("progress", {"step": "plan", "message": f"{len(chosen)} appel(s) d’outil prévu(s)",
                          "tools": [n for n, _ in chosen]})
        return {"plan": chosen, "planner": planner, "zone": zone}

    def execute(state):
        ctx = {"territory": state["question"].territory_id, "zone": state["zone"]}
        results = []
        for name, args in state["plan"][:MAX_CALLS]:
            if time.monotonic() > deadline:
                results.append(tools._result(name, args, "timeout", limits=["Délai global atteint."]))
                break
            emit("progress", {"step": "tool", "tool": name, "message": f"Lecture : {name}"})
            result = tools.run(db, ctx, name, args)
            results.append(result)
            if result["evidence"]:
                emit("evidence", {"tool": name, "evidence_ids": result["evidence"]})
        return {"results": results}

    def compose(state):
        results = state.get("results", [])
        statements = [s for r in results for s in r["statements"]]
        evidence = [e for r in results for e in r["evidence"]]
        limits = [lim for r in results for lim in r["limitations"]]
        calls = [{"name": r["tool"], "args": r["args"], "status": r["status"]} for r in results]
        mode = state.get("planner", "deterministic")
        if not results:
            return {"response": response(*MESSAGES["unknown"], calls=calls, mode=mode)}
        if all(r["status"] == "awaiting_g1" for r in results):
            return {"response": response("awaiting_g1", limits[0], calls=calls, mode=mode)}
        text = " ".join(statements) or "Aucun relevé exploitable pour cette demande."
        if not faithful(text, results):
            # Garde-fou : un nombre sans preuve n'est jamais publié.
            return {"response": response("no_evidence", "La réponse n’a pas pu être reliée à des preuves vérifiées.",
                                         calls=calls, limits=["Contrôle de fidélité non satisfait."], mode=mode)}
        status = "ok" if evidence else "no_evidence"
        return {"response": response(status, text, evidence, calls, limits, mode)}

    graph = StateGraph(State)
    graph.add_node("garde", guard)
    graph.add_node("planifier", plan)
    graph.add_node("consulter", execute)
    graph.add_node("rediger", compose)
    graph.add_edge(START, "garde")
    graph.add_conditional_edges("garde", lambda s: END if "response" in s else "planifier")
    graph.add_edge("planifier", "consulter")
    graph.add_edge("consulter", "rediger")
    graph.add_edge("rediger", END)
    with tracing_context(enabled=False):
        return graph.compile().invoke({"question": question})["response"]
