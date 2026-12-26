import unittest
from decimal import Decimal as D
from fractions import Fraction as F

from overnight import compare


class NightlyCosts(unittest.TestCase):
    def test_thirty_nights(self):
        self.assertEqual(compare(), (90, D(".36"), D(".21175"), D(".21175"), 25, 205))

    def test_round_every_attempt(self):
        self.assertEqual(compare(github_seconds=120)[0], 60)
        self.assertEqual(compare(github_seconds=121)[0], 90)
        self.assertEqual(compare(attempts=31)[0], 93)

    def test_whole_second_boundary(self):
        for remaining in ("0", ".10", "1"):
            kwargs = dict(unused_pro_credits=D(remaining))
            limit = compare(**kwargs)[-1]
            self.assertLess(compare(floo_seconds=limit, **kwargs)[3], D(".36"))
            self.assertGreaterEqual(compare(floo_seconds=limit+1, **kwargs)[3], D(".36"))

    def test_exact_tie_is_not_a_saving(self):
        # 30 x 120 seconds on Floo is 0.21 credits.
        _, gh, _, old, _, limit = compare(github_usd=D(".33"), floo_seconds=120)
        self.assertEqual((gh, old, limit), (D(".21"), D(".21"), 119))

    def test_both_covered(self):
        row = compare(github_usd=D("18"), unused_pro_credits=D("1"))
        self.assertEqual((row[1], row[3], row[4], row[5]), (0, 0, 25, 0))

    def test_shared_credits_count_once(self):
        row = compare(unused_pro_credits=D(".10"))
        self.assertEqual((row[3], row[4]), (D(".11175"), 25))

    def test_new_plan_above_included_compute(self):
        row = compare(attempts=1000, floo_seconds=600, unused_pro_credits=D("5"))
        self.assertEqual(row[2:5], (35, 30, 35))

    def test_fractional_and_invalid(self):
        self.assertEqual(compare(attempts=1, floo_seconds=1)[2], F(7, 120000))
        for invalid in [dict(attempts=0), dict(attempts=True), dict(github_seconds=0),
                        dict(floo_seconds=21601), dict(github_usd=D("-1")),
                        dict(unused_pro_credits=D("26")), dict(github_usd=D("NaN"))]:
            with self.assertRaises(ValueError):
                compare(**invalid)


if __name__ == "__main__":
    unittest.main()
