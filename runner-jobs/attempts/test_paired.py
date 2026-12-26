from pathlib import Path
import unittest

from paired import load, summarize


class Paired(unittest.TestCase):
    def setUp(self):
        self.rows = load(Path(__file__).with_name("pairs.json"))
        self.costs = {str(r["job"]): "0.001" for r in self.rows}

    def test_observations(self):
        results = summarize(reversed(self.rows))
        self.assertEqual([r["overlap_s"] for r in results.values()], [18, 21, 20])
        for r in results.values():
            self.assertTrue(r["same_image"] and r["same_tree"])
            self.assertFalse(r["same_checkout"])
            self.assertIsNone(r["push"]["reported_usd"])
            self.assertNotIn("pair_usd", r)
        for event, expected in [("push", (7, 21, 28, 5)), ("pull_request", (6, 180, 186, 125))]:
            job = results[79][event]
            self.assertEqual((job["pre_start_s"], job["running_s"], job["total_s"],
                              job["steps"]["Run bash frontend-env-var/check.sh"]), expected)

    def test_separate_job_charges_despite_shared_head(self):
        self.costs["160416504265"] = "0.015"
        result = summarize(self.rows, self.costs)
        self.assertEqual(result[79]["pair_usd"], "0.016")

    def test_missing_or_invalid_receipt(self):
        for bad in (None, "NaN", "-1", "1e2"):
            self.costs["160416504265"] = bad
            with self.assertRaises(ValueError):
                summarize(self.rows, self.costs)
        del self.costs["160416504265"]
        with self.assertRaises(ValueError):
            summarize(self.rows, self.costs)

    def test_missing_or_duplicate_job(self):
        for rows in ([], self.rows[:-1], self.rows + [self.rows[0]]):
            with self.assertRaises(ValueError):
                summarize(rows)

    def test_mismatched_conditions(self):
        for key in ("image", "tree"):
            rows = [dict(self.rows[0], **{key: "e"*40})] + self.rows[1:]
            self.assertFalse(summarize(rows)[75]["same_" + key])

    def test_invalid_intervals_or_selection(self):
        for change in (dict(created=self.rows[0]["ended"]), dict(steps={"other": 1}),
                       dict(steps={"other": 1000}), dict(head="a"*40), dict(event="push")):
            with self.assertRaises(ValueError):
                summarize([dict(self.rows[0], **change)] + self.rows[1:])

    def test_touching_intervals_do_not_overlap(self):
        push = self.rows[1]
        self.rows[0].update(started=push["ended"], ended="2026-12-26T02:12:45Z")
        self.assertEqual(summarize(self.rows)[75]["overlap_s"], 0)


if __name__ == "__main__":
    unittest.main()
