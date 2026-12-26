import csv
from decimal import Decimal as D
from pathlib import Path
import unittest

from same_mix import scenario


class Mix(unittest.TestCase):
    def setUp(self):
        with Path(__file__).with_name("sample.csv").open(newline="") as fp:
            self.rows = list(csv.DictReader(fp))

    def test_observed_order_reverses_at_equal_mix(self):
        report = scenario(self.rows)
        a, b = (report["runners"][name] for name in ("A", "B"))
        self.assertEqual(a["observed_usd_per_pass"], D(".105"))
        self.assertEqual(b["observed_usd_per_pass"], D(".070"))
        for row, cost, seconds in ((a, ".06", 60), (b, ".08", 80)):
            self.assertEqual(row["modeled_usd_per_pass"], D(cost) / D(".875"))
            self.assertEqual(row["modeled_run_s_per_attempt"], seconds)
            self.assertGreater(row["modeled_queue_plus_run_s_per_attempt"], seconds)

    def test_no_hits(self):
        report = scenario(self.rows, 0)["runners"]
        self.assertEqual(report["A"]["modeled_usd_per_pass"], D(".4") / 3)
        self.assertEqual(report["B"]["modeled_usd_per_pass"], D(".12"))

    def test_cancellations_stay_in_cost_even_without_passes_in_state(self):
        self.rows[2]["outcome"] = "cancel"
        a = scenario(self.rows)["runners"]["A"]
        self.assertEqual(a["modeled_usd_per_attempt"], D(".06"))
        self.assertEqual(a["modeled_pass_rate"], D(".375"))
        self.assertEqual(a["modeled_usd_per_pass"], D(".16"))
        self.assertIsNone(scenario(self.rows, 100)["runners"]["A"]["modeled_usd_per_pass"])

    def test_partial_is_explicit(self):
        self.rows[2]["cache"] = self.rows[3]["cache"] = "partial"
        with self.assertRaises(ValueError):
            scenario(self.rows, 0)
        a = scenario(self.rows, 0, 25)["runners"]["A"]
        self.assertEqual(a["modeled_usd_per_attempt"], D(".08"))

    def test_missing_state_cannot_be_priced(self):
        self.rows[2]["cache"] = "miss"
        with self.assertRaises(ValueError):
            scenario(self.rows)
        self.assertEqual(scenario(self.rows, 0)["attempt_mix_pct"]["miss"], 100)

    def test_unknown_is_not_a_miss(self):
        self.rows[1]["cache"] = "unknown"
        with self.assertRaises(ValueError):
            scenario(self.rows, 100)

    def test_percentages(self):
        for exact, partial in ((-1, 0), (99, 2), (True, 0), (50, -1), (None, 0)):
            with self.assertRaises(ValueError):
                scenario(self.rows, exact, partial)

    def test_pair_and_cost_validation(self):
        for rows in (self.rows[:-1], self.rows + self.rows[:1],
                     [dict(r, cost_usd="") for r in self.rows]):
            with self.assertRaises(ValueError):
                scenario(rows)


if __name__ == "__main__":
    unittest.main()
