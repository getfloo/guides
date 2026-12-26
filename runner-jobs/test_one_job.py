import unittest
from decimal import Decimal

from one_job import HERE, load, match


class TestOneJob(unittest.TestCase):
    def setUp(self):
        self.github = load(HERE / "sample_github_job.json")
        self.floo = load(HERE / "sample.json")
        self.row = next(r for r in self.floo["jobs"] if r["job_id"] == 102)

    def compare(self):
        return match(self.github, self.floo, 102, "a" * 40, "Test import")

    def test_exact_job(self):
        self.assertEqual(self.compare(),
                         "Job 102, attempt 2. Queue 5 s, run 35 s. Reported USD 0.012.")

    def test_wrong_attempt_same_name_and_commit(self):
        self.floo["jobs"] = [dict(self.row, job_id=101)]
        with self.assertRaisesRegex(ValueError, "matching row"):
            self.compare()

    def test_names_alone_are_insufficient(self):
        for change in ({"id": 101}, {"run_id": 67}, {"head_sha": "b" * 40},
                       {"runner_id": 0}, {"run_attempt": None}, {"conclusion": "failure"},
                       {"status": "in_progress"}, {"labels": ["ubuntu-latest"]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                match(dict(self.github, **change), self.floo, 102, "a" * 40, "Test import")

    def test_skipped_or_duplicate_step(self):
        step = self.github["steps"][0]
        for steps in ([], [step, step], [dict(step, conclusion="skipped")]):
            self.github["steps"] = steps
            with self.assertRaisesRegex(ValueError, "passing step"):
                self.compare()

    def test_receipt_mismatch_and_incomplete(self):
        for change in ({"repo": "example/web"}, {"status": "running"}, {"started_at": None},
                       {"completed_at": None}, {"url": "https://github.com/example/api"},
                       {"label": "floo-2vcpu-ubuntu-2404"}, {"queued_at": self.row["completed_at"]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                match(self.github, {"jobs": [dict(self.row, **change)]}, 102, "a" * 40, "Test import")

    def test_zero_is_reported(self):
        self.row["cost_usd"] = 0
        self.assertIn("USD 0.", self.compare())

    def test_invalid_amount(self):
        for value in (None, "0", -1, True, Decimal("NaN"), Decimal("Infinity")):
            self.row["cost_usd"] = value
            with self.assertRaisesRegex(ValueError, "reported cost"):
                self.compare()

    def test_missing_or_duplicate(self):
        for rows in ([], [self.row, self.row], [self.row] * 51):
            self.floo["jobs"] = rows
            with self.assertRaises(ValueError):
                self.compare()


if __name__ == "__main__":
    unittest.main()
