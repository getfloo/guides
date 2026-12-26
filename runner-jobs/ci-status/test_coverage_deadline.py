import unittest
from decimal import Decimal

from coverage_deadline import PUSHES, cost_per_pass, price, read_jobs, schedule


class CoverageDeadlineTests(unittest.TestCase):
    def setUp(self):
        self.rows = read_jobs()

    def test_orders(self):
        for limit, newest, times, delays, hits in [
                (12, False, (371, 430), (90, 156), 0),
                (12, True, (455, 346), (174, 72), 1),
                (16, False, (281, 346), (0, 72), 2),
                (16, True, (371, 274), (90, 0), 1),
                (20, False, (281, 274), (0, 0), 2)]:
            with self.subTest(limit=limit, newest=newest):
                r = schedule(self.rows, limit, newest)
                self.assertEqual(tuple(r[k]["seconds"] for k in PUSHES), times)
                self.assertEqual(tuple(r[k]["delay"] for k in PUSHES), delays)
                self.assertEqual(cost_per_pass(r, "push", 360)[0], hits)
                self.assertEqual(cost_per_pass(r, "push"), (2, Decimal("0.0360625")))

    def test_boundary_and_no_pass(self):
        r = schedule(self.rows, 12, True)
        self.assertEqual(cost_per_pass(r, "push", 346), (1, Decimal("0.072125")))
        self.assertEqual(cost_per_pass(r, "push", 345), (0, None))
        self.assertEqual(price(None), "undefined")

    def test_failed_coverage_still_costs_time_and_credits(self):
        for row in self.rows:
            if row["run"] == PUSHES[0]:
                row["workflow_result"] = "failure"
                if row["name"] == "coverage":
                    row["result"] = "failure"
        r = schedule(self.rows, 16, False)
        self.assertEqual(cost_per_pass(r, "push", 360), (1, Decimal("0.072125")))
        self.assertEqual(r[PUSHES[0]]["check"], "success")

    def test_failed_pr_counted_separately(self):
        r = schedule(self.rows, 16, False)
        count, cost = cost_per_pass(r, "pull_request")
        self.assertEqual((count, price(cost)), (1, "0.0271667"))

    def test_reject_missing_coverage(self):
        with self.assertRaises(ValueError):
            schedule([j for j in self.rows if j["job"] != "159948522586"], 16, True)

    def test_fixed_work_alone_exceeds_limit(self):
        with self.assertRaisesRegex(ValueError, "tests and summaries"):
            schedule(self.rows, 8, False)


if __name__ == "__main__":
    unittest.main()
