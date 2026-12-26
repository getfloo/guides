from decimal import Decimal
import unittest

import merge_queue as mq


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.data = mq.snapshot()
        self.first, self.retry, self.group = self.data["attempts"]

    def test_two_events_and_one_retry(self):
        self.retry["jobs"].reverse()
        result = mq.replay(self.data)
        self.assertEqual(result["Linux"], {"pull_request": 972, "merge_group": 861, "passes": 2})
        self.assertEqual(mq.per_pass(result["Linux"]), Decimal("0.106925"))

    def test_green_skips_still_consume_runner_time(self):
        row = mq.replay(self.data)["online"]
        self.assertEqual(row, {"pull_request": 1250, "merge_group": 134, "passes": 0})
        self.assertIsNone(mq.per_pass(row))

    def test_pr_head_is_not_group_head(self):
        self.group["head_sha"] = self.first["head_sha"]
        self.assertRaises(ValueError, mq.replay, self.data)

    def test_changed_tree(self):
        self.data["queue_checkout"]["tree"] = "f" * 40
        self.assertRaises(ValueError, mq.replay, self.data)

    def test_missing_group(self):
        self.data["attempts"].pop()
        self.assertRaises(ValueError, mq.replay, self.data)

    def test_missing_shard(self):
        self.group["jobs"].pop()
        self.assertRaises(ValueError, mq.replay, self.data)

    def test_bad_carry(self):
        self.retry["jobs"][0]["completed_at"] = "2026-12-25T19:21:02Z"
        self.assertRaises(ValueError, mq.replay, self.data)

    def test_carried_pr_window_cannot_pass_in_queue(self):
        self.group["jobs"][0]["started_at"] = self.first["jobs"][0]["started_at"]
        self.assertRaises(ValueError, mq.replay, self.data)

    def test_green_job_with_skipped_step(self):
        self.group["jobs"][0][mq.STEP] = "skipped"
        self.assertEqual(mq.replay(self.data)["Linux"]["passes"], 1)

    def test_failed_job_after_test_pass(self):
        self.group["jobs"][0]["conclusion"] = "failure"
        self.assertEqual(mq.replay(self.data)["Linux"]["passes"], 1)


if __name__ == "__main__":
    unittest.main()
