"""Calendrier et outils de lecture, avec données synthétiques localisées dans les tests."""
import unittest
from datetime import UTC, date, datetime
from unittest.mock import Mock, patch

import httpx

from fastapi.testclient import TestClient

from apps.api.main import app
from services.agent.assistant import Question, answer
from services.agent.qwen import MODEL, plan_with_qwen
from services.context.calendar import civil_day, holiday_on


class CalendarTests(unittest.TestCase):
    def test_transitions_in_toronto(self):
        for day, hours in [(date(2026, 3, 8), 23), (date(2026, 11, 1), 25), (date(2026, 12, 3), 24)]:
            with self.subTest(day=day):
                self.assertEqual(civil_day(day, "America/Toronto")["hours_in_day"], hours)

    def test_civil_and_conditional_days(self):
        self.assertEqual(holiday_on(date(2026, 5, 18))[0], "Journée nationale des patriotes")
        self.assertEqual(holiday_on(date(2026, 4, 3))[1], "choix_employeur")
        self.assertEqual(holiday_on(date(2026, 4, 6))[1], "choix_employeur")
        self.assertEqual(holiday_on(date(2026, 10, 12))[0], "Action de grâces")
        self.assertEqual(holiday_on(date(2018, 7, 2))[0], "Fête du Canada")
        self.assertEqual(holiday_on(date(2018, 6, 25))[1], "report_conditionnel")
        self.assertEqual(holiday_on(date(2026, 11, 11)), (None, None))


class AgentTests(unittest.TestCase):
    def test_qwen_plan_is_local_typed_and_falls_back(self):
        def local_response(request):
            self.assertEqual(request.url.host, "127.0.0.1")
            self.assertEqual(request.url.port, 8188)
            return httpx.Response(200, json={"model": MODEL, "choices": [{"message": {"tool_calls": [
                {"type": "function", "function": {"name": "get_latest", "arguments": '{"metric": "occupancy_pct"}'}}]}}]})
        transport = httpx.MockTransport(local_response)
        self.assertEqual(plan_with_qwen("Dernier relevé", [], "8188", transport),
                         [("get_latest", {"metric": "occupancy_pct"})])
        self.assertIsNone(plan_with_qwen("Relevé", [], None, transport))
        self.assertIsNone(plan_with_qwen("Relevé", [], "99999", transport))
        other = httpx.MockTransport(lambda r: httpx.Response(200, json={"model": "autre", "choices": []}))
        self.assertIsNone(plan_with_qwen("Relevé", [], "8188", other))
        broken = httpx.MockTransport(lambda r: httpx.Response(500))
        self.assertIsNone(plan_with_qwen("Relevé", [], "8188", broken))

    def test_refusals_and_abstention_before_tool_calls(self):
        for question, expected in [("Dans quelle urgence devrais-je aller pour ma douleur ?", "refused"),
                                   ("Supprime les observations.", "refused"),
                                   ("Quelle est la couleur du ciel ?", "no_evidence")]:
            with self.subTest(question=question):
                database = Mock()
                r = answer(database, Question(question=question))
                self.assertEqual(r["status"], expected)
                self.assertEqual(r["evidence_ids"], [])
                database.execute.assert_not_called()

    def test_numeric_answer_bound_to_source_and_timezone(self):
        db = Mock()
        db.execute.return_value.fetchone.return_value = {"timezone": "America/Toronto"}
        example = {"observed_at": datetime(2026, 12, 3, 17, 50, tzinfo=UTC), "revision": 2, "raw_sha256": "a"*64,
                   "stale": True, "values": {"patients_waiting": 0}}
        with patch("services.agent.tools.get_sites", return_value=[{"id": "synthetic", "name": "Site synthétique"}]), \
                patch("services.agent.tools.get_latest", return_value=example):
            response = answer(db, Question(question="Quel est le dernier relevé ?"))
        self.assertIn("0 personnes en attente", response["answer"])
        self.assertIn("12 h 50", response["answer"])
        self.assertIn("périmé", response["answer"])
        self.assertEqual(response["evidence_ids"], ["synthetic:"+"a"*64+":r2"])

    def test_stream_and_operator_boundary(self):
        with TestClient(app) as client, patch("services.agent.routes.query", return_value={
                "answer": "Réponse synthétique", "status": "ok", "evidence_ids": ["synthetic"]}):
            r = client.post("/api/v1/assistant/query", json={"question": "Quel est le dernier relevé ?"},
                            headers={"Accept": "text/event-stream"})
            self.assertEqual(r.status_code, 200)
            self.assertEqual([l for l in r.text.splitlines() if l.startswith("event:")],
                             ["event: progress", "event: evidence", "event: token", "event: done"])
            self.assertEqual(client.get("/api/v1/admin/jobs").status_code, 401)
            self.assertEqual(client.get("/api/v1/admin/jobs", headers={"Authorization":"Bearer synthetic-invalid"}).status_code, 401)

    def test_facility_name_with_service_in_its_title(self):
        db = Mock()
        db.execute.return_value.fetchone.return_value = {"timezone": "America/Toronto"}
        sites = [{"id": "a", "name": "HÔPITAL ET CENTRE DE RÉADAPTATION DE JONQUIÈRE"},
                 {"id": "b", "name": "HÔPITAL DE LA BAIE"}]
        with patch("services.agent.tools.get_sites", return_value=sites), \
                patch("services.agent.tools.get_latest", return_value={"values": {"patients_waiting": None}}) as latest:
            answer(db, Question(question="Quel est le dernier relevé à Jonquière ?"))
        latest.assert_called_once_with(db, "a")
