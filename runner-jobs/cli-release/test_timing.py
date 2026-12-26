import unittest

from timing import WINDOWS, publications, read_jobs, timeline


class TimingTest(unittest.TestCase):
    def setUp(self):
        self.jobs = read_jobs()
        self.tags = publications()

    def test_bounds_and_publication(self):
        rows = timeline(self.jobs[::-1], self.tags[::-1], WINDOWS, 120)
        self.assertEqual([r["total"] for r in rows], [309, 279, 309, 300, 523, 5702])
        self.assertEqual([r["earlier"] for r in rows], [96, 42, 51, 53, 120, 120])
        for r in rows:
            self.assertEqual(r["build_span"] + r["gap"] + r["to_publication"], r["total"])

    def test_non_blocking_saves_no_elapsed_time(self):
        for row in timeline(self.jobs, self.tags, "x86_64-unknown-linux-musl", 60):
            self.assertEqual(row["job_cut"], 60)
            self.assertEqual(row["earlier"], 0)

    def test_never_cut_before_start(self):
        row = timeline(self.jobs, self.tags, WINDOWS, 999)[0]
        self.assertEqual((row["job_cut"], row["earlier"]), (274, 96))

    def test_tied_for_last(self):
        win = next(j for j in self.jobs if j["target"] == WINDOWS)
        mac = next(j for j in self.jobs if j["target"] == "aarch64-apple-darwin")
        mac["end"] = win["end"]
        self.assertEqual(timeline(self.jobs, self.tags, WINDOWS, 120)[0]["earlier"], 0)

    def test_publication_must_be_inside_the_job(self):
        for time in ("04:52:45", "04:53:11"):
            self.tags[0]["published_at"] = f"2026-12-25T{time}Z"
            with self.assertRaises(ValueError):
                timeline(self.jobs, self.tags, WINDOWS, 120)

    def test_require_one_record_per_tag(self):
        for tags in (self.tags[1:], self.tags + self.tags[:1], self.tags[1:] + self.tags[-1:]):
            with self.assertRaises(ValueError):
                timeline(self.jobs, tags, WINDOWS, 120)

    def test_wrong_attempt(self):
        self.jobs[0]["attempt"] = "2"
        with self.assertRaises(ValueError):
            timeline(self.jobs, self.tags, WINDOWS, 120)

    def test_invalid_scenario(self):
        for target, seconds in (("release", 10), (WINDOWS, -1), (WINDOWS, 1.5)):
            with self.assertRaises(ValueError):
                timeline(self.jobs, self.tags, target, seconds)


if __name__ == "__main__":
    unittest.main()
