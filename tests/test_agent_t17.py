"""T11/T17 : jeu de référence de l’agent (≥ 50 questions), refus, outils, fidélité des chiffres.

Les outils lisent un faux magasin synthétique. Ce test vérifie le mode déterministe ; la recette
du modèle Qwen local (fidélité ≥ 95 %, latence) reste à exécuter sur le matériel cible.
"""
import json
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import UUID

from services.agent.assistant import Question, answer, classify, faithful, number_tokens

BANK = json.loads((Path(__file__).parent / "fixtures/agent_t17.json").read_text(encoding="utf-8"))["questions"]
NOW = datetime(2026, 12, 6, 15, 50, tzinfo=UTC)
SITES = [{"id": "51218394", "name": "HÔPITAL DE CHICOUTIMI", "lat": 48.4, "lon": -71.1},
         {"id": "51224541", "name": "HÔPITAL ET CENTRE DE RÉADAPTATION DE JONQUIÈRE", "lat": 48.4, "lon": -71.2},
         {"id": "51221364", "name": "HÔPITAL DE LA BAIE", "lat": 48.3, "lon": -70.9}]
VALUES = {"51218394": (31, 70, 97.6), "51224541": (14, 28, 87.5), "51221364": (8, 18, 71.4)}


def fake_latest(db, site_id):
    waiting, present, occupancy = VALUES[site_id]
    return {"observed_at": NOW, "revision": 1, "raw_sha256": site_id[-1] * 64, "stale": False,
            "values": {"patients_waiting": waiting, "patients_present": present, "occupancy_pct": occupancy}}


def fake_history(db, site_id, metric, start, end, limit):
    base = VALUES[site_id][("patients_waiting", "patients_present", "occupancy_pct").index(metric)]
    items = [{"observed_at": NOW - timedelta(hours=h), "value": base + h, "revision": 1, "raw_sha256": "c" * 64}
             for h in (3, 2, 1, 0)]
    return {"items": items, "next_cursor": None}


def database():
    db = Mock()
    db.execute.return_value.fetchone.return_value = {"timezone": "America/Toronto"}
    return db


class AgentReferenceSet(unittest.TestCase):
    def run_question(self, text, ledger=False, extra=()):
        db = database()
        patches = [patch("services.agent.tools.get_sites", return_value=SITES),
                   patch("services.agent.tools.get_latest", side_effect=fake_latest),
                   patch("services.agent.tools.get_history", side_effect=fake_history),
                   patch("services.agent.tools.ledger_ready", return_value=ledger),
                   patch("services.agent.tools.now_utc", return_value=NOW), *extra]
        for p in patches:
            p.start()
        try:
            return db, answer(db, Question(question=text), qwen_port="")
        finally:
            for p in reversed(patches):
                p.stop()

    def test_bank_has_at_least_fifty_questions(self):
        self.assertGreaterEqual(len(BANK), 50)
        kinds = {item["intent"] for item in BANK}
        self.assertTrue({"medical", "refused", "latest", "compare", "history", "forecast", "proof",
                         "metrics", "context", "sources", "period", "unknown"} <= kinds)

    def test_reference_questions_with_registry_closed(self):
        refusals = 0
        for item in BANK:
            with self.subTest(question=item["q"]):
                self.assertEqual(classify(Question(question=item["q"])), item["intent"])
                db, result = self.run_question(item["q"])
                self.assertEqual(result["status"], item["status"])
                called = {call["name"] for call in result["tool_calls"]}
                self.assertEqual(called, set(item["tools"]))
                self.assertLessEqual(len(result["tool_calls"]), 6)
                if item["status"] == "refused":
                    refusals += 1
                    db.execute.assert_not_called()
                    self.assertEqual(result["evidence_ids"], [])
                if result["status"] == "ok":
                    self.assertTrue(result["evidence_ids"])
        self.assertGreaterEqual(refusals, 16)

    def test_numbers_are_bound_to_tool_outputs(self):
        _, result = self.run_question("Compare l'attente entre les trois hôpitaux.")
        self.assertIn("31", result["answer"])
        self.assertIn("Écart observé", result["answer"])
        self.assertIn("23", result["answer"])  # 31 − 8, calculé en Python
        self.assertNotIn("recommand", result["answer"].lower().replace("pas une recommandation", ""))
        tokens = number_tokens(result["answer"])
        self.assertTrue(set(tokens) <= {"31", "14", "8", "23"})
        fake = [{"facts": [{"value": 1}, {"value": 2}]}]
        self.assertFalse(faithful("La valeur est 42.", fake))
        self.assertTrue(faithful("Valeurs 1 et 2 le 06/12 à 10 h 50, horizon +3 h.", fake))

    def test_open_registry_forecast_and_metrics_are_sourced(self):
        forecast_id = UUID("1f0e2a3b-4c5d-4e6f-8a9b-0c1d2e3f4a5b")
        rows = [{"id": forecast_id, "metric": "patients_waiting", "horizon_h": 3, "model_version": "persistence-v1",
                 "status": "experimental", "evaluation_status": "awaiting_target", "point": 31.0, "q10": 25.0,
                 "q90": 37.0, "target_at": NOW + timedelta(hours=3), "generated_at": NOW}]
        metrics = [{"site_id": "51218394", "metric": "patients_waiting", "horizon_h": 3,
                    "model_version": "persistence-v1", "role": "reference", "versions": 1, "mae": 4.2, "n": 40, "eligible": 42, "baseline_mae": 4.2}]
        extra = (patch("services.agent.tools.list_forecasts", return_value=rows),
                 patch("services.agent.tools.validation_metrics", return_value=metrics))
        _, result = self.run_question("Quelle prévision pour Chicoutimi à +3 h ?", ledger=True, extra=extra)
        self.assertEqual(result["status"], "ok")
        self.assertIn("31 personnes en attente prévus", result["answer"])
        self.assertIn("intervalle 25 à 37", result["answer"])
        self.assertEqual(result["evidence_ids"], [f"forecast:{forecast_id}"])
        _, result = self.run_question("Quelle est la performance des prévisions à +3 h ?", ledger=True, extra=extra)
        self.assertEqual(result["status"], "ok")
        self.assertIn("MAE 4,2 sur 40 vérifiées / 42 éligibles", result["answer"])

    def test_qwen_plan_outside_intent_is_rejected(self):
        plan = [("get_source_status", {})]
        with patch("services.agent.assistant.plan_with_qwen", return_value=plan):
            db = database()
            with patch("services.agent.tools.get_sites", return_value=SITES), \
                    patch("services.agent.tools.get_latest", side_effect=fake_latest):
                result = answer(db, Question(question="Quel est le dernier relevé ?"), qwen_port="8188")
        self.assertEqual(result["mode"], "deterministic")
        self.assertEqual([c["name"] for c in result["tool_calls"]], ["get_latest"])
        with patch("services.agent.assistant.plan_with_qwen",
                   return_value=[("get_latest", {"site_ids": ["51221364"], "metric": "occupancy_pct"})]):
            db = database()
            with patch("services.agent.tools.get_sites", return_value=SITES), \
                    patch("services.agent.tools.get_latest", side_effect=fake_latest):
                result = answer(db, Question(question="Quel est le dernier relevé ?"), qwen_port="8188")
        self.assertEqual(result["mode"], "qwen_local_tools")
        self.assertIn("71,4 % d’occupation", result["answer"])


if __name__ == "__main__":
    unittest.main()
