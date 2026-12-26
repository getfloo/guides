from decimal import Decimal
import unittest

from history import rehearse, replay, sample


class HistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clones = rehearse()

    def setUp(self):
        self.rows = sample()

    def test_same_files_and_commit(self):
        for key in ("head", "tree"):
            self.assertEqual(self.clones["shallow"][key], self.clones["full"][key])

    def test_depth_changes_description(self):
        shallow, full = self.clones["shallow"], self.clones["full"]
        self.assertTrue(shallow["head"].startswith(shallow["description"]))
        self.assertEqual(full["description"], "v1.0-1-g" + shallow["description"])

    def test_price_only_selected_tests(self):
        seconds, credits = replay(self.rows[::-1])
        self.assertEqual(seconds, 743)
        self.assertEqual(credits.quantize(Decimal("0.000001")), Decimal("0.028894"))

    def test_other_commit(self):
        self.rows[0]["head_sha"] = "0" * 40
        self.assertRaises(ValueError, replay, self.rows)

    def test_duplicate(self):
        self.rows[1] = self.rows[0]
        self.assertRaises(ValueError, replay, self.rows)

    def test_missing_test(self):
        self.rows[0]["passed_steps"].remove("oldtest")
        self.assertRaises(ValueError, replay, self.rows)

    def test_missing_version_suffix(self):
        self.rows[-1]["version"] = self.rows[0]["version"]
        self.assertRaises(ValueError, replay, self.rows)

    def test_missing_history(self):
        self.rows[-1]["checkout_depth"] = 1
        self.assertRaises(ValueError, replay, self.rows)

    def test_checkout_outside_job(self):
        self.rows[0]["checkout_end"] = self.rows[-1]["completed_at"]
        self.assertRaises(ValueError, replay, self.rows)

    def test_failed_test(self):
        self.rows[0]["conclusion"] = "failure"
        self.assertRaises(ValueError, replay, self.rows)


if __name__ == "__main__":
    unittest.main()
