import unittest

import matrix_retry as m


class RetryTests(unittest.TestCase):
    def setUp(self):
        self.data = m.snapshot()
        self.jobs = self.data[1]["jobs"]

    def test_new_ids_and_reverse_order_do_not_bill_carried_jobs_twice(self):
        self.jobs.reverse()
        self.assertTrue({j["id"] for j in self.jobs}.isdisjoint(
            j["id"] for j in self.data[0]["jobs"]))
        self.assertEqual(m.compare(self.data), (4833, 111, 4715))

    def test_other_commit(self):
        self.data[1]["head_sha"] = "0" * 40
        self.assertRaises(ValueError, m.compare, self.data)

    def test_missing_page(self):
        self.jobs.pop()
        self.assertRaises(ValueError, m.compare, self.data)

    def test_duplicate(self):
        self.jobs[0] = self.jobs[1]
        self.assertRaises(ValueError, m.compare, self.data)

    def test_unmatched_prior_window(self):
        next(j for j in self.jobs if j["name"] == "package")["started_at"] = "2026-12-25T15:01:17Z"
        self.assertRaises(ValueError, m.compare, self.data)

    def test_other_label(self):
        next(j for j in self.jobs if j["name"] == m.TEST)["labels"] = ["floo-4vcpu-ubuntu-2404"]
        self.assertRaises(ValueError, m.compare, self.data)

    def test_unsuccessful_check(self):
        next(j for j in self.jobs if j["name"] == "check")["conclusion"] = "failure"
        self.assertRaises(ValueError, m.compare, self.data)

    def test_changed_retry_scope(self):
        package = next(j for j in self.jobs if j["name"] == "package")
        package.update(started_at="2026-12-25T15:26:00Z", completed_at="2026-12-25T15:27:00Z")
        self.assertRaises(ValueError, m.compare, self.data)


if __name__ == "__main__":
    unittest.main()
