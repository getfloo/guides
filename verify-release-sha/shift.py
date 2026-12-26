"""Rehearse a scanner team's release policy using disposable local Git refs."""
import subprocess
import tempfile
import unittest
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path


@dataclass(frozen=True)
class Signoff:
    # The supervisor approved this deploy for one explicit handover interval.
    sha: str
    dev_id: str
    opens: datetime
    closes: datetime


def hold_reason(approval, now, candidate, tag_exists):
    if not approval or not approval.dev_id or not approval.sha:
        return "missing approval"
    if not approval.opens <= now < approval.closes:
        return "outside handover"
    if tag_exists:
        return "tag in use"
    if candidate != (approval.sha, approval.dev_id):
        return "retest"
    return None


class ShiftTest(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ["git", *args], cwd=self.root, text=True,
            env={"HOME": str(self.root), "GIT_CONFIG_NOSYSTEM": "1",
                 "GIT_AUTHOR_NAME": "Scanner", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                 "GIT_COMMITTER_NAME": "Scanner", "GIT_COMMITTER_EMAIL": "test@example.invalid"},
        ).strip()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("commit", "-q", "--allow-empty", "-m", "tested scanner A")
        self.a = self.git("rev-parse", "HEAD")
        self.git("commit", "-q", "--allow-empty", "-m", "later change B")
        self.b = self.git("rev-parse", "HEAD")
        self.open = datetime(2026, 1, 2, 6, tzinfo=UTC)
        self.approved = Signoff(self.a, "dev-7", self.open, self.open + timedelta(minutes=15))
        self.tested = (self.a, "dev-7")

    def test_handover(self):
        self.assertEqual(hold_reason(None, self.open, self.tested, False), "missing approval")
        for t in (self.open - timedelta(seconds=1), self.approved.closes):
            self.assertEqual(hold_reason(self.approved, t, self.tested, False), "outside handover")

    def test_target_the_tested_commit(self):
        self.assertIsNone(hold_reason(self.approved, self.open, self.tested, False))
        self.git("tag", "handover", self.approved.sha)
        self.assertEqual(self.git("rev-parse", "refs/tags/handover"), self.a)
        self.assertNotEqual(self.git("rev-parse", "main"), self.a)
        self.assertEqual(hold_reason(self.approved, self.open, self.tested,
                                     bool(self.git("tag", "--list", "handover"))), "tag in use")

    def test_changed_candidate(self):
        for candidate in ((self.b, "dev-8"), (self.a, "dev-9"), None):
            self.assertEqual(hold_reason(self.approved, self.open, candidate, False), "retest")


if __name__ == "__main__":
    unittest.main(verbosity=2)
