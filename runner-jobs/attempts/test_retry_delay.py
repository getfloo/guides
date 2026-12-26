import unittest

from retry_delay import measure, replay, sample


def check(pages):
    return measure(pages, "checks", "Unit tests", 2)


class Recovery(unittest.TestCase):
    def setUp(self):
        self.pages = sample(1, 20, 240)
        self.a, self.b = self.pages[0]["jobs"]

    def test_same_gap_changes_the_choice(self):
        data = replay()
        self.assertEqual([r["time_to_pass_s"] for r in data.values()], [300, 115, 75])
        for row in data.values():
            self.assertEqual(row["time_to_pass_s"], sum(row[k] for k in
                             ("pre_start_s", "before_test_s", "test_s", "after_test_s", "between_jobs_s")))

    def test_gap_is_separate_from_pre_start(self):
        row = check([dict(total_count=2, jobs=[j]) for j in (self.b, self.a)])
        self.assertEqual((row["between_jobs_s"], row["pre_start_s"], row["test_s"]), (240, 10, 40))

    def test_no_pass(self):
        self.b["conclusion"] = self.b["steps"][0]["conclusion"] = "failure"
        row = check(self.pages)
        self.assertIsNone(row["time_to_pass_s"])
        self.assertEqual(row["observed_through_attempt"], 2)

    def test_stop_at_first_success(self):
        self.a["conclusion"] = self.a["steps"][0]["conclusion"] = "success"
        row = check(self.pages)
        self.assertEqual((row["first_pass_attempt"], row["between_jobs_s"], row["time_to_pass_s"]),
                         (1, 0, 30))

    def test_missing_final_retry(self):
        with self.assertRaisesRegex(ValueError, "final attempt"):
            check([dict(total_count=1, jobs=[self.a])])

    def test_overlap(self):
        with self.assertRaisesRegex(ValueError, "overlapping"):
            check(sample(1, 20, -1))

    def test_mixed_commits(self):
        self.b["head_sha"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "mixed"):
            check(self.pages)

    def test_cancelled_check(self):
        self.b["conclusion"] = self.b["steps"][0]["conclusion"] = "cancelled"
        with self.assertRaisesRegex(ValueError, "executed"):
            check(self.pages)


if __name__ == "__main__":
    unittest.main()
