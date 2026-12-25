"""Run with Python 3 and Git. No Actions runs or remote repositories."""
import itertools
import subprocess
import tempfile
import unittest
from pathlib import Path

from check import DRAFT, READY, replay
from select_ci import classify, gate


class Selection(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args]).decode().strip()

    def commit(self, files):
        for name, value in files.items():
            path = self.repo / name
            path.parent.mkdir(exist_ok=True, parents=True)
            if value is None:
                path.unlink()
            else:
                path.write_text(value)
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture", "--allow-empty")
        return self.git("rev-parse", "HEAD")

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)
        self.git("init", "-q", "--object-format=sha1")
        self.git("config", "user.name", "Local fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", "/dev/null")
        self.base = self.commit({"docs/faq.md": "A", "packages/shared.py": "v1"})

    def test_exact_shas_not_checkout_or_branch(self):
        head = self.commit({"docs/faq.md": "B"})
        newer = self.commit({"packages/shared.py": "v2"})
        self.assertEqual(classify("pull_request", self.base, head, self.repo), "docs")
        self.assertEqual(classify("pull_request", self.base, newer, self.repo), "full")
        self.assertEqual(classify("merge_group", self.base, head, self.repo), "full")

    def test_missing_or_unsuitable_history(self):
        head = self.commit({})
        for base in ["", "HEAD", "a" * 40, self.base[:8], head, self.base]:
            self.assertEqual(classify("pull_request", base, head, self.repo), "full")
        edited = self.commit({"docs/faq.md": "B"})
        self.assertEqual(classify("pull_request", edited, self.base, self.repo), "full")

    def test_rename_between_allowed_names_and_newline(self):
        renamed = self.commit({"docs/faq.md": None, "docs/glossary.md": "A"})
        self.assertEqual(classify("pull_request", self.base, renamed, self.repo), "full")
        odd = self.commit({"docs/faq.md\n": "B", "docs/glossary.md": "C"})
        self.assertEqual(classify("pull_request", renamed, odd, self.repo), "full")

    def test_symlink_in_place_of_prose(self):
        path = self.repo / "docs/faq.md"
        path.unlink()
        path.symlink_to("../packages/shared.py")
        head = self.commit({})
        self.assertEqual(classify("pull_request", self.base, head, self.repo), "full")

    def test_only_three_gate_combinations_pass(self):
        results = ["success", "failure", "skipped", "cancelled", ""]
        events = ["pull_request", "merge_group", "push"]
        cases = itertools.product(events, results, ["docs", "full", "", "unknown"], results)
        self.assertEqual({c for c in cases if gate(*c)}, {
            ("pull_request", "success", "docs", "skipped"),
            ("pull_request", "success", "full", "success"),
            ("merge_group", "success", "full", "success"),
        })

    def test_two_extra_short_jobs_can_cost_more(self):
        # Only old revision a qualifies. Both latest heads still need all checks.
        docs = self.commit({"docs/faq.md": "B"})
        self.assertEqual(classify("pull_request", self.base, docs, self.repo), "docs")
        self.assertTrue(gate("pull_request", "success", "docs", "skipped"))
        rows = DRAFT + READY
        kept = [row for row in rows if row[1] != "a"]
        passed, minutes, seconds = replay(kept)
        self.assertEqual(replay(rows), (passed, 10, 249))
        self.assertEqual(passed, {17, 18})
        # Five classifier jobs, four gates. The cancelled run's gate never starts.
        overhead = [3] * 5 + [3] * 4
        minutes += sum((s + 59) // 60 for s in overhead)
        seconds += sum(overhead)
        self.assertEqual((minutes, seconds), (17, 220))
        print("2/2 final heads passed. 249 -> 220 seconds, 10 -> 17 rounded minutes.")


if __name__ == "__main__":
    unittest.main()
