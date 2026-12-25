from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from check import example, verify
from timing import batch, jobs, release_waits


class Artifacts(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.revision = example(self.root)
        self.report = self.root / "report-101-1-4" / "report.json"

    def test_complete(self):
        self.assertEqual(verify(self.root, self.revision), "20 reports, 1000 cases, 0 failures")

    def test_missing(self):
        self.report.unlink()
        with self.assertRaises(ValueError):
            verify(self.root, self.revision)

    def test_other_attempt(self):
        self.report.parent.rename(self.root / "report-101-2-4")
        with self.assertRaises(ValueError):
            verify(self.root, self.revision)

    def test_mismatches(self):
        original = json.loads(self.report.read_text())
        for changes in (dict(sha="another"), dict(shard=5), dict(failures=[4]),
                        dict(cases=[4] * 50), dict(attempt="2"), dict(run="102")):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.report.write_text(json.dumps(dict(original, **changes)))
                verify(self.root, self.revision)


def row(i, name, start, end):
    def stamp(s):
        return (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=s)).isoformat()
    return dict(id=i, name=name, run_id=1, run_attempt=1, head_sha="abc", conclusion="success",
                created_at=stamp(0), started_at=stamp(start), completed_at=stamp(end), runner_id=i + 1,
                labels=["release-label"], head_branch="main")


class Timing(unittest.TestCase):
    def test_three_waves(self):
        shards = [row(i, f"shard-{i}", 60 * (i // 8), 60 * (i // 8 + 1)) for i in range(20)]
        rows = shards + [row(20, "verify", 185, 192)]
        got = batch(jobs([dict(total_count=21, jobs=rows)]))
        self.assertEqual(got["first_shard_created_to_verification_s"], 192)
        self.assertEqual(got["slowest_shard_wait_s"], 120)
        for changes in (dict(name="shard-0"), dict(conclusion="failure")):
            with self.assertRaises(ValueError):
                batch(shards + [dict(rows[-1], **changes)])

    def test_truncated_and_mixed(self):
        first = row(1, "a", 0, 10)
        for rows in ([first], [first, first], [first, dict(first, id=2, run_attempt=2)]):
            with self.assertRaises(ValueError):
                jobs([dict(total_count=2, jobs=rows)])

    def test_release_tail(self):
        groups = [[dict(row(i, "resolve", i, i + 1), run_id=i)] for i in range(1, 21)]
        groups.append([dict(groups[0][0], run_id=21, runner_id=None)])
        stats = release_waits(groups, "resolve", "release-label", "main")
        self.assertEqual(stats, dict(starts=20, unstarted=1, median_s=10.5, p95_nearest_rank_s=19, max_s=20))
        for changes in (dict(head_branch="pr"), dict(labels=["other"]), dict(run_id=1), dict(run_attempt=2)):
            with self.assertRaises(ValueError):
                release_waits(groups[:-1] + [[dict(groups[-1][0], **changes)]],
                              "resolve", "release-label", "main")


if __name__ == "__main__":
    unittest.main()
