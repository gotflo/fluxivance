"""Horaires synthétiques pour la revue de cadence du collecteur."""
import sys
import unittest
from datetime import datetime, timedelta, timezone

if sys.version_info < (3, 12):
    raise unittest.SkipTest("Utiliser le Python 3.12 du projet pour le vérificateur.")

from scripts.verify_archive import missed_polls


class PollCoverageTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def job(self, minute, due):
        return {"id": minute + 1, "started_at": self.start + timedelta(minutes=minute),
                "next_attempt_at": self.start + timedelta(minutes=due) if due is not None else None}

    def test_hourly_receipts_can_hide_missed_quarter_hours(self):
        logs = [self.job(0, 15), self.job(60, 75), self.job(120, 135)]
        result = missed_polls(logs, self.start + timedelta(minutes=120))
        self.assertEqual(result["missed_intervals"], 6)
        self.assertEqual([r["missed_intervals"] for r in result["gaps"]], [3, 3])

    def test_retry_after_jitter_and_suspension(self):
        logs = [self.job(0, 90), self.job(90, None)]
        logs[1]["started_at"] += timedelta(seconds=27)
        self.assertEqual(missed_polls(logs, self.start + timedelta(days=1))["gaps"], [])

    def test_trailing_gap_and_window_boundary(self):
        result = missed_polls([self.job(0, 15)], self.start + timedelta(days=8, minutes=5))
        gap, = result["gaps"]
        self.assertFalse(gap["resumed"])
        self.assertEqual(gap["first_due_utc"], self.start + timedelta(days=1, minutes=15))
        self.assertEqual(gap["missed_intervals"], 671)
