import unittest
from dataclasses import replace
from decimal import Decimal

from month import JOBS, month


def december(jobs):
    return month(jobs, "2026-12-01T00:00Z", "2027-01-01T00:00Z")


class MonthTests(unittest.TestCase):
    def test_entries_and_starts_belong_to_different_months(self):
        self.assertEqual(december([JOBS[1]]), (0, 2, Decimal("0.007")))

    def test_midnight_charge_without_a_december_start(self):
        self.assertEqual(december([JOBS[0]]), (0, 0, Decimal("0.0035")))

    def test_cancelled_before_start(self):
        self.assertEqual(december([JOBS[2]]), (1, 0, 0))

    def test_reconcile_two_months_without_double_counting(self):
        nov = month(JOBS, "2026-11-01T00:00Z", "2026-12-01T00:00Z")
        self.assertEqual(nov, (2, 2, Decimal("0.0035")))
        self.assertEqual(december(JOBS), (1, 2, Decimal("0.0105")))
        self.assertEqual(nov[2] + december(JOBS)[2], Decimal("0.014"))

    def test_offset_and_exclusive_end(self):
        job = replace(JOBS[0], charges=(("2026-11-30T19:00-05:00", "0.01"),
                                        ("2026-12-31T19:00-05:00", "0.02")))
        self.assertEqual(december([job])[2], Decimal("0.01"))

    def test_invalid_evidence(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            december(JOBS + JOBS)
        with self.assertRaisesRegex(ValueError, "offset"):
            december([replace(JOBS[0], queued="2026-11-30T23:57")])
        with self.assertRaisesRegex(ValueError, "bad start"):
            december([replace(JOBS[0], started="2026-11-30T23:55Z")])
        with self.assertRaisesRegex(ValueError, "charge"):
            december([replace(JOBS[1], charges=((JOBS[1].started, "NaN"),))])


if __name__ == "__main__":
    unittest.main()
