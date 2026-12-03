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

    def test_ministry_image_duration_and_occupancy(self):
        row = {"No_permis_installation": "synthetic", "Mise_a_jour": "2026-12-03T09:50",
               "Heure_de_l'extraction_(image)": "09:00:00", "Nombre_de_civieres_fonctionnelles": "4",
               "Nombre_de_civieres_occupees": "5", "Nombre_de_patients_sur_civiere_plus_de_24_heures": "1",
               "Nombre_de_patients_sur_civiere_plus_de_48_heures": "0", "Nombre_total_de_patients_en_attente_de_PEC": "0",
               "Nombre_total_de_patients_presents_a_lurgence": "6", "DMS_sur_civiere": "9,25", "DMS_ambulatoire": ""}
        _, points = profile("msss_people", [row], ["synthetic"], ZoneInfo("America/Toronto"), {})
        point, = points["synthetic"][datetime(2026, 12, 3, 14, tzinfo=timezone.utc)]
        self.assertEqual((point["patients_waiting"], point["occupancy_pct"], point["stay_stretcher_h"]), (0, 125, 9.25))
        self.assertIsNone(point["stay_ambulatory_h"])
