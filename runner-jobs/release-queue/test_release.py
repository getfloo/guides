from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from receipts import confirm, example, open_db, register, release_record, unresolved
from replay import arrivals


class Queue(unittest.TestCase):
    def test_default_replaces_pending(self):
        self.assertEqual(arrivals(["B", "C"], cancel_in_progress=False),
                         dict(running="A", pending=["C"], cancelled=["B"]))

    def test_max_keeps_wait_order(self):
        for order in (["B", "C"], ["C", "B"]):
            self.assertEqual(arrivals(order, "max"), dict(running="A", pending=order, cancelled=[]))

    def test_active_request_is_outside_limit(self):
        waiting = list(range(1, 103))
        result = arrivals(waiting, "max")
        self.assertEqual(result["pending"], waiting[:100])
        self.assertEqual(result["cancelled"], [101, 102])

    def test_incompatible_options(self):
        with self.assertRaisesRegex(ValueError, "conflicts"):
            arrivals(["B"], "max", cancel_in_progress=True)

    def test_duplicate_request(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            arrivals(["B", "B"])


class Evidence(unittest.TestCase):
    def setUp(self):
        self.db = open_db(":memory:")
        self.addCleanup(self.db.close)
        self.sha = "a"*40
        for request in ("A", "B"):
            register(self.db, request, self.sha, "dev-" + request)

    def record(self, request="A", **changes):
        args = dict(run=101, attempt=1, release=release_record(request, self.sha),
                    observed_sha=self.sha, live_deploy="prod-" + request, protected_build=True)
        return confirm(self.db, request, **(args | changes))

    def test_reopen_and_duplicate_delivery(self):
        with TemporaryDirectory() as tmp:
            result = example(Path(tmp) / "saved.db")
        self.assertEqual(result["after_reopen"], ["B", "C"])
        self.assertEqual(result["repeat_C"], "already recorded")
        self.assertEqual(result["receipts"], 3)
        self.assertEqual(result["remaining"], [])

    def test_request_is_immutable(self):
        register(self.db, "A", self.sha, "dev-A")
        with self.assertRaises(ValueError):
            register(self.db, "A", self.sha, "changed")
        self.assertEqual(unresolved(self.db), ["A", "B"])

    def test_hold_later_request(self):
        with self.assertRaisesRegex(ValueError, "earlier"):
            self.record("B")
        self.assertEqual(unresolved(self.db), ["A", "B"])

    def test_same_sha_different_build(self):
        with self.assertRaisesRegex(ValueError, "unmatched"):
            self.record(release=dict(release_record("A", self.sha), source_deploy_id="dev-B"))

    def test_wrong_running_revision_or_deployment(self):
        for changes in (dict(observed_sha="b"*40), dict(live_deploy="prod-B"),
                        dict(release=release_record("A", "b"*40))):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.record(**changes)
        self.assertEqual(unresolved(self.db), ["A", "B"])

    def test_no_authority_from_pr_artifact(self):
        for value in (False, "true", None):
            with self.assertRaisesRegex(ValueError, "reviewed"):
                self.record(protected_build=value)

    def test_cannot_count_same_deploy_or_attempt_twice(self):
        self.record()
        with self.assertRaises(sqlite3.IntegrityError):
            self.record("B")
        with self.assertRaises(sqlite3.IntegrityError):
            self.record("B", attempt=2, live_deploy="prod-A",
                        release=dict(release_record("B", self.sha), deploy_id="prod-A"))
        self.assertEqual(unresolved(self.db), ["B"])
        self.assertEqual(self.record("B", attempt=2), "recorded")

    def test_conflicting_confirmation(self):
        self.record()
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.record(run=202)

    def test_unknown_request(self):
        with self.assertRaisesRegex(ValueError, "unmatched"):
            self.record("D")


if __name__ == "__main__":
    unittest.main()
