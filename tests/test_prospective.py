"""F19, T07 à T09 : bilan prospectif et règle fixée d'avance, sur un registre synthétique."""
import os
import re
import sys
import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

if sys.version_info < (3, 12):
    raise unittest.SkipTest("Le bilan utilise le venv Python 3.12.")

from psycopg.rows import dict_row

from ml.evaluation import prospective
from ml.evaluation.prospective import RULE, SHORT, judge, markdown, pairs, review, short, versus
from services.forecasting.ledger import issue
from services.forecasting.synthetic_demo import ORIGIN, SITE, SOURCE, add_observation, isolated_schema
from services.validation.ledger import reconcile

HOUR, MIN = timedelta(hours=1), timedelta(minutes=1)
START = datetime(2026, 1, 5, 0, 50, tzinfo=UTC)
FAST = {**RULE, "draws": 200}


def row(hour, model="persistence-v1", error=2.0, *, horizon=3, width=None, state="verified", actual=20.0, **changes):
    """Une émission et son évaluation, avec une erreur choisie."""
    origin = START + hour * HOUR
    point = actual + error
    return {"site_id": "site", "metric": "patients_waiting", "horizon_h": horizon, "model_version": model,
            "origin_at": origin, "target_at": origin + horizon * HOUR, "lead_min": 60 * horizon - 24, "point": point,
            "q10": None if width is None else point - width, "q90": None if width is None else point + width,
            "status": "experimental", "abstention_reason": None, "sha256": f"{model}{hour}",
            "family": "lightgbm" if model.startswith("lightgbm") else "baseline",
            "shadow": model.startswith("lightgbm"), "state": state, "actual": actual if state == "verified" else None,
            "evaluation_sha256": f"e{hour}", **changes}


def shadow(hours, error, covered=0.8):
    """Modèle en ombre dont la part d'échéances couvertes par l'intervalle est choisie."""
    return [row(h, "lightgbm-a", error, width=error + 1 if h % 10 < 10 * covered else error / 2) for h in range(hours)]


def bilan(rows, hours, days=30, **options):
    return review(rows, start=START, days=days, as_of=START + hours * HOUR, rule=FAST, **options)


class Rule(unittest.TestCase):
    def test_models_meet_only_on_targets_both_predicted_and_received(self):
        own = [row(0, "lightgbm-a", 1), row(1, "lightgbm-a", 1), row(2, "lightgbm-a", 1, state="missing")]
        other = [row(0, error=3), row(1, state=None), row(2, error=3), row(3, error=3)]
        self.assertEqual(pairs(own, other), [(1, 3)])

    def test_verdict_needs_enough_targets_and_an_interval_on_one_side(self):
        clear = [(1 + (i % 3) / 10, 2) for i in range(300)]
        self.assertEqual(versus("m", clear, FAST)["verdict"], "mieux")
        self.assertAlmostEqual(versus("m", clear, FAST)["gain"], 0.45)
        self.assertEqual(versus("m", [(b, a) for a, b in clear], FAST)["verdict"], "moins bien")
        self.assertEqual(versus("m", [(1 + i % 2, 2 - i % 2) for i in range(300)], FAST)["verdict"], "égal")
        few = versus("m", clear[:239], FAST)
        self.assertEqual((few["verdict"], few["difference_ci"]), (SHORT, None))

    def test_opponent_is_the_simple_model_that_resists_most(self):
        report = bilan(shadow(300, 2) + [row(h, error=4) for h in range(300)]
                       + [row(h, "daily-naive-v2", 3) for h in range(300)]
                       + [row(h, "weekly-naive-v2", 1) for h in range(5)], 400)
        found, = report["comparisons"]
        # Le naïf hebdomadaire n'a répondu que cinq fois : il est publié, mais ne sert pas d'adversaire.
        self.assertEqual((found["model"], found["verdict"]), ("daily-naive-v2", "mieux"))
        self.assertEqual({a["model"]: a["n"] for a in found["against_all"]},
                         {"daily-naive-v2": 300, "persistence-v1": 300, "weekly-naive-v2": 5})
        self.assertAlmostEqual(found["gain"], 1 / 3)
        self.assertTrue(found["proven"])
        self.assertTrue(report["goal"][0]["reached"])

    def test_gain_is_not_proven_when_intervals_are_wrong(self):
        for covered in (0.5, 1.0):
            report = bilan(shadow(300, 2, covered) + [row(h, error=4) for h in range(300)], 400)
            found, = report["comparisons"]
            self.assertEqual((found["verdict"], found["proven"]), ("mieux", False))
            self.assertFalse(found["conditions"]["couverture"])

    def test_small_gain_can_be_better_without_reaching_the_goal(self):
        report = bilan(shadow(300, 3.8) + [row(h, error=4) for h in range(300)], 400)
        self.assertEqual((report["goal"][0]["verdict"], report["goal"][0]["reached"]), ("mieux", False))

    def test_perfect_reference_and_missing_reference(self):
        candidate = {"rows": shadow(300, 2), "summary": {"interval_coverage": 0.8}}
        found = judge(candidate, {"persistence-v1": [row(h, error=0) for h in range(300)],
                                  "daily-naive-v2": [row(h, error=4) for h in range(300)]}, FAST)
        self.assertEqual((found["model"], found["gain"], found["verdict"]), ("persistence-v1", None, "moins bien"))
        self.assertIsNone(judge(candidate, {"persistence-v1": []}, FAST))


