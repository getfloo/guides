import unittest
from decimal import Decimal as D
from monorepo import jobs, month


class TestCosts(unittest.TestCase):
    def test_gate_and_retry(self):
        self.assertEqual(list(jobs(True, True, 60)), [3, 3, 60, 3, 120, 3, 300, 3])
        self.assertEqual(list(jobs(False, False, 0)), [20, 3, 61, 3, 3, 300, 3])
        gated = month(True)
        self.assertEqual((gated.passes, gated.jobs, gated.minutes, gated.seconds),
                         (2000, 12200, 20300, 756300))
        self.assertEqual(month(False).minutes - gated.minutes, 6000)
        self.assertEqual(month(False).seconds - gated.seconds, 162000)

    def test_per_job_rounding(self):
        for seconds, minutes in [(0, 18300), (1, 20300), (60, 20300), (61, 22300)]:
            m = month(True, seconds)
            self.assertEqual(m.minutes, minutes)
            self.assertEqual(m.jobs, 12200 if seconds else 10200)
        self.assertEqual(month(True, 61).bills()[0]-month(True, 60).bills()[0], 12)

    def test_allowance_once_and_setup(self):
        base = month(True)
        self.assertEqual(base.bills(), (D("103.80"), 200, D("44.1175"), 250))
        self.assertEqual(base.bills(60), (D("103.80"), 200, D("86.8175"), 250))
        for extra in (-1, 61, 0.5):
            with self.assertRaises(ValueError):
                base.bills(extra)
        with self.assertRaises(ValueError):
            month(True, -1)


if __name__ == "__main__":
    unittest.main()
