"""T11/T17 : jeu de référence de l'agent (au moins 50 questions), refus, outils, fidélité des chiffres.

Les outils lisent un faux magasin synthétique, sans modèle local. Le contrat avec le modèle est vérifié dans
test_agent_model.py ; sa recette sur le poste se lance avec scripts/evaluate_agent.py.
"""
import json
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import UUID

from services.agent.assistant import Question, answer, faithful, number_tokens
from services.agent.comprehension import classify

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
                self.assertEqual(classify(item["q"], SITES), item["intent"])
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
        self.assertIn("Écart entre Chicoutimi et La Baie : 23 personnes.", result["answer"])
        self.assertIn("Cela ne dit pas où consulter.", result["answer"])
        self.assertNotIn("recommand", result["answer"].lower())
        tokens = number_tokens(result["answer"])
        self.assertTrue(set(tokens) <= {"31", "14", "8", "23"})
        fake = [{"facts": [{"value": 1}, {"value": 2}]}]
        self.assertFalse(faithful("La valeur est 42.", fake))
        self.assertTrue(faithful("Valeurs 1 et 2 le 6 déc. à 10 h 50, puis le 1er janv. 2027 à 9 h 05, horizon +3 h.", fake))

    def test_usual_compares_the_same_hour_and_stays_silent_without_enough_days(self):
        question = "Y a-t-il plus de monde que d'habitude à Chicoutimi ?"

        def month(days):
            items = [{"observed_at": NOW - timedelta(days=d, hours=h), "value": 20 + d if h == 0 else 90, "revision": 1,
                      "raw_sha256": "c" * 64} for d in range(1, days + 1) for h in (0, 1)]
            return (patch("services.agent.tools.get_history", return_value={"items": items, "next_cursor": None}),)
        _, result = self.run_question(question, extra=month(10))
        self.assertEqual([c["name"] for c in result["tool_calls"]], ["get_usual"])
        self.assertIn("31 personnes en attente le 6 déc. à 10 h 50, plus que d'habitude", result["answer"])
        self.assertIn("un jour sur deux, c'était entre 24 et 27 (10 jours comptés)", result["answer"])
        _, result = self.run_question(question, extra=month(9))
        self.assertNotIn("habitude", result["answer"])
        self.assertIn("pas encore assez de jours", result["limitations"][0])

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
        self.assertIn("Chicoutimi, vers 13 h 50 le 6 déc. : 31 personnes en attente", result["answer"])
        self.assertIn("entre 25 et 37 huit fois sur dix", result["answer"])
        self.assertEqual(result["evidence_ids"], [f"forecast:{forecast_id}"])
        _, result = self.run_question("Quelle est la performance des prévisions à +3 h ?", ledger=True, extra=extra)
        self.assertEqual(result["status"], "ok")
        self.assertIn("4,2 personnes à 3 h (40 comparées sur 42)", result["answer"])

    def test_scores_cover_every_hospital_and_every_model(self):
        def row(site, horizon, model, mae, n=40, role="reference"):
            return {"site_id": site, "metric": "patients_waiting", "horizon_h": horizon, "model_version": model,
                    "role": role, "versions": 1, "mae": mae, "n": n, "eligible": n + 2, "baseline_mae": 4.0}
        rows = [row(s["id"], h, m, mae, n, role) for s in SITES for h in (1, 3)
                for m, mae, n, role in (("daily-naive-v2", 7.0, 40, "reference"), ("lightgbm", 3.0, 40, "shadow"),
                                        ("persistence-v1", 4.0, 40, "reference"), ("weekly-naive-v2", 9.0, 5, "reference"))]
        extra = (patch("services.agent.tools.validation_metrics", return_value=rows),)
        _, scores = self.run_question("Quelle est l'erreur des prévisions ?", ledger=True, extra=extra)
        for name in ("Chicoutimi", "Jonquière", "La Baie"):
            self.assertIn(f"{name}, personnes en attente : la prévision se trompe en moyenne de 4 personnes à 1 h",
                          scores["answer"])
        _, models = self.run_question("Comparaison des modèles", ledger=True, extra=extra)
        self.assertIn("LightGBM (à l'essai) 3 sur 120 prévisions, dernier chiffre répété 4 sur 120 prévisions", models["answer"])
        # Quinze échéances contre cent vingt : ce modèle ne se compare pas, et la réponse le dit.
        self.assertNotIn("semaine précédente", models["answer"])
        self.assertTrue(any("même heure la semaine précédente" in text for text in models["limitations"]))


if __name__ == "__main__":
    unittest.main()