class Review(unittest.TestCase):
    def test_final_only_after_last_target_and_grace(self):
        rows = [row(0, horizon=h) for h in (1, 3, 6)]
        end = 30 * 24
        self.assertFalse(bilan(rows, end + 29)["final"])
        self.assertTrue(bilan(rows, end + 30)["final"])
        self.assertIn("(provisoire)", markdown(bilan(rows, end + 29), {}))
        self.assertNotIn("rovisoire", markdown(bilan(rows, end + 30), {}))

    def test_counts_keep_every_emission_visible(self):
        rows = [row(0), row(1, state="missing"), row(2, state="invalid"), row(3, state=None), row(40, state=None),
                row(4, status="abstained", abstention_reason="stale_input", point=None, state=None)]
        report = bilan(rows, 30)
        found, = report["models"]
        self.assertEqual({k: found[k] for k in ("issued", "not_due", "eligible", "verified", "missing", "invalid",
                                                "pending", "abstained")},
                         {"issued": 6, "not_due": 1, "eligible": 4, "verified": 1, "missing": 1, "invalid": 1,
                          "pending": 1, "abstained": 1})
        self.assertEqual(found["abstentions"], {"stale_input": 1})
        self.assertEqual((report["match_rate"], report["match_rate_by_metric"]), (0.25, {"patients_waiting": 0.25}))
        self.assertEqual(report["coverage"], {"hours": 31, "origins": {"site": 6}})

    def test_versions_of_a_shadow_model_count_as_one(self):
        rows = [row(h, "lightgbm-a" if h < 200 else "lightgbm-b", 2, width=3) for h in range(300)]
        report = bilan(rows + [row(h, error=4) for h in range(300)], 400)
        self.assertEqual([(m["model"], m["versions"]) for m in report["models"]],
                         [("lightgbm", 2), ("persistence-v1", 1)])
        self.assertEqual(report["comparisons"][0]["n"], 300)

    def test_same_ledger_gives_same_report_and_any_change_shows(self):
        rows = shadow(300, 2) + [row(h, error=4) for h in range(300)]
        self.assertEqual(bilan(rows, 400), bilan(rows, 400))
        changed = [{**rows[0], "sha256": "autre"}, *rows[1:]]
        self.assertNotEqual(bilan(rows, 400)["ledger"], bilan(changed, 400)["ledger"])

    def test_text_is_plain(self):
        text = markdown(bilan(shadow(300, 2) + [row(h, error=4) for h in range(300)], 400), {"site": "La Baie"})
        self.assertEqual(re.findall("[\u2013\u2014\u2192\u00d7\u2212\u2026\u2019\u00b7]", text), [])
        self.assertIn("| La Baie | persistence-v1 | 300 | +50,0 % | mieux | atteint |", text)

    def test_hospital_names_are_shortened_like_on_the_site(self):
        for name, expected in (("HÔPITAL DE LA BAIE", "La Baie"), ("HÔPITAL DE CHICOUTIMI", "Chicoutimi"),
                               ("HÔPITAL ET CENTRE DE RÉADAPTATION DE JONQUIÈRE", "Jonquière")):
            self.assertEqual(short(name), expected)


@unittest.skipUnless(os.environ.get("PGDATABASE") == "fluxivance_synthetic",
                     "Définir PGDATABASE=fluxivance_synthetic sur une instance PostgreSQL locale de test.")
class Ledger(unittest.TestCase):
    def test_report_reads_the_ledger_as_it_was_at_the_chosen_date(self):
        with isolated_schema() as (db, _), patch.object(prospective, "SOURCE", SOURCE):
            add_observation(db, ORIGIN, ORIGIN + MIN, 32)
            at = ORIGIN + 2 * MIN
            forecast = issue(db, source=SOURCE, site=SITE, metric="patients_waiting", cutoff_at=at, generated_at=at,
                             horizon=1, model="persistence-v1", run_id=uuid4())
            target = ORIGIN + HOUR
            add_observation(db, target, target + 2 * MIN, 35)
            reconcile(db, forecast, target + 3 * MIN)
            add_observation(db, target, target + 30 * MIN, 30, revision=2)
            reconcile(db, forecast, target + 40 * MIN)
            with db.cursor(row_factory=dict_row) as cursor:
                def state(as_of, start=at):
                    return [(r["state"], r["actual"]) for r in
                            prospective.read(cursor, start, start + timedelta(days=30), as_of)]

                self.assertEqual(state(target + MIN), [(None, None)])
                self.assertEqual(state(target + 5 * MIN), [("verified", 35)])
                self.assertEqual(state(target + HOUR), [("verified", 30)])
                self.assertEqual(state(at - MIN), [])
                self.assertEqual(state(target + HOUR, start=at + MIN), [])


if __name__ == "__main__":
    unittest.main()
