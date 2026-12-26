import unittest
from datetime import timedelta
from decimal import Decimal

from handoff import WINDOWS, handoffs, publications, read_jobs, replay, two_slots

ARM = "aarch64-unknown-linux-musl"
X64 = "x86_64-unknown-linux-musl"


class HandoffTest(unittest.TestCase):
    def setUp(self):
        self.cuts, self.jobs, self.pubs = handoffs(), read_jobs(), publications()

    def rows(self):
        return replay(self.cuts, self.jobs, self.pubs)

    def test_cut_and_build_clocks(self):
        r = self.rows()[0]
        self.assertEqual((r["wait"], r["cut"], r["overlap"]), (7, 11, 3))
        self.assertEqual((r["before_build"], r["elapsed"]), (20, 329))
        self.assertEqual(r["delays"], {ARM: 13, X64: 15, WINDOWS: 113})

    def test_six_publications(self):
        rows = self.rows()
        total = sum(r["credits"] for r in rows)
        self.assertEqual(len(rows), 6)
        self.assertEqual(sum(r["cut"] for r in rows), 57)
        self.assertEqual(round(total, 6), Decimal("0.317417"))
        self.assertEqual(round(total/6, 6), Decimal("0.052903"))
        self.assertEqual(round(rows[0]["credits"], 6), Decimal("0.048042"))

    def test_no_three_way_overlap(self):
        row = next(r for r in self.rows() if r["tag"] == "v2026.12.16.1")
        self.assertEqual(max(row["delays"].values()), 0)

    def test_mac_completion_cannot_free_a_linux_slot(self):
        second = timedelta(seconds=1)
        builds = {k: (0 * second, n * second) for k, n in
                  [(ARM, 10), (X64, 20), (WINDOWS, 30), ("mac", 3)]}
        linux = {ARM, X64, WINDOWS}
        self.assertEqual(two_slots(builds, linux)[WINDOWS], 10)
        builds["mac"] = (0 * second, 45 * second)
        self.assertEqual(two_slots(builds, linux)[WINDOWS], 0)

    def test_missing_or_duplicate_cut(self):
        with self.assertRaises(ValueError):
            replay(self.cuts[:-1], self.jobs, self.pubs)
        self.cuts[-1] = self.cuts[0]
        with self.assertRaises(ValueError):
            self.rows()

    def test_wrong_job_or_retry(self):
        for key in ("cut_job", "cut_run", "tag", "sha", "attempt", "label", "result"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                replay([dict(self.cuts[0], **{key: "2"})] + self.cuts[1:], self.jobs, self.pubs)

    def test_dispatch_outside_step(self):
        self.cuts[0]["created"] = self.cuts[0]["end"]
        with self.assertRaisesRegex(ValueError, "dispatch step"):
            self.rows()

    def test_cut_competes_for_linux_slots(self):
        self.cuts[0]["end"] = "2026-12-25T04:48:09Z"
        with self.assertRaisesRegex(ValueError, "capacity overlap"):
            self.rows()

    def test_publication_outside_job(self):
        self.pubs[0]["published_at"] = self.cuts[0]["end"]
        with self.assertRaisesRegex(ValueError, "publication outside"):
            self.rows()


if __name__ == "__main__":
    unittest.main()
