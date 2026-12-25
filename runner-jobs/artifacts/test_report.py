import json
import tempfile
import unittest
from pathlib import Path

from report import RECEIVED, STAGED, fixture, number, rehearse, stage, verify


class Report(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(GITHUB_SHA="a"*40, GITHUB_RUN_ID="41", GITHUB_RUN_ATTEMPT="2", REPORT_ID="701")

    def test_two_workspaces(self):
        self.assertEqual(rehearse(), 3)

    def test_project_counts_only(self):
        staged = fixture(self.root, self.env)
        self.assertEqual(staged, self.root / STAGED)
        self.assertEqual(set(json.loads(staged.read_text())), {"passed","failed","sha","run","attempt"})

    def test_missing_source(self):
        with self.assertRaises(FileNotFoundError):
            stage(self.root, self.root/"absent", self.env)
        self.assertFalse((self.root/STAGED).exists())

    def test_failed_summary_stops_before_upload(self):
        source = self.root / "failed.json"
        source.write_text('{"passed": 3, "failed": 1}')
        with self.assertRaises(ValueError):
            stage(self.root, source, self.env)
        self.assertFalse((self.root/STAGED).exists())

    def test_reject_old_output_directory(self):
        (self.root/STAGED.parent).mkdir()
        with self.assertRaises(FileExistsError):
            fixture(self.root, self.env)

    def test_bad_selector(self):
        for value in ("", " ", "1,2", "13files", "-1", "0", "2.5", "9007199254740993", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                number(value)

    def test_missing_report(self):
        with self.assertRaises(ValueError):
            verify(self.root, self.env)

    def test_stale_or_failed(self):
        original = json.loads(fixture(self.root, self.env).read_text())
        target = self.root / RECEIVED
        target.parent.mkdir()
        for change in ({"run":"42"}, {"attempt":"1"}, {"sha":"b"*40}, {"extra":1},
                       {"passed":0}, {"failed":1}, {"failed":False}, {"passed":True}):
            target.write_text(json.dumps(original | change))
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify(self.root, self.env)


if __name__ == "__main__":
    unittest.main()
