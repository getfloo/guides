import unittest
from decimal import Decimal
from itertools import combinations

from matrix import LINUX, plan, read


class MatrixTest(unittest.TestCase):
    def setUp(self):
        self.rows = read()

    def test_all_sixteen_linux_placements(self):
        # Each entry is job seconds and separately rounded GitHub minutes.
        observed = {"stable": (67, 2), "pinned": (70, 2), "nightly": (61, 2), "beta": (56, 1)}
        for n in range(5):
            for selected in combinations(LINUX, n):
                seconds = sum(observed[c][0] for c in selected)
                kept = 226 - 6 * sum(observed[c][1] for c in selected)
                self.assertEqual(plan(self.rows, selected),
                                 (Decimal("0.226"), Decimal(kept) / 1000, seconds))

    def test_require_native_hosts(self):
        for case in ("macos", "win-gnu", "win-msvc", "winaarch64-msvc", "missing"):
            with self.assertRaises(ValueError):
                plan(self.rows, [case])

    def test_no_missing_or_repeated_variants(self):
        for rows in (self.rows[1:], self.rows[1:] + self.rows[1:2]):
            with self.assertRaises(ValueError):
                plan(rows, LINUX)

    def reject(self, case, **edits):
        rows = [dict(r, **edits) if r["variant"] == case else r for r in self.rows]
        with self.assertRaises(ValueError):
            plan(rows, LINUX)

    def test_arm_requires_its_own_label(self):
        self.reject("winaarch64-msvc", label="windows-latest")

    def test_same_attempt_only(self):
        for key in ("run", "revision", "attempt"):
            self.reject("macos", **{key: "other"})
        self.reject("stable", job=self.rows[0]["job"])

    def test_green_job_with_skipped_setup_or_test(self):
        self.reject("stable", packages="skipped")
        self.reject("win-msvc", tests="skipped")
        self.reject("pinned", result="failure")

    def test_reversed_window(self):
        self.reject("beta", ended="2026-01-01T00:00:00Z")


if __name__ == "__main__":
    unittest.main()
