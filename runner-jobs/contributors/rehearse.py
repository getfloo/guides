"""Replay the shell blocks from this trusted example in temporary directories."""

import os
from pathlib import Path
import re
import subprocess
import tempfile
import textwrap
import unittest

HERE = Path(__file__).resolve().parent


def blocks(filename):
    # Only the literal multiline steps in these two pinned templates.
    text = (HERE / filename).read_text(encoding="utf-8")
    return [textwrap.dedent(body) for body in
            re.findall(r"^        run: \|\n((?:          .+\n)+)", text, re.M)]


WRITE, CHECK = blocks("carryover.yml")
DIFF, = blocks("fork.yml")


class Rehearsal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.one = self.root / "first"
        self.two = self.root / "second"
        self.one.mkdir()
        self.two.mkdir()
        self.env = dict(PATH=os.environ["PATH"], HOME=str(self.one), GITHUB_RUN_ID="101",
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="test@example.invalid",
                        GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="test@example.invalid")

    def shell(self, body, home, code, message):
        proc = subprocess.run(["bash", "--noprofile", "--norc", "-c", body],
                              cwd=self.root, env=self.env | {"HOME": str(home)},
                              capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, code, proc.stderr)
        self.assertIn(message, proc.stdout + proc.stderr)

    def test_separate_homes(self):
        self.shell(WRITE, self.one, 0, "marker created")
        self.shell(CHECK, self.two, 0, "marker absent")

    def test_shared_home(self):
        self.shell(WRITE, self.one, 0, "marker created")
        self.shell(CHECK, self.one, 1, "marker carried over")

    def test_dangling_link(self):
        (self.two / ".job-check-101").symlink_to("missing")
        self.shell(CHECK, self.two, 1, "marker carried over")

    def test_missing_home(self):
        self.shell(CHECK, self.root / "missing", 1, "")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, env=self.env,
                       check=True, capture_output=True, timeout=10)

    def make_merge(self, line):
        self.git("init", "-q", "-b", "main", "--template=")
        self.git("commit", "--allow-empty", "-qm", "base")
        self.git("checkout", "-qb", "topic")
        (self.root / "sample.txt").write_text(line, encoding="utf-8")
        self.git("add", "sample.txt")
        self.git("commit", "-qm", "proposal")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "proposed merge", "topic")

    def test_clean_merge(self):
        self.make_merge("one\n")
        self.shell(DIFF, self.one, 0, "whitespace check passed")

    def test_trailing_space(self):
        self.make_merge("one \n")
        self.shell(DIFF, self.one, 1, "Whitespace check failed")

    def test_no_merge(self):
        self.make_merge("one\n")
        self.git("checkout", "-q", "topic")
        self.shell(DIFF, self.one, 128, "")


if __name__ == "__main__":
    unittest.main()
