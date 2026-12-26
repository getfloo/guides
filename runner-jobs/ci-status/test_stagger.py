import unittest
from datetime import datetime, timedelta

from stagger import first_fit, histogram, read_jobs, sample


class StaggerTests(unittest.TestCase):
    def setUp(self):
        self.jobs, self.cost = sample(read_jobs())

    def test_observed_peak_and_cost_include_failed_pr_and_exclude_skips(self):
        self.assertEqual(len(self.jobs), 10)
        self.assertEqual(f"{self.cost:.6f}", "0.099292")
        counts = histogram(self.jobs)
        self.assertEqual(sum(counts.values()), 519)
        self.assertEqual((max(counts), counts[20], counts[18]), (20, 59, 3))

    def test_adjacent_jobs_do_not_overlap(self):
        a = datetime(2026, 12, 25)
        b, c = a + timedelta(seconds=1), a + timedelta(seconds=2)
        self.assertEqual(histogram([(a, b, 4, False), (b, c, 2, True)]), {4: 1, 2: 1})

    def test_summary_still_overlaps_after_first_pr_test_ends(self):
        self.assertEqual(max(histogram(self.jobs, 59)), 18)
        self.assertEqual(first_fit(self.jobs, 16), 70)
        self.assertEqual(max(histogram(self.jobs, 70)), 16)

    def test_later_pr_changes_the_answer(self):
        self.assertEqual(histogram(self.jobs, 252)[16], 1)
        self.assertEqual(first_fit(self.jobs, 12), 253)
        self.assertEqual(max(histogram(self.jobs, 253)), 12)

    def test_no_move_and_impossible_move(self):
        self.assertEqual(first_fit(self.jobs, 20), 0)
        self.assertIsNone(first_fit(self.jobs, 8))

    def test_incomplete_sample(self):
        with self.assertRaises(ValueError):
            sample([r for r in read_jobs() if r["job"] != "159949139950"])


if __name__ == "__main__":
    unittest.main()
