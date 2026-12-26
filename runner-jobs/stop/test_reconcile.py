import unittest

from reconcile import reconcile


class Incident(unittest.TestCase):
    def setUp(self):
        self.request = dict(id="A", stage="closed", job_id=1)
        self.job = dict(job_id=1, status="cancelled", completed_at="2026-12-01T00:00:30Z",
                        cost_usd="0.00175")

    def test_closed_and_closed_without_amount(self):
        self.assertEqual(reconcile([self.request], dict(jobs=[self.job])),
                         dict(check_runs=[], missing_charge=[], reported_usd="0.00175"))
        row = dict(self.job, cost_usd=None)
        self.assertEqual(reconcile([self.request], dict(jobs=[row]))["missing_charge"], ["A"])

    def test_unassigned_is_unresolved(self):
        result = reconcile([dict(self.request, stage="pending", job_id=None)], dict(jobs=[]))
        self.assertEqual(result["check_runs"], ["A"])
        self.assertEqual(result["missing_charge"], ["A"])

    def test_conflicting_or_missing_evidence(self):
        for jobs in ([], [dict(self.job, status="running")], [dict(self.job, status="unexpected")],
                     [dict(self.job, completed_at=None)]):
            self.assertEqual(reconcile([self.request], dict(jobs=jobs))["check_runs"], ["A"])

    def test_partial_snapshot_excludes_unrelated_charge(self):
        other = dict(self.job, job_id=2, cost_usd="5.00")
        result = reconcile([self.request], dict(jobs=[other, self.job]))
        self.assertEqual(result["reported_usd"], "0.00175")

    def test_reject_double_counting(self):
        for other in (self.request, dict(self.request, id="B")):
            with self.assertRaises(ValueError):
                reconcile([self.request, other], dict(jobs=[self.job]))

    def test_invalid_charges(self):
        for cost in ("NaN", "-1", "Infinity"):
            with self.assertRaises(ValueError):
                reconcile([self.request], dict(jobs=[dict(self.job, cost_usd=cost)]))


if __name__ == "__main__":
    unittest.main()
