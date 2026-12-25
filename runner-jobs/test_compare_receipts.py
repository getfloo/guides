"""Offline checks for the receipt and coverage comparison."""

import unittest
from decimal import Decimal

from compare_receipts import compare
from receipt_sample import sample


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.data = sample()
        self.rows = self.data["snapshots"][-1]["jobs"]
        self.jobs = self.data["revisions"][0]["candidate"]["jobs"]
        self.proof = self.jobs[0]["proof"]

    def test_all_charges_and_latest_receipt(self):
        result = compare(self.data)
        self.assertEqual(result["total"], dict(baseline=Decimal(".24"), candidate=Decimal(".16")))
        self.assertEqual(result["per_pass"], dict(baseline=Decimal(".12"), candidate=Decimal(".08")))
        self.assertTrue(result["comparable"])

    def test_fallen_out_of_window(self):
        self.rows.pop()
        with self.assertRaisesRegex(ValueError, "receipt"):
            compare(self.data)

    def test_fifty_unrelated_jobs_cannot_fill_gap(self):
        self.rows[:] = [dict(self.rows[0], job_id=i) for i in range(1, 51)]
        self.data["snapshots"][0]["jobs"].clear()
        with self.assertRaisesRegex(ValueError, "receipt"):
            compare(self.data)

    def test_missing_job(self):
        self.jobs.pop()
        with self.assertRaisesRegex(ValueError, "full attempts"):
            compare(self.data)

    def test_missing_attempt(self):
        self.data["revisions"][0]["baseline"]["jobs"][:2] = []
        with self.assertRaisesRegex(ValueError, "full attempts"):
            compare(self.data)

    def test_skipped_or_cancelled_job(self):
        for status in ("skipped", "cancelled"):
            self.jobs[0]["conclusion"] = self.rows[4]["status"] = status
            self.rows[4]["cost_usd"] = 0.01
            result = compare(self.data)
            self.assertFalse(result["comparable"])
            self.assertEqual(result["passed"]["candidate"], ["b" * 40])
            self.assertEqual(result["per_pass"]["candidate"], Decimal(".13"))

    def test_never_started_is_not_free(self):
        self.jobs[0]["conclusion"] = self.rows[4]["status"] = "skipped"
        self.rows[4].update(started_at=None, cost_usd=None)
        with self.assertRaisesRegex(ValueError, "unpriced"):
            compare(self.data)

    def test_no_pass(self):
        for spec in self.data["revisions"]:
            job = spec["candidate"]["jobs"][0]
            row = next(r for r in self.rows if r["job_id"] == job["id"])
            job["conclusion"] = row["status"] = "failure"
        result = compare(self.data)
        self.assertFalse(result["comparable"])
        self.assertIsNone(result["per_pass"]["candidate"])

    def test_reused_job(self):
        self.jobs[0]["id"] = 1003
        with self.assertRaisesRegex(ValueError, "reused job"):
            compare(self.data)

    def test_wrong_receipt(self):
        for key, value in (("repo", "different/repo"), ("name", "docs"), ("status", "running")):
            with self.subTest(key=key):
                row = self.rows[4]
                old, row[key] = row[key], value
                with self.assertRaisesRegex(ValueError, "receipt"):
                    compare(self.data)
                row[key] = old

    def test_different_head(self):
        self.jobs[0]["head_sha"] = "c" * 40
        with self.assertRaisesRegex(ValueError, "head"):
            compare(self.data)

    def test_wrong_checkout_or_proof(self):
        for key, value in (("tested_sha", "c" * 40), ("job_id", 1003), ("scope", "lower threshold")):
            with self.subTest(key=key):
                old, self.proof[key] = self.proof[key], value
                with self.assertRaises(ValueError):
                    compare(self.data)
                self.proof[key] = old

    def test_same_count_different_coverage(self):
        for key in ("lines", "branches"):
            with self.subTest(key=key):
                values = self.proof[key]
                old, values[0] = values[0], "other.py:6"
                with self.assertRaisesRegex(ValueError, "covered"):
                    compare(self.data)
                values[0] = old

    def test_green_job_with_skipped_or_substituted_test(self):
        for case in (["empty", "skipped"], ["different", "passed"], ["one-item", "passed"]):
            self.proof["cases"][0] = case
            with self.assertRaises(ValueError):
                compare(self.data)


if __name__ == "__main__":
    unittest.main()
