import unittest

from headroom import width


class HeadroomTests(unittest.TestCase):
    def test_leave_room_before_starting_the_batch(self):
        self.assertEqual(width("Pro", other=4, available=7, release=0), (6, 600))
        self.assertEqual(width("Pro", other=4, available=7, release=4), (4, 900))

    def test_placement_still_binds_after_upgrade(self):
        for plan in ("Pro", "Team"):
            self.assertEqual(width(plan, other=4, available=4, release=4), (3, 1200))

    def test_four_core_jobs_and_odd_headroom(self):
        self.assertEqual(width("Pro", other=3, available=8, release=2, nightly=4,
                               jobs=5, seconds=120), (2, 360))

    def test_only_release_fits(self):
        self.assertEqual(width("Pro", other=12, available=3, release=4), (0, None))
        self.assertEqual(width("Team", other=0, available=1, release=2), (0, None))

    def test_no_room_for_release(self):
        for other, available in ((13, 7), (0, 0)):
            with self.assertRaisesRegex(ValueError, "release cannot fit"):
                width("Pro", other=other, available=available, release=4)

    def test_invalid_inputs(self):
        for change in (dict(other=-1), dict(available=True), dict(nightly=0),
                       dict(release=3), dict(jobs=0), dict(seconds=1.5)):
            with self.assertRaises(ValueError):
                width("Team", **(dict(other=4, available=7, release=4) | change))


if __name__ == "__main__":
    unittest.main()
