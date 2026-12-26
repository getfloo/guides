import unittest

from report import HERE, check_assets, read_jobs, summarize


class TestRelease(unittest.TestCase):
    def setUp(self):
        self.rows = read_jobs()
        self.names = (HERE / "assets.txt").read_text().splitlines()

    def test_public_jobs(self):
        result = summarize(self.rows[::-1])
        self.assertIn("24 successful Floo jobs. Job-window estimate: 0.315042 credits", result)
        self.assertIn("v2026.12.16   last build to release start: 5282s", result)
        self.assertTrue(any("159908759161" in line and "0.001000" in line for line in result))

    def test_wrong_revision_or_attempt(self):
        for key in ("run", "sha", "tag", "attempt"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                summarize([dict(self.rows[0], **{key: "2"})] + self.rows[1:])

    def test_duplicate_receipt(self):
        self.rows[1]["job"] = self.rows[0]["job"]
        with self.assertRaises(ValueError):
            summarize(self.rows)

    def test_missing_mac_or_publish_job(self):
        for target in ("aarch64-apple-darwin", "release"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                summarize([r for r in self.rows if r["target"] != target])

    def test_incompatible_job(self):
        for key, value in (("end", self.rows[0]["start"]), ("result", "cancelled"),
                           ("result", "failure"), ("label", "ubuntu-latest")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                summarize([dict(self.rows[0], **{key: value})] + self.rows[1:])

    def test_overlapping_publish(self):
        self.rows[0]["end"] = "2026-12-25T04:52:50Z"
        with self.assertRaises(ValueError):
            summarize(self.rows)

    def test_asset_inventory(self):
        check_assets(self.names)
        for bad in (self.names[:-1], self.names + self.names[:1],
                    self.names[:-1] + ["unexpected.exe"]):
            with self.assertRaises(ValueError):
                check_assets(bad)


if __name__ == "__main__":
    unittest.main()
