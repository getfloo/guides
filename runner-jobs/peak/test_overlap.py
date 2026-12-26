import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO

from overlap import main, replay, sample, select


class TestOverlap(unittest.TestCase):
    def setUp(self):
        self.jobs = sample()

    def test_joint_peak(self):
        self.assertEqual(replay(self.jobs), (16, 0))
        self.assertEqual(replay(self.jobs, 2), (16, 101))
        self.assertEqual(replay(self.jobs, 2, [158753739513]), (12, 0))
        self.assertEqual(replay(self.jobs, 4, [158763250842]), (12, 0))

    def test_individual_peaks_miss_joint_overage(self):
        self.assertEqual(replay(self.jobs[:1], 2), (4, 0))
        self.assertEqual(replay(self.jobs[1:], 2), (12, 0))

    def test_back_to_back_jobs_share_no_seconds(self):
        first, second = self.jobs[:2]
        second["started_at"] = first["completed_at"]
        self.assertEqual(replay([first, second], 12), (4, 0))

    def test_count_failed_and_cancelled_windows(self):
        self.jobs[1]["conclusion"] = "failure"
        self.jobs[2]["conclusion"] = "cancelled"
        self.assertEqual(replay(self.jobs, 2), (16, 101))

    def test_completed_timeout_consumes_capacity(self):
        first, *second = self.jobs
        first["conclusion"] = "timed_out"
        selected = select([{"total_count": 1, "jobs": [first]}])
        self.assertEqual(replay(selected + second, 2), (16, 101))
        first["completed_at"] = None
        with self.assertRaises(ValueError):
            replay(selected + second, 2)

    def test_refuse_invalid_inputs(self):
        for jobs, other, keep in ((self.jobs * 2, 0, []), (self.jobs, -1, []),
                                  (self.jobs, 17, []), (self.jobs, 0, [1]), ([], 0, [])):
            with self.assertRaises(ValueError):
                replay(jobs, other, keep)

    def test_incomplete_window(self):
        for value in (None, self.jobs[0]["started_at"]):
            self.jobs[0]["completed_at"] = value
            with self.assertRaises(ValueError):
                replay(self.jobs)

    def test_filter_after_pagination(self):
        a, b, c = self.jobs[1:]
        b["labels"] = ["depot-ubuntu-24.04-8"]
        c["conclusion"] = "skipped"
        pages = [{"total_count": 3, "jobs": [a]}, {"total_count": 3, "jobs": [b, c]}]
        self.assertEqual(select(pages), [a])
        with self.assertRaises(ValueError):
            select(pages[:1])

    def test_mixed_and_duplicated_pages(self):
        for pair in (self.jobs[:2], [self.jobs[0]] * 2):
            with self.assertRaises(ValueError):
                select([{"total_count": 2, "jobs": pair}])

    @patch("sys.argv", ["overlap.py", "--pilot", "158763250842", "--list"])
    def test_pilot(self):
        out = StringIO()
        with redirect_stdout(out):
            main()
        self.assertIn("Move 1.", out.getvalue())
        self.assertIn("Peak 4 vCPUs", out.getvalue())


if __name__ == "__main__":
    unittest.main()
