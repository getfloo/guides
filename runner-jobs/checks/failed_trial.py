"""Revert a failed label-only trial in an isolated Git repository. No workflow runs."""
from dataclasses import replace
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from handback import Receipt

ORIGINAL = "ubuntu-latest"
CANDIDATE = "floo-2vcpu-ubuntu-2404"
FILE = ".github/workflows/test.yml"
WORKFLOW = """name: private checks
on: push
permissions:
  contents: read
jobs:
  tests:
    runs-on: ubuntu-latest
    steps:
      - run: python3 --version
  lint:
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    steps:
      - run: git --version
"""


def switch(text, old, new):
    line = f"    runs-on: {old}\n"
    if text.count(line) != 1:
        raise ValueError("expected one literal label in this fixture")
    return text.replace(line, f"    runs-on: {new}\n")


def verify(before, trial, back, expected_trial, expected_back):
    # Synthetic log evidence. Only the Git commits and file changes are real.
    rows = before, trial, back
    if len({row.run for row in rows}) != 3 or len({row.commit for row in rows}) != 3:
        raise ValueError("need three distinct runs and commits")
    if any(type(n) is not int or n <= 0 for row in rows for n in (row.run, row.attempt)):
        raise ValueError("missing run or attempt")
    if before != Receipt(before.commit, before.run, ORIGINAL, attempt=before.attempt):
        raise ValueError("unexpected baseline")
    if trial != replace(before, commit=expected_trial, run=trial.run, attempt=trial.attempt,
                        test_host=CANDIDATE, checks=("tests:failure", "lint:success"), payload="missing"):
        raise ValueError("wrong failed trial or changed sibling or permissions")
    if back != replace(before, commit=expected_back, run=back.run, attempt=back.attempt):
        raise ValueError("verify rollback revision, assignments, permissions, output and checks")
    return "rollback passed, trial failed"


class FailedTrial(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / FILE
        self.git("init", "-q", "--template=")
        self.file.parent.mkdir(parents=True)
        self.before = self.save(WORKFLOW)
        self.moved = switch(WORKFLOW, ORIGINAL, CANDIDATE)
        self.trial = self.save(self.moved)

    def git(self, *args):
        # Drop inherited Git overrides. Never address the user's repository.
        result = subprocess.run(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args],
            cwd=self.root, env={"PATH": os.environ["PATH"], "HOME": str(self.root),
                               "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull},
            capture_output=True, text=True, timeout=10, check=True)
        return result.stdout.strip()

    def save(self, body):
        self.file.write_text(body, encoding="utf-8")
        self.git("add", "--", FILE)
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def test_revert_preserves_new_sibling_timeout(self):
        later = self.moved.replace("timeout-minutes: 5", "timeout-minutes: 7")
        self.save(later)
        self.git("revert", "--no-edit", self.trial)
        self.assertEqual(self.file.read_text(), switch(later, CANDIDATE, ORIGINAL))
        self.assertEqual(self.git("status", "--porcelain"), "")
        rollback = self.git("rev-parse", "HEAD")
        before = Receipt(self.before, 40, ORIGINAL)
        failed = Receipt(self.trial, 41, CANDIDATE, checks=("tests:failure", "lint:success"),
                         payload="missing")
        back = Receipt(rollback, 42, ORIGINAL)
        self.assertEqual(verify(before, failed, back, self.trial, rollback),
                         "rollback passed, trial failed")
        for wrong in [replace(failed, attempt=2), replace(back, run=41),
                      replace(back, commit=self.trial), replace(back, test_host="ubuntu-24.04"),
                      replace(back, token=("contents:write",)), replace(back, payload="missing"),
                      replace(back, checks=("tests:skipped", "lint:success"))]:
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                verify(before, failed, wrong, self.trial, rollback)
        with self.assertRaises(ValueError):
            verify(before, replace(failed, checks=before.checks), back, self.trial, rollback)

    def test_same_line_change_stops_for_review(self):
        self.save(switch(self.moved, CANDIDATE, "ubuntu-22.04"))
        with self.assertRaises(subprocess.CalledProcessError):
            self.git("revert", "--no-edit", self.trial)
        self.assertEqual(self.git("diff", "--name-only", "--diff-filter=U"), FILE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
