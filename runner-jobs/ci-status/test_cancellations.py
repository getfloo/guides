import unittest
from decimal import Decimal

from cancellations import compare, examples, inspect
from status import job_seconds, read_jobs, replay


class Cancellations(unittest.TestCase):
    def setUp(self):
        self.rows = read_jobs()
        self.cancel = next(r for r in self.rows if r["result"] == "cancelled")

    def test_observed_cancellation_and_failed_summary(self):
        self.assertEqual(job_seconds(self.cancel), 136)
        summary = next(r for r in self.rows if r["job"] == "159924599161")
        self.assertEqual((summary["result"], job_seconds(summary)), ("failure", 3))
        full, omitted = compare(self.rows)
        self.assertEqual(f"{full:.6f}", "0.017929")
        self.assertEqual(f"{omitted:.6f}", "0.016292")
        self.assertLess(omitted, Decimal("0.017"))
        self.assertGreater(full, Decimal("0.017"))

    def test_no_estimate_from_timestamps_alone(self):
        for change in (dict(assigned="no"), dict(assigned=""), dict(timed_steps="0"),
                       dict(timed_steps="-1"), dict(timed_steps=None)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replay([dict(j, **change) if j is self.cancel else j for j in self.rows])

    def test_missing_evidence_on_success(self):
        success = next(r for r in self.rows if r["result"] == "success")
        del success["assigned"]
        with self.assertRaisesRegex(ValueError, "runner ID"):
            compare(self.rows)

    def test_unassigned_and_assigned_without_steps(self):
        cases = inspect(examples())
        self.assertEqual(cases["153097704740"], "hold: no positive runner ID")
        self.assertEqual(cases["150795238483"], "hold: no timed step")
        self.assertEqual(cases["153100567990"], "3s observed")
        self.assertEqual(cases["153097707232"], "skipped")

    def test_green_summary_does_not_override_workflow(self):
        rows = examples()
        summary = next(r for r in rows if r["job"] == "150936201385")
        self.assertEqual((summary["result"], summary["workflow_result"]), ("success", "cancelled"))
        self.assertEqual(inspect(rows)[summary["job"]], "4s observed")

    def test_cancelled_release(self):
        cases = inspect(examples())
        self.assertEqual(cases["150260623613"], "229s observed")
        self.assertEqual(cases["150312867135"], "hold: invalid job timestamps")
        for job in ("150260623250", "150260623520", "150260623608", "150260623735"):
            self.assertEqual(cases[job], "hold: no positive runner ID")

    def test_incomplete_repeated_or_changed_run(self):
        rows = examples()
        for data in (rows[:-1], rows + [rows[-1]], [dict(rows[0], attempt="2")] + rows[1:],
                     [dict(rows[0], workflow_result="success")] + rows[1:]):
            with self.assertRaises(ValueError):
                inspect(data)


if __name__ == "__main__":
    unittest.main()
