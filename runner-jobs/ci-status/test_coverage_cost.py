import unittest

from coverage_cost import NEW, OLD, RATE, per_pass, read_jobs, scenario, summarize


class CoverageTest(unittest.TestCase):
    def setUp(self):
        self.rows = read_jobs()
        self.groups = summarize(self.rows[::-1])

    def test_no_result_when_setup_fails(self):
        g = self.groups[OLD]
        self.assertEqual((g["jobs"], g["job"], g["passes"]), (3, 64, 0))
        self.assertIsNone(per_pass(g["job"], 0, RATE))

    def test_job_time_includes_failed_work(self):
        g = self.groups[NEW]
        self.assertEqual((g["passes"], g["job"], g["wait"]), (9, 2801, 84))
        self.assertEqual(f'{per_pass(g["job"], g["passes"], RATE):.6f}', "0.025935")

    def test_step_windows_are_inside_the_total(self):
        g = self.groups[NEW]
        self.assertEqual((g["cache"], g["install"], g["coverage"]), (172, 1080, 1358))
        self.assertEqual(g["job"] - g["cache"] - g["install"] - g["coverage"], 191)

    def test_extra_runtime_boundary(self):
        self.assertIn("(lower)", scenario(self.groups[NEW], 700, 9))
        self.assertIn("(higher)", scenario(self.groups[NEW], 701, 9))

    def test_changed_pass_count_gets_no_price_verdict(self):
        for passes in (0, 8, 10):
            self.assertIn("Unmatched", scenario(self.groups[NEW], 1, passes))

    def test_invalid_scenario(self):
        for changes in ((-1, 9), (1, -1), (0, 11)):
            with self.assertRaises(ValueError):
                scenario(self.groups[NEW], *changes)

    def test_missing_failure_or_replayed_row(self):
        for rows in (self.rows[1:], self.rows + self.rows[:1]):
            with self.assertRaises(ValueError):
                summarize(rows)

    def test_bad_identity_or_duration(self):
        for key, value in (("attempt", "2"), ("head", "0"*40), ("label", "macos-15"),
                           ("workflow", OLD), ("install_s", "9999"), ("wait_s", "-1"),
                           ("coverage_s", "")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                summarize(self.rows[:-1] + [dict(self.rows[-1], **{key: value})])

    def test_skip_cannot_be_a_success(self):
        self.rows[0]["result"] = "success"
        with self.assertRaises(ValueError):
            summarize(self.rows)


if __name__ == "__main__":
    unittest.main()
