"""Fixtures synthétiques du profilage hors ligne, sans données de performance."""
import unittest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from scripts.profile_hospitals import official_image, profile, unambiguous_utc


class HospitalProfileTests(unittest.TestCase):
    def test_dst_fold_is_excluded(self):
        tz = ZoneInfo("America/Toronto")
        self.assertIsNone(unambiguous_utc(datetime(2026, 11, 1, 1), tz))
        self.assertEqual(unambiguous_utc(datetime(2026, 11, 1, 2), tz),
                         datetime(2026, 11, 1, 7, tzinfo=timezone.utc))

    def test_ministry_publication_after_midnight(self):
        row = {"Mise_a_jour": "2026-12-03T00:10", "Heure_de_l_extraction_image": "23:00:00"}
        self.assertEqual(official_image(row), datetime(2026, 12, 2, 23))

    def test_conflict_zero_missing_and_overflow(self):
        row = {"facility_id": "synthetic", "ts_local": "2026-12-02T15:00", "waiting": "0",
               "present": "10", "stretcher_occupancy_pct": "120"}
        later = dict(row, ts_local="2026-12-02T17:00", waiting="")
        rows = [row, dict(row, present="11"), later]
        result, _ = profile("github_archive", rows, ["synthetic"], ZoneInfo("America/Toronto"), {})
        by_metric = {r["metric"]: r for r in result}
        waiting = by_metric["patients_waiting"]
        self.assertEqual((waiting["expected_hours"], waiting["valid_hours"], waiting["zero_hours"],
                          waiting["duplicates"], waiting["missing"]), (3, 1, 1, 1, 2))
        self.assertEqual(by_metric["patients_present"]["conflicting_hours"], 1)
        self.assertEqual(by_metric["occupancy_pct"]["above_100_hours"], 2)
