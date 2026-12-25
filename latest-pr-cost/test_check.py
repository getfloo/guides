import unittest

from check import DRAFT, READY, replay


class LatestPR(unittest.TestCase):
    def test_short_jobs_and_cancelled_work(self):
        self.assertEqual(replay(DRAFT + READY), ({17, 18}, 10, 249))
        self.assertEqual(replay(READY), ({17, 18}, 7, 185))

    def test_old_success_and_missing_heads(self):
        self.assertEqual(replay(DRAFT), (set(), 3, 64))
        self.assertEqual(replay(DRAFT + READY[:-2]), ({17}, 8, 193))

    def test_no_mixing_attempts(self):
        later = [(17, "c", 4, "unit", "failure", 9),
                 (17, "c", 4, "integration", "success", 26)]
        self.assertEqual(replay(later + READY)[0], {18})
        earlier = [READY[0], (17, "c", 3, "integration", "failure", 44)]
        self.assertFalse(replay(earlier + later)[0])

    def test_reject_incomplete_duplicate_or_invalid_records(self):
        for rows in (READY[:-1], READY + READY[:1],
                     [(17, "c", 3, "unit", "never-started", 8)] + READY[1:],
                     [(17, "c", 3, "unit", "success", -1)] + READY[1:]):
            with self.assertRaises(ValueError):
                replay(rows)


if __name__ == "__main__":
    unittest.main()
