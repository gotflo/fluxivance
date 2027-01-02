"""Fourchette « d'habitude » : calcul sur séries synthétiques, sans base ni réseau."""
import unittest
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from ml.evaluation.usual_range import MIN_DAYS, summarize, usual_ranges

ZONE = ZoneInfo("America/Toronto")
NOON = datetime(2026, 12, 1, 17, tzinfo=UTC)


def daily(values, first=NOON):
    return {first + timedelta(days=i): value for i, value in enumerate(values)}


class UsualRangeTest(unittest.TestCase):
    def test_only_earlier_days_enter_the_range(self):
        series = daily([10] * MIN_DAYS + [50])
        rows = usual_ranges(series, ZONE, date(2026, 12, 1), {"tout": None})
        self.assertEqual(rows, [(date(2026, 12, 11), {"tout": (False, 0.0, 0.25 * 40 + 0.75 * 40)})])

    def test_window_forgets_old_days(self):
        series = daily([100] * 20 + [10] * 15 + [10])
        last = date(2026, 12, 1) + timedelta(days=35)
        (_, row), = usual_ranges(series, ZONE, last, {"14": 14, "tout": None})
        self.assertEqual(row["14"], (True, 0.0, 0.0))
        self.assertEqual(row["tout"][1], 90.0)

    def test_gaps_are_not_counted_as_days(self):
        series = daily([10] * (MIN_DAYS - 1) + [None, 10])
        self.assertEqual(usual_ranges(series, ZONE, date(2026, 12, 1), {"tout": None}), [])

    def test_hours_follow_the_local_clock(self):
        # Midi à Montréal vaut 16 h UTC avant le 1er novembre, 17 h ensuite : même heure pour le visiteur.
        before = daily([10] * 6, datetime(2026, 10, 26, 16, tzinfo=UTC))
        after = daily([10] * 5, datetime(2026, 11, 1, 17, tzinfo=UTC))
        rows = usual_ranges({**before, **after}, ZONE, date(2026, 11, 5), {"tout": None})
        self.assertEqual([day for day, _ in rows], [date(2026, 11, 5)])

    def test_summary_compares_with_the_displayed_window(self):
        rows = [(date(2026, 12, 1) + timedelta(days=i), {"30": (i % 2 == 0, 4.0, 2.0), "60": (True, 6.0, 1.5)})
                for i in range(20)]
        out = summarize(rows, {"30": 30, "60": 60})
        self.assertEqual((out["30"]["inside"], out["60"]["width"]), (0.5, 6.0))
        self.assertEqual(out["60"]["loss_change_ci90"], (-0.5, -0.5))
        self.assertNotIn("loss_change_ci90", out["30"])


if __name__ == "__main__":
    unittest.main()
