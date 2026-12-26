import unittest
from decimal import Decimal

from status import read_jobs, replay, totals


class CIStatus(unittest.TestCase):
    def setUp(self):
        self.rows = read_jobs()

    def test_cost_per_push_outcome(self):
        cost, checks, workflows = totals(replay(self.rows[::-1]), "push")
        self.assertEqual((checks, workflows), (6, 5))
        self.assertEqual(f"{cost / checks:.6f}", "0.036382")
        self.assertEqual(f"{cost / workflows:.6f}", "0.043658")

    def test_pr_cost_includes_failed_and_cancelled_work(self):
        result = replay(self.rows)
        cost, checks, workflows = totals(result, "pull_request")
        self.assertEqual((checks, workflows), (7, 7))
        self.assertEqual(f"{cost:.6f}", "0.125500")
        cancelled, = [r for r in result if r["result"] == "cancelled"]
        self.assertGreater(cancelled["credits"], 0)
        self.assertEqual(cancelled["check"], "failure")

    def test_wait_begins_at_job_creation(self):
        run, = [r for r in replay(self.rows) if r["coverage"] == "failure"]
        self.assertEqual(run["run"], "51733400328")
        self.assertEqual((run["before_creation"], run["wait"], run["duration"], run["tail"]),
                         (159, 8, 4, 169))
        self.assertEqual(run["credits"], Decimal("0.0405"))

    def test_omitted_skip_and_omitted_run(self):
        with self.assertRaises(ValueError):
            replay([r for r in self.rows if r["result"] != "skipped"])
        with self.assertRaises(ValueError):
            replay(self.rows[3:])

    def test_duplicate_receipt(self):
        self.rows[-1]["job"] = self.rows[0]["job"]
        with self.assertRaises(ValueError):
            replay(self.rows)

    def test_different_head_event_attempt_or_label(self):
        for key, value in (("head", "0"*40), ("event", "pull_request"),
                           ("attempt", "2"), ("label", "ubuntu-latest")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                replay([dict(self.rows[0], **{key: value})] + self.rows[1:])

    def test_coverage_not_optional_for_push_result(self):
        for row in self.rows:
            if row["run"] == "51733400328":
                row["workflow_result"] = "success"
        with self.assertRaises(ValueError):
            replay(self.rows)

    def test_summary_creation_predates_dependency(self):
        summary = next(r for r in self.rows if r["name"] == "pr-check")
        summary["created"] = "2026-12-25T00:41:23Z"
        with self.assertRaises(ValueError):
            replay(self.rows)

    def test_invalid_timestamp_order(self):
        self.rows[0]["started"] = self.rows[0]["finished"]
        with self.assertRaises(ValueError):
            replay(self.rows)


if __name__ == "__main__":
    unittest.main()
