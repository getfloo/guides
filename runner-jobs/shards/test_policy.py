import unittest

from check import SHARDS
from fail_fast import compare
from test_check import row
from timing import release_waits


class FailFast(unittest.TestCase):
    def test_one_visible_failure(self):
        costs = compare([10])
        self.assertEqual(costs["fail_fast"]["runner_s"], 10 + 19 * 15 + 1200)
        self.assertEqual(costs["finish_all"]["runner_s"], 10 + 19 * 60 + 1200)
        self.assertEqual(costs["fail_fast"]["credits_per_passing_pr"], "0.08721")

    def test_hidden_failure_reverses_savings(self):
        costs = compare([10, 50])
        fast, full = costs["fail_fast"], costs["finish_all"]
        self.assertEqual([r["failed_shards"] for r in fast["rounds"]], [[0], [1], []])
        self.assertEqual([r["cancelled"] for r in fast["rounds"]], [19, 19, 0])
        self.assertEqual([r["runner_s"] for r in fast["rounds"]], [295, 1095, 1200])
        self.assertEqual([r["runner_s"] for r in full["rounds"]], [1140, 1200])
        self.assertEqual((fast["credits_per_passing_pr"], full["credits_per_passing_pr"]),
                         ("0.15108", "0.13650"))

    def test_boundary_results_count_and_every_final_pass_is_complete(self):
        for failures in ([], [10, 15], [10, 16], [10] * SHARDS, [60]):
            for data in compare(failures).values():
                self.assertEqual(data["rounds"][-1]["passed"], SHARDS)
                self.assertEqual(sum(len(r["failed_shards"]) for r in data["rounds"]), len(failures))
        self.assertEqual(compare([10, 15])["fail_fast"]["revisions"], 2)
        self.assertEqual(compare([10, 16])["fail_fast"]["revisions"], 3)

    def test_no_savings_if_every_job_finishes_before_stop(self):
        costs = compare([10, 50], lag=50)
        self.assertEqual(costs["fail_fast"], costs["finish_all"])

    def test_invalid_inputs(self):
        for params in (dict(failures=[61]), dict(failures=[1]*21), dict(failures=[0]),
                       dict(failures=[], lag=-1), dict(failures=[], runtime=0)):
            with self.assertRaises(ValueError):
                compare(**params)


def deadline(delays):
    groups = []
    for i, delay in enumerate(delays, 1):
        job = dict(row(i, "resolve", delay or 0, 90), run_id=i)
        if delay is None:
            job.update(runner_id=None, started_at=None, conclusion="cancelled")
        groups.append([job])
    return release_waits(groups, "resolve", "release-label", "main", deadline=30)


class Deadline(unittest.TestCase):
    def test_p95_omits_unconfirmed_jobs(self):
        result = deadline([10] * 18 + [None, None])
        self.assertEqual(result["p95_nearest_rank_s"], 10)
        self.assertEqual((result["on_time"], result["total"], result["confirmed_fraction"]), (18, 20, .9))

    def test_at_deadline_and_late(self):
        result = deadline([30, 31, None])
        self.assertEqual((result["on_time"], result["late_starts"], result["unstarted"]), (1, 1, 1))

    def test_no_starts(self):
        result = deadline([None])
        self.assertIsNone(result["p95_nearest_rank_s"])
        self.assertEqual(result["confirmed_fraction"], 0)

    def test_missing_exports_and_invalid_deadline(self):
        with self.assertRaises(ValueError):
            deadline([])
        with self.assertRaises(ValueError):
            release_waits([], "resolve", "release-label", "main", deadline=-1)


if __name__ == "__main__":
    unittest.main()
