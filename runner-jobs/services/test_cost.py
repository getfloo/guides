import json
import unittest
from decimal import Decimal

import cost


class ServiceJobs(unittest.TestCase):
    def setUp(self):
        self.jobs = json.loads(cost.FILE.read_text())

    def test_windows(self):
        self.assertEqual(cost.totals(self.jobs),
                         (649, 112, {"success": 2, "failure": 1, "cancelled": 1}))

    def test_denominator(self):
        floo, depot = cost.price(self.jobs)
        self.assertEqual(f"{floo:.6f}", "0.037858")
        self.assertEqual(depot, Decimal("0.06490"))
        self.assertLess(cost.price(self.jobs[2:])[0], floo)

    def test_extra_seconds_include_nonpasses(self):
        a, b = cost.price(self.jobs, 115)
        self.assertLess(a, b)
        a, b = cost.price(self.jobs, 116)
        self.assertGreater(a, b)
        self.assertEqual(a, Decimal("0.064925"))
        for bad in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                cost.price(self.jobs, bad)

    def test_zero_passes(self):
        for sample in ([], self.jobs[:2]):
            with self.assertRaisesRegex(ValueError, "no passing"):
                cost.price(sample)

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            cost.price(self.jobs + self.jobs[:1])

    def test_wrong_job(self):
        for change in ({"labels": ["windows-2025"]}, {"name": "Lint"}, {"conclusion": "skipped"}):
            with self.assertRaises(ValueError):
                cost.price([dict(self.jobs[0], **change)] + self.jobs[1:])

    def test_missing_test(self):
        self.jobs[2]["steps"].pop()
        with self.assertRaisesRegex(ValueError, "both recorded"):
            cost.price(self.jobs)

    def test_setup_failure_is_separate(self):
        self.jobs[1]["steps"][0]["conclusion"] = "failure"
        with self.assertRaisesRegex(ValueError, "startup"):
            cost.price(self.jobs)

    def test_overlap(self):
        steps = self.jobs[0]["steps"]
        steps[1]["started_at"] = steps[0]["started_at"]
        with self.assertRaisesRegex(ValueError, "window"):
            cost.price(self.jobs)

    def test_pass_requires_executed_tests(self):
        self.jobs[2]["steps"][1]["conclusion"] = "skipped"
        with self.assertRaisesRegex(ValueError, "outcome"):
            cost.price(self.jobs)


if __name__ == "__main__":
    unittest.main()
