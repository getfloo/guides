"""Offline regression checks. Run from this directory with Python 3.10+."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from decimal import Decimal

from report import report

HERE = Path(__file__).resolve().parent
LABELS = ["floo-2vcpu-4gib-ubuntu-2404", "floo-main-2vcpu-4gib-ubuntu-2404"]


class Snapshot(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE / "sample.json").read_text(), parse_float=Decimal)

    def test_jobs_are_not_the_period(self):
        output = report(self.data)
        self.assertEqual(output["org_period"]["cost_usd"], Decimal("0.014"))
        by_repo = output["recent_by_repo"]
        self.assertEqual(by_repo["example/web"]["completed_usd"], Decimal("0.015"))
        self.assertEqual(by_repo["example/web"]["provisional"], 1)
        self.assertEqual(by_repo["example/api"]["completed_usd"], Decimal("0.012"))
        self.assertEqual(by_repo["example/api"]["unpriced"], 1)

    def test_timestamps(self):
        queued, running, finished, failed = report(self.data)["recent_jobs"]
        self.assertIsNone(queued["queue_s"])
        self.assertIsNone(running["run_s"])
        self.assertEqual((finished["queue_s"], finished["run_s"]), (5, 35))
        self.assertEqual(failed["status"], "failure")

    def test_cancelled_before_start_and_free(self):
        self.data["jobs"][0].update(status="cancelled", completed_at="2026-12-10T10:04:00Z")
        self.data["jobs"][2].update(cost_usd=0)
        rows = report(self.data)["recent_jobs"]
        self.assertEqual(rows[0]["bucket"], "unpriced")
        self.assertEqual(rows[2]["bucket"], "completed")

    def test_repeated_id(self):
        self.data["jobs"].append(self.data["jobs"][0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            report(self.data)

    def test_unordered_time(self):
        self.data["jobs"][1]["started_at"] = "2026-12-10T10:01:59Z"
        with self.assertRaisesRegex(ValueError, "timestamps"):
            report(self.data)

    def test_truncation_risk(self):
        self.data["jobs"] = [dict(self.data["jobs"][0], job_id=i) for i in range(50)]
        self.assertTrue(report(self.data)["at_50_row_limit"])


class Probe(unittest.TestCase):
    def test_manual_only(self):
        workflow = (HERE / "trial.yml").read_text()
        for line in ["on: workflow_dispatch", "permissions: {}", "fail-fast: false",
                     "github.event.repository.private", "github.event.repository.default_branch",
                     "runner: [" + ", ".join(LABELS) + "]", "runs-on: ${{ matrix.runner }}",
                     "probe-v1-${{ github.run_id }}-${{ matrix.runner }}"]:
            self.assertIn(line, workflow)
        self.assertEqual(len(re.findall(r"uses: actions/cache@[a-f0-9]{40}", workflow)), 1)

    def test_marker_replay(self):
        workflow = (HERE / "trial.yml").read_text()
        program = textwrap.dedent(workflow.split("python3 - <<'PY'\n")[1].split("\n          PY")[0])
        for label in LABELS:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as folder:
                def run(hit, sha):
                    return subprocess.run(
                        [sys.executable, "-I", "-c", program], cwd=folder,
                        env={"LABEL": label, "GITHUB_SHA": sha, "HIT": hit,
                             "PATH": os.defpath, "HOME": folder},
                        text=True, capture_output=True, timeout=10,
                    )

                for hit in ("", "true"):
                    result = run(hit, "a" * 40)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("rows=2 units=10", result.stdout)
                    self.assertIn(f"exact_hit={hit == 'true'}", result.stdout)
                wrong = run("true", "b" * 40)
                self.assertNotEqual(wrong.returncode, 0)
                self.assertIn("wrong cached result", wrong.stderr)


if __name__ == "__main__":
    unittest.main()
