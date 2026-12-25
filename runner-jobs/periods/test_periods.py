import unittest

from compare import compare, usd
from sample import sample


class Periods(unittest.TestCase):
    def setUp(self):
        self.data = sample()
        self.period = self.data["current"]
        self.pages = self.period["pages"]
        self.old, self.cancel = self.pages[-1]["rows"]

    def hold(self):
        with self.assertRaises(ValueError):
            compare(self.data)

    def test_flat_total_hides_failure(self):
        self.assertEqual(compare(self.data),
                         ([((1, 10), 700000, 500000), ((2, 20), 0, 200000)], (0, 1)))
        self.assertEqual(usd(-1), "-$0.000001")

    def test_missing_page(self):
        self.pages.pop()
        self.hold()

    def test_duplicate_page(self):
        self.pages[1] = self.pages[0]
        self.hold()

    def test_missing_nonstart_still_reconciles_money(self):
        self.pages[-1]["rows"].pop()
        self.hold()

    def test_mixed_cut(self):
        self.pages[-1]["snapshot"] = "changed"
        self.hold()

    def test_different_scope(self):
        for obj in [self.period, *self.pages]:
            obj["scope"] = "other"
        self.hold()

    def test_window_gap(self):
        self.period["start"] = "2026-12-09"
        self.hold()

    def test_duplicate_id(self):
        self.old["job_id"] = self.pages[0]["rows"][0]["job_id"]
        self.hold()

    def test_incomplete_or_unattributed(self):
        for field in ("unattributed_usd_micros", "total_usd_micros"):
            broken = sample()
            broken["prior"][field] += 1
            with self.assertRaises(ValueError):
                compare(broken)

    def test_unknown_is_not_zero(self):
        self.old["period_usd_micros"] = None
        self.hold()

    def test_pending(self):
        self.old["meter"] = "pending"
        self.hold()

    def test_cancellation_with_charge(self):
        self.old["outcome"] = "cancelled"
        self.assertEqual(compare(self.data)[0][1][-1], 200000)
        self.cancel["period_usd_micros"] = 0
        self.hold()

    def test_settled_zero(self):
        self.cancel.update(started=True, meter="settled", period_usd_micros=0)
        self.assertEqual(compare(self.data)[1], (0, 0))

    def test_job_crosses_boundary(self):
        self.old.update(job_id=51, repo_id=1, workflow_id=10)
        self.assertEqual(compare(self.data)[0], [((1, 10), 700000, 700000)])

    def test_jobs_snapshot_is_not_a_ledger(self):
        with self.assertRaises(KeyError):
            compare({"jobs": [], "period": {}})


if __name__ == "__main__":
    unittest.main()
