import csv
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest
from decimal import Decimal

from compare import compare

HERE = Path(__file__).resolve().parent


class Costs(unittest.TestCase):
    def setUp(self):
        with (HERE / "sample.csv").open(newline="") as fp:
            self.rows = list(csv.DictReader(fp))

    def test_cache_mix_changes_result(self):
        data = compare(self.rows)
        a, b = data["A"], data["B"]
        self.assertEqual(a["exact_hit_rate"], Decimal("0.2"))
        self.assertEqual(b["exact_hit_rate"], Decimal("0.8"))
        for key in ("exact", "miss"):
            self.assertLess(a["by_restore"][key]["mean_run_s"], b["by_restore"][key]["mean_run_s"])
        self.assertEqual(a["cost_per_pass_usd"], Decimal("0.105"))
        self.assertEqual(b["cost_per_pass_usd"], Decimal("0.07"))
        self.assertEqual(b["mean_queue_plus_run_s"], Decimal("59"))

    def test_unobserved_and_cancelled(self):
        self.rows[0].update(cache="unknown", outcome="cancel")
        data = compare(self.rows)["A"]
        self.assertEqual(data["known_restores"], 4)
        self.assertEqual(data["exact_hit_rate"], Decimal("0.25"))
        self.assertEqual(data["cost_per_pass_usd"], Decimal("0.14"))
        self.assertIsNone(data["by_restore"]["unknown"]["cost_per_pass_usd"])

    def test_partial_is_not_exact(self):
        self.rows[2]["cache"] = "partial"
        self.assertEqual(compare(self.rows)["A"]["exact_hit_rate"], 0)

    def test_zero_measured_restores(self):
        self.assertIsNone(compare([dict(r, cache="unknown") for r in self.rows])["A"]["exact_hit_rate"])

    def test_missing_or_invalid_cost(self):
        for value in ("", "-1", "NaN", "Infinity"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.rows[0]["cost_usd"] = value
                compare(self.rows)

    def test_missing_or_duplicate_pair(self):
        for rows in (self.rows[:-1], self.rows + self.rows[:1], []):
            with self.assertRaises(ValueError):
                compare(rows)


class Workflow(unittest.TestCase):
    def test_status_script(self):
        src = (HERE / "compare.yml").read_text()
        script = textwrap.dedent(src.split("run: |\n", 1)[1].split("          node --version", 1)[0])
        cases = [
            ("true", "k", "k", "exact"), ("true", "k", "k2", "partial"),
            ("false", "k", "", "miss"), ("", "", "", "unknown"),
            ("false", "k", "k", "unknown"), ("true", "", "", "unknown"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for hit, key, matched, expected in cases:
                out = subprocess.check_output(
                    ["bash", "-e", "-c", script], text=True, timeout=5, cwd=tmp,
                    env=dict(PATH=os.defpath, HOME=tmp, GITHUB_SHA="abc", HIT=hit,
                             PRIMARY=key, MATCHED=matched),
                )
                self.assertEqual(out.strip(), f"sha=abc cache={expected}")

    def test_private_comparison_has_no_cache_bypass(self):
        src = (HERE / "compare.yml").read_text()
        for required in ("on: workflow_dispatch", "github.event.repository.private",
                         "github.event.repository.default_branch", "contents: read",
                         "fail-fast: false", "persist-credentials: false",
                         "runner: [ubuntu-24.04, floo-2vcpu-ubuntu-2404]",
                         "ref: ${{ github.sha }}", "cache: npm",
                         "cache-dependency-path: package-lock.json"):
            self.assertIn(required, src)
        self.assertTrue(src.endswith("      - run: npm ci\n      - run: npm test\n"))


if __name__ == "__main__":
    unittest.main()
