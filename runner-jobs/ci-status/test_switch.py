import unittest
from decimal import Decimal as D

from switch import amount, compare, read_jobs


class SwitchTests(unittest.TestCase):
    def setUp(self):
        self.jobs = read_jobs()

    def test_keep_github_at_lower_volume(self):
        passes, options = compare(self.jobs, 30)
        self.assertEqual((passes, len(options)), (360, 8))
        self.assertEqual(options[0], ((), D("13.68"), 0, D("13.68")))
        self.assertEqual(min(o[3] for o in options if o[0]), 25)

    def test_existing_plan_no_expiring_credits(self):
        _, options = compare(self.jobs, 30, existing_pro_left=0)
        self.assertEqual(options[0], (("coverage", "pr-check"), 0, D("4.28875"), D("4.28875")))
        self.assertEqual(next(o[3] for o in options if not o[0]), D("13.68"))

    def test_unused_credits_and_team_allowance_apply_once(self):
        _, options = compare(self.jobs, 30, github_left=0, existing_pro_left=2)
        self.assertEqual(options[0], (("test", "coverage", "pr-check"), 0,
                                      D("8.31375"), D("8.31375")))
        self.assertEqual(next(o[3] for o in options if not o[0]), D("31.68"))

    def test_new_plan_charged_once_and_ties_favor_fewer_changes(self):
        passes, options = compare(self.jobs, 60)
        self.assertEqual(passes, 720)
        self.assertEqual(options[0], (("test", "coverage"), 0, 25, 25))
        self.assertEqual(options[1], (("test", "coverage", "pr-check"), 0, 25, 25))
        self.assertEqual(next(o[3] for o in options if not o[0]), D("45.36"))

    def test_cost_above_pro_floor(self):
        _, options = compare(self.jobs, 120)
        self.assertEqual(options[0], (("test", "coverage"), 0, D("40.98"), D("40.98")))

    def test_two_core_boundary_rounds_each_job(self):
        for pct, cost in [(100, "16.56"), (134, "24.84"), (135, "25.56")]:
            _, opts = compare(self.jobs, 60, standard=True, github_heavy_percent=pct)
            self.assertEqual(next(o[3] for o in opts if not o[0]), D(cost))
            self.assertEqual(opts[0][3], min(D(cost), 25))

    def test_missing_attempt_or_invalid_input(self):
        for args in ((0,), (1, 19), (1, -1), (1, 0, 26), (1, 0, -1), (1, 0, 0, True, 0)):
            with self.assertRaises(ValueError):
                compare(self.jobs, *args)
        for text in ("NaN", "Infinity", "abc"):
            with self.assertRaises(ValueError):
                amount(text)
        with self.assertRaises(ValueError):
            compare(self.jobs[:-1], 30)


if __name__ == "__main__":
    unittest.main()
