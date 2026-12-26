import unittest
from decimal import Decimal

from split_cost import HEADS, SCAN, overage, per_pass, records, replay


class SplitCostTests(unittest.TestCase):
    def test_public_trace(self):
        seconds, minutes, credits, passes = replay(records())
        self.assertEqual((seconds, minutes, passes), (1434, 31, 2))
        self.assertEqual(f"{credits:.6f}", "0.050208")
        self.assertEqual(per_pass(credits, passes), "0.025104")
        self.assertEqual(per_pass(overage(minutes, 0), passes), "0.093000")

    def test_allowance_once_for_whole_sample(self):
        self.assertEqual(overage(31, 20), Decimal("0.066"))
        for remaining in (31, 100):
            self.assertEqual(overage(31, remaining), 0)
        with self.assertRaises(ValueError):
            overage(31, -1)

    def test_round_each_scan_separately(self):
        rows = records()
        for r in rows:
            if r["path"] == SCAN:
                r.update(started="2026-12-25T00:00:00Z", finished="2026-12-25T00:01:01Z")
        self.assertEqual(replay(rows)[:2], (16 * 61, 32))

    def test_missing_run_or_expected_skip(self):
        rows = records()
        for key, value in (("path", SCAN), ("name", "publish"), ("name", "coverage")):
            with self.assertRaises(ValueError):
                replay([r for r in rows if r[key] != value])

    def test_wrong_join_or_label(self):
        rows = records()
        for key, value in (("attempt", "2"), ("head", HEADS[-1][0]), ("job", rows[1]["job"]),
                           ("label", "other"), ("result", "skipped"), ("run", "0")):
            with self.assertRaises(ValueError):
                replay([dict(rows[0], **{key: value})] + rows[1:])

    def test_zero_passes_keep_all_costs(self):
        rows = records()
        for r in rows:
            if r["path"] == SCAN:
                r["workflow_result"] = "failure"
                if r["name"] == "Analyze (python)":
                    r["result"] = "failure"
        self.assertEqual(replay(rows)[:3], replay(records())[:3])
        self.assertEqual(replay(rows)[3], 0)
        self.assertEqual(per_pass(Decimal("1"), 0), "undefined")

    def test_workflow_result_conflict(self):
        rows = records()
        rows[0]["result"] = "failure"
        with self.assertRaises(ValueError):
            replay(rows)


if __name__ == "__main__":
    unittest.main()
