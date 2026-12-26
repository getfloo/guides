from collections import Counter
import json
from pathlib import Path
import unittest

from audit import inspect, replay


class LogTests(unittest.TestCase):
    def test_only_an_unmarked_row_reaches_report_review(self):
        self.assertEqual(inspect(["> Task :app:test"], [":app:test"]),
                         {":app:test": "CHECK-REPORT"})

    def test_multiple_modules(self):
        rows = ["> Task :core:test FROM-CACHE", "> Task :api:test NO-SOURCE",
                "> Task :core:integrationTest"]
        self.assertEqual(inspect(rows, [":core:test", ":api:test", ":app:test"]),
                         {":core:test": "FROM-CACHE", ":api:test": "NO-SOURCE",
                          ":app:test": "MISSING"})

    def test_non_execution_or_failure(self):
        for tag in ("UP-TO-DATE", "SKIPPED", "FAILED"):
            self.assertEqual(inspect(["> Task :test " + tag], [":test"])[":test"], tag)

    def test_unfamiliar_or_repeated_output(self):
        row = "> Task :test"
        self.assertEqual(inspect([row + " OTHER"], [":test"])[":test"], "UNKNOWN")
        self.assertEqual(inspect([row, row + " FAILED"], [":test"])[":test"], "AMBIGUOUS")

    def test_no_implicit_scope(self):
        for tasks in ([], ["test"]):
            self.assertRaises(ValueError, inspect, [], tasks)


class SampleTests(unittest.TestCase):
    def setUp(self):
        self.jobs = json.loads(Path(__file__).with_name("linux.json").read_text())

    def test_four_builds(self):
        self.assertEqual(replay(self.jobs),
                         (454, Counter({"FROM-CACHE": 20, "NO-SOURCE": 72})))

    def test_duplicate_job(self):
        self.jobs[-1] = self.jobs[0]
        self.assertRaises(ValueError, replay, self.jobs)

    def test_failed_job(self):
        self.jobs[2]["conclusion"] = "failure"
        self.assertRaises(ValueError, replay, self.jobs)

    def test_module_disappeared(self):
        self.jobs[1]["tasks"].pop(":jupiter-tests:test")
        self.assertRaises(ValueError, replay, self.jobs)

    def test_changed_execution(self):
        self.jobs[1]["tasks"][":jupiter-tests:test"] = ""
        self.assertRaises(ValueError, replay, self.jobs)


if __name__ == "__main__":
    unittest.main()
