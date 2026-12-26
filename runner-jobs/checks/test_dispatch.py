"""Synthetic GitHub events and attempt exports. No API access."""
from copy import deepcopy
import unittest

from dispatch import compare, FLOO

SHA = "c" * 40
BASE = "ubuntu-latest"
OTHER = "blacksmith-2vcpu-ubuntu-2404"


def fixture(ref="refs/heads/main", private=True, baseline=BASE):
    # The guide's job condition runs before matrix expansion.
    template = dict(run_id=21, run_attempt=1, head_sha=SHA, status="completed")
    if not private or ref.lower() != "refs/heads/main":
        jobs = [dict(template, id=1, name="compare", conclusion="skipped")]
    else:
        jobs = [dict(template, id=i, name=f"compare ({value})", labels=[value],
                     conclusion="success", runner_id=i+10,
                     created_at="2026-12-01T00:00:45Z",
                     started_at="2026-12-01T00:01:00Z", completed_at="2026-12-01T00:02:00Z")
                for i, value in enumerate([baseline, FLOO], 1)]
    return [{"jobs": jobs, "total_count": len(jobs)}]


def check(pages, baseline=BASE):
    return compare(pages, 21, 1, SHA, baseline)


class Dispatch(unittest.TestCase):
    def setUp(self):
        self.pages = fixture()

    def test_one_pair_per_provider(self):
        for baseline in (BASE, OTHER):
            pages = fixture(baseline=baseline)
            pages[0]["jobs"].reverse()
            self.assertEqual(check(pages, baseline), [1, 2])

    def test_guard_skips_before_matrix(self):
        for event in (dict(private=False), dict(ref="refs/heads/topic"), dict(ref="refs/tags/main")):
            with self.assertRaisesRegex(ValueError, "skipped"):
                check(fixture(**event))

    def test_pending(self):
        self.pages[0]["jobs"][1].update(status="queued", conclusion=None)
        with self.assertRaisesRegex(ValueError, "queued"):
            check(self.pages)

    def test_combined_labels(self):
        self.pages[0]["jobs"][1]["labels"].append(BASE)
        with self.assertRaisesRegex(ValueError, "one requested label"):
            check(self.pages)

    def test_wrong_record(self):
        for change in (dict(head_sha="a"*40), dict(run_attempt=2), dict(run_id=22),
                       dict(conclusion="failure"), dict(runner_id=None), dict(id=1),
                       dict(started_at=None), dict(completed_at="2026-11-30T22:00:00Z"),
                       dict(labels=[BASE]), dict(name="unrelated")):
            pages = deepcopy(self.pages)
            pages[0]["jobs"][1].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(pages)

    def test_carried_baseline(self):
        jobs = self.pages[0]["jobs"]
        for job in jobs:
            job.update(run_attempt=2, created_at="2026-12-01T00:03:00Z")
        jobs[1].update(started_at="2026-12-01T00:03:10Z", completed_at="2026-12-01T00:04:00Z")
        with self.assertRaisesRegex(ValueError, "before this attempt"):
            compare(self.pages, 21, 2, SHA, BASE, "2026-12-01T00:02:59Z")

    def test_partial_rerun(self):
        self.pages[0]["jobs"].pop()
        self.pages[0]["total_count"] = 1
        with self.assertRaises(ValueError):
            check(self.pages)

    def test_extra_job(self):
        jobs = self.pages[0]["jobs"]
        jobs.append(dict(jobs[0], id=3, name="unrelated"))
        self.pages[0]["total_count"] = 3
        with self.assertRaises(ValueError):
            check(self.pages)


if __name__ == "__main__":
    unittest.main()
