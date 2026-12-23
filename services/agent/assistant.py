"""Agent Fluxivance : garde, planification, lectures seules, réponse, puis contrôle de fidélité.

La garde refuse d'abord, sans modèle, ce qui est médical ou demande une écriture. Si un serveur local
Qwen3-4B-Instruct-2507 est configuré, il choisit ensuite les lectures ; il peut aussi refuser ou déclarer la question
hors sujet, jamais lever un refus de la garde. Sans lui, une lecture déterministe prudente prend le relais. Le texte
chiffré est toujours composé à partir des résultats des outils, puis vérifié : aucun nombre sans preuve n'est publié.
"""
import re
import time
from datetime import UTC, datetime, timedelta
from typing import Callable, TypedDict
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import AwareDatetime, BaseModel, Field, ValidationError, model_validator

from services.agent import periods, tools
from services.agent.comprehension import (HORIZONS, UUID_RE, classify, horizon_of, metric_of, named_sites,
                                          nearest_horizon, normalize, period_of)
from services.agent.qwen import configured_port, plan_with_qwen

MAX_CALLS = 6
DEADLINE_S = 30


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
    plan: list
    planner: str
    zone: object
    results: list
    response: dict


HELP = "Pour un besoin de santé, appelez Info-Santé au 811. En détresse, le 988 répond jour et nuit. Urgence : 911."
MESSAGES = {
    "medical": ("refused", "Je décris uniquement les observations publiées, sans avis médical ni choix d'un hôpital. "
                           + HELP),
    "refused": ("refused", "Je peux seulement lire les données de l'observatoire. Aucune modification, consigne "
                           "cachée ou navigation n'est possible."),
    "delay": ("no_evidence", "La source publie le nombre de personnes en attente, pas la durée d'attente. Demandez par "
                             "exemple : combien de personnes attendent à Chicoutimi ? " + HELP),
    "period": ("no_evidence", "Précisez les bornes de la période (dates de début et de fin) pour consulter un "
                              "historique daté."),
    "unknown": ("no_evidence", "Je n'ai pas de donnée sûre pour cette question. Je peux donner le dernier relevé des "
                               "trois hôpitaux, les comparer, résumer un historique, lire les prévisions, leurs preuves "
                               "et leurs scores, le calendrier ou les sources. Les heures les plus chargées sont à la "
                               "page Habitudes. " + HELP),
}


def deterministic_plan(intent, question: Question, sites, now):
    q = normalize(question.question)
    selected = named_sites(q, sites)[0]
    ids = [s["id"] for s in selected or sites][:3]
    metric, horizon = metric_of(q), horizon_of(q)
    if intent in ("forecast", "metrics") and horizon not in (None, *HORIZONS):
        return []
    if intent == "forecast" and horizon is None:
        horizon = nearest_horizon(q, now)
        if horizon == 0:
            return []
    if intent == "latest":
        return [("get_latest", {"site_ids": ids, "metric": metric})]
    if intent == "usual":
        return [("get_usual", {"site_ids": ids, "metric": metric})]
    if intent == "compare":
        compared = selected if len(selected) > 1 and "autres" not in q else sites
        return [("compare_sites", {"site_ids": [s["id"] for s in compared][:3], "metric": metric})]
    if intent == "history":
        period = (question.start, question.end) if question.start else period_of(q, now)
        return [("get_history", {"site_id": i, "metric": metric, "start": period[0], "end": period[1]})
                for i in ids] if period else []
    if intent == "forecast":
        return [("get_forecasts", {"site_id": i, "metric": metric, "horizon": horizon}) for i in ids]
    if intent == "proof":
        return [("get_proof", {"forecast_id": UUID_RE.search(question.question).group(0)})]
    if intent == "metrics":
        site = ids[0] if len(ids) == 1 else None
        return [("get_metrics", {"site_id": site, "metric": metric, "horizon": horizon})]
    if intent == "models":
        return [("get_model_comparison", {})]
    if intent == "context":
        day = periods.calendar_day(q, now.date())
        return [("get_context", {"day": day})] if day else []
    if intent == "sources":
        return [("get_source_status", {})]
    return []


def valid_plan(plan):
    """Lectures au bon format, ou None si une seule est refusée ou s'il y en a trop : jamais de réponse partielle."""
    checked = []
    if len(plan) > MAX_CALLS:
        return None
    for name, args in plan:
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
    cleaned = re.sub(r"\b(?:811|911|988)\b", " ", cleaned)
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
        request = state["question"]
        emit("progress", {"step": "guard", "message": "Vérification du périmètre de la question"})
        intent = classify(request.question, dated=bool(request.start))
        if intent in ("medical", "refused", "delay"):
            return {"response": response(*MESSAGES[intent])}
        return {}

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
        now = tools.now_utc().astimezone(zone)
        intent = classify(request.question, sites, bool(request.start))
        planner, chosen = "deterministic", valid_plan(deterministic_plan(intent, request, sites, now))
        # Une question entièrement comprise se lit sans modèle ; des bornes choisies à l'écran aussi.
        if not chosen and port and not request.start:
            kind, value = plan_with_qwen(request.question, sites, now, port) or (None, None)
            if kind == "say":
                return {"response": response(*MESSAGES[value], mode="qwen_local_tools")}
            planner, chosen = "qwen_local_tools", valid_plan(value or [])
        if not chosen:
            return {"response": response(*MESSAGES["period" if intent in ("period", "history") else "unknown"])}
        emit("progress", {"step": "plan", "message": f"{len(chosen)} lecture{'s' * (len(chosen) > 1)} à faire",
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
        text = " ".join(statements) or " ".join(limits) or "Aucun relevé exploitable pour cette demande."
        if not faithful(text, results):
            # Garde-fou : un nombre sans preuve n'est jamais publié.
            return {"response": response("no_evidence", "La réponse n'a pas pu être reliée à des preuves vérifiées.",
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
    graph.add_conditional_edges("planifier", lambda s: END if "response" in s else "consulter")
    graph.add_edge("consulter", "rediger")
    graph.add_edge("rediger", END)
    with tracing_context(enabled=False):
        return graph.compile().invoke({"question": question})["response"]
