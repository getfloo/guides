from decimal import Decimal as D
import unittest

from worker import compare, observed, sample


class WorkerTests(unittest.TestCase):
    def test_public_jobs(self):
        self.assertEqual(observed(sample()), (1156, 5, 2657920272))

    def test_duplicate_workflow(self):
        rows = sample()
        rows[1] = rows[2]
        self.assertRaises(ValueError, observed, rows)

    def test_miss_with_bytes(self):
        rows = sample()
        rows[0]["cache"] = "miss"
        self.assertRaises(ValueError, observed, rows)

    def test_skipped_test(self):
        rows = sample()
        rows[2]["test"] = "skipped"
        self.assertRaises(ValueError, observed, rows)

    def test_new_pro_floor(self):
        added, per_pass, delta, ceiling = compare(115600, 600, D(20), D(0))
        self.assertEqual((added, per_pass, delta, ceiling), (D(25), D(25)/600, D(5), None))

    def test_keep_shared_worker(self):
        added, per_pass, delta, ceiling = compare(115600, 600, D(20), D(20), D(0))
        self.assertEqual((added, ceiling), (delta, 0))
        self.assertEqual(round(per_pass, 6), D("0.022478"))

    def test_retire_worker_threshold(self):
        cost = lambda s: compare(s, 600, D(20), D(0), D(0))
        self.assertEqual(cost(115600)[3], 171428)
        self.assertLess(cost(171428)[2], 0)
        self.assertGreater(cost(171429)[2], 0)

    def test_partial_credits_and_partial_retirement(self):
        self.assertEqual(compare(120000, 600, D(20), D(15), D(3))[2], D(6))

    def test_new_pro_overage(self):
        self.assertEqual(compare(240000, 600, D(30), D(0))[0], D(28))

    def test_failed_attempt_costs_time(self):
        self.assertGreater(compare(1300, 6, D(20), D(0), D(0))[1],
                           compare(1156, 6, D(20), D(0), D(0))[1])

    def test_invalid_inputs(self):
        for seconds, passes, before, unused in [(0, 1, D(2), None), (10, 0, D(2), None),
                                               (10, 1, D("NaN"), D(0)), (10, 1, D(0), D(26))]:
            self.assertRaises(ValueError, compare, seconds, passes, before, D(0), unused)


if __name__ == "__main__":
    unittest.main()
