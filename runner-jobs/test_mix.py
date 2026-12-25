"""Local regression tests for the mixed-repository bill and scheduled outcomes."""

from contextlib import redirect_stdout
import csv
from decimal import Decimal as D
import io
from pathlib import Path
import sys
import unittest

root = Path(__file__).resolve().parent
sys.path[:0] = [str(root / "peak"), str(root / "attempts")]
from mixed import monthly
from night import report


class Routes(unittest.TestCase):
    def test_private_denominator(self):
        for key in ("github", "split", "all_private_floo"):
            self.assertEqual(monthly(717, 0)[key], monthly(717, 5000)[key])
        self.assertEqual(monthly(0)["split"], 0)
        self.assertEqual(monthly(300)["overflow"], 0)
        self.assertEqual(monthly(301)["overflow"], 1)

    def test_first_cheaper_job(self):
        for key, threshold in [("split", 717), ("all_private_floo", 721)]:
            first = next(n for n in range(1, 800) if monthly(n)[key] < monthly(n)["github"])
            self.assertEqual(first, threshold)
        self.assertEqual(monthly(720)["github"], monthly(720)["all_private_floo"])

    def test_remaining_allowance(self):
        self.assertEqual(monthly(717, allowance=D("6"))["overflow"], 617)
        self.assertEqual(monthly(717, allowance=D("6"))["github"], D("37.02"))
        self.assertEqual(monthly(1, allowance=D("0.03"))["github"], D("0.03"))

    def setUp(self):
        with (root / "attempts/night.csv").open(newline="") as f:
            self.rows = list(csv.DictReader(f))

    def test_wait_and_charges(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(report(self.rows), (2, 4, 1, D("0.01225")))
            self.rows[1]["scheduled"] = "2026-01-09T00:17:20Z"
            self.assertEqual(report(self.rows), (3, 4, 1, D("0.01225")))

    def test_conflicting_attempts(self):
        with self.assertRaises(ValueError):
            report(self.rows + [self.rows[0]])
        with self.assertRaises(ValueError):
            report(self.rows + [dict(self.rows[-1], scheduled=self.rows[0]["scheduled"])])
        for field, value in [("cost_usd", ""), ("cost_usd", "-1"), ("cost_usd", "NaN"),
                             ("result", "running"), ("started", "2025-01-01T00:00:00Z")]:
            with self.subTest(field), self.assertRaises(ValueError):
                report([{**self.rows[0], field: value}])


if __name__ == "__main__":
    unittest.main()
