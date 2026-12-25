"""Capacity and price checks for the fixed two-vCPU workload."""

from decimal import Decimal
import unittest

from plan import Peak, cheapest, split


class PeakTests(unittest.TestCase):
    def test_one_provider(self):
        for plan, n, seconds, bill in (("Pro", 0, 1200, 72), ("Pro", 24, 900, 42),
                                       ("Team", 24, 300, 250)):
            with self.subTest(plan=plan, n=n):
                row = split(Peak(), plan, n)
                self.assertEqual((row["seconds"], row["total"]), (seconds, bill))

    def test_split(self):
        row = cheapest(Peak(), "Pro", 600)
        self.assertEqual((row["github_jobs"], row["floo_jobs"]), (8, 16))
        self.assertEqual((row["github"], row["floo"], row["total"]), (24, 28, 52))

    def test_six_placements(self):
        row = cheapest(Peak(placement_slots=6), "Pro", 600)
        self.assertEqual((row["floo_jobs"], row["github"], row["floo"]), (12, 36, 25))

    def test_other_usage_and_odd_vcpus(self):
        self.assertEqual(split(Peak(other_vcpus=3), "Pro", 1)["slots"], 6)
        self.assertIsNone(split(Peak(other_vcpus=15), "Pro", 1))
        self.assertEqual(split(Peak(placement_slots=100), "Team", 1)["slots"], 32)

    def test_deadline(self):
        for peak in (Peak(placement_slots=5), Peak(floo_initial_wait=1),
                     Peak(floo_seconds=301), Peak(github_slots=3)):
            self.assertIsNone(cheapest(peak, "Pro", 600))

    def test_other_provider_can_be_unavailable(self):
        self.assertEqual(cheapest(Peak(github_slots=0), "Pro", 900)["total"], 42)
        self.assertEqual(cheapest(Peak(placement_slots=0), "Pro", 1200)["total"], 72)

    def test_remaining_minutes(self):
        peak = Peak(github_minutes_left=4000)
        self.assertEqual(split(peak, "Pro", 16)["total"], 28)
        self.assertEqual(split(peak, "Pro", 0)["total"], 48)

    def test_rounding_and_minimum_plan_cost(self):
        p = Peak(jobs=1, batches=1, github_seconds=61, floo_seconds=61)
        self.assertEqual(split(p, "Pro", 0)["total"], Decimal("0.012"))
        self.assertEqual(split(p, "Pro", 1)["total"], 25)
        self.assertEqual(split(Peak(floo_seconds=301), "Pro", 24)["total"], Decimal("42.14"))

    def test_invalid_inputs(self):
        for args in (dict(jobs=0), dict(placement_slots=-1), dict(github_seconds=0)):
            with self.assertRaises(ValueError):
                Peak(**args)
        with self.assertRaises(ValueError):
            split(Peak(), "Pro", 25)


if __name__ == "__main__":
    unittest.main()
