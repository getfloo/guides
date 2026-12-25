"""Synthetic acceptance checks for the four explicit GitHub cache modes."""
import unittest

# Expected observations for a known seed, a fresh save and a later reader.
# A skipped operation is different from a permitted operation that missed.
EXPECTED = {
    "read": ("hit", "skipped", False),
    "none": ("skipped", "skipped", False),
    "write": ("hit", "saved", True),
    "write-only": ("skipped", "saved", True),
}


def verify(mode, restore, save, visible, dependency_build):
    if mode not in EXPECTED:
        raise ValueError("Specify the effective mode")
    if not dependency_build or (restore, save, visible) != EXPECTED[mode]:
        raise ValueError("Check the action logs, marker and build")


class ModeTest(unittest.TestCase):
    def test_four_trusted_cases(self):
        for mode, can_read, can_write in [
            ("read", True, False), ("none", False, False),
            ("write", True, True), ("write-only", False, True)
        ]:
            with self.subTest(mode=mode):
                verify(mode, "hit" if can_read else "skipped",
                       "saved" if can_write else "skipped", can_write, True)

    def test_reject_ambiguous_or_unexpected_results(self):
        for row in [
            ("read", "miss", "skipped", False, True),
            ("read", "hit", "skipped", True, True),
            ("none", "miss", "skipped", False, True),
            ("write-only", "hit", "saved", True, True),
            ("write", "hit", "saved", False, True),
            ("none", "skipped", "skipped", False, False),
        ]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                verify(*row)


if __name__ == "__main__":
    unittest.main()
