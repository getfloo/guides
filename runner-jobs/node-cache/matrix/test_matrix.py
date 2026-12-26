import json
from itertools import permutations
from pathlib import Path
import subprocess
import sys
import unittest

import matrix


class MatrixTest(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads(matrix.SOURCE.read_text())
        self.work = {20: 64, 22: 55, 24: 48, 26: 60}

    def test_public_snapshot(self):
        self.assertEqual(matrix.measure(self.rows[::-1]), (self.work, 71, 62, 131, 247603048))

    def test_all_four_versions_required(self):
        for rows in [self.rows[:3], self.rows[:3] + self.rows[:1]]:
            with self.assertRaises(ValueError):
                matrix.measure(rows)

    def test_different_proof(self):
        for k, v in [("run_attempt", 2), ("head_sha", "a"*40), ("labels", ["windows-latest"]),
                     ("conclusion", "cancelled"), ("created_at", "2026-12-23T12:59:02Z")]:
            with self.subTest(k=k), self.assertRaises(ValueError):
                matrix.measure([dict(self.rows[0], **{k: v}), *self.rows[1:]])

    def test_cache_mismatch(self):
        row = self.rows[0]
        for k, v in [("primary_hit", False), ("key", "other"), ("bytes", 0)]:
            with self.subTest(k=k), self.assertRaises(ValueError):
                matrix.measure([dict(row, cache=dict(row["cache"], **{k: v})), *self.rows[1:]])

    def test_required_step(self):
        steps = self.rows[0]["steps"]
        for changes in [{"conclusion": "skipped"}, {"name": "Lint"},
                        {"started_at": steps[0]["started_at"]}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                matrix.measure([dict(self.rows[0], steps=[steps[0], dict(steps[1], **changes)]),
                                *self.rows[1:]])

    def test_split_and_coverage(self):
        for n, expected in enumerate([227, 115, 103, 64], 1):
            duration, groups = matrix.best_split(self.work, n)
            self.assertEqual(duration, expected)
            self.assertEqual(sorted(sum(groups, [])), sorted(self.work))

    def test_order_matters(self):
        times = [matrix.two_slot_finish(self.work, order) for order in permutations(self.work)]
        self.assertEqual((min(times), max(times)), (115, 124))
        self.assertEqual(matrix.two_slot_finish(self.work, [26, 22, 24, 20]), 124)
        with self.assertRaises(ValueError):
            matrix.two_slot_finish(self.work, [20, 20, 24, 26])

    def test_deadline_and_price(self):
        cmd = [sys.executable, "-B", Path(matrix.__file__), "--deadline"]
        out = subprocess.check_output(cmd + ["131"], text=True)
        self.assertIn("test-only slack: +0s", out)
        self.assertIn("0.026483 credits per matrix, 0.006621 per passing job", out)
        self.assertNotEqual(subprocess.run(cmd + ["0"], capture_output=True).returncode, 0)
