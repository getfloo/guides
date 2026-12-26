"""Synthetic checkout requests against two code paths and one local receipt table."""
from collections import Counter
import sqlite3
import unittest


class Trial:
    def __init__(self):
        self.enabled = True
        self.attempts = Counter()
        self.errors = Counter()

    def route(self, number):
        # Fixed assignment for a repeatable example. No hosted traffic switch.
        return "trial" if self.enabled and number % 20 == 0 else "stable"

    def record(self, revision, status):
        self.attempts[revision] += 1
        if 500 <= status < 600:
            self.errors[revision] += 1

    def rate(self, revision=None):
        total = self.attempts[revision] if revision else self.attempts.total()
        errors = self.errors[revision] if revision else self.errors.total()
        return errors / total if total else None

    def evaluate(self):
        # Synthetic threshold, deliberately tiny sample for the exercise.
        if self.attempts["trial"] < 5:
            return "insufficient data"
        if self.rate("trial") > 0.10:
            self.enabled = False
        return "continue" if self.enabled else "stop"


def checkout(db, revision, key, item):
    with db:
        db.execute("INSERT INTO receipts VALUES (?, ?) ON CONFLICT(request) DO NOTHING",
                   (key, item))
        receipt, saved = db.execute("SELECT rowid, item FROM receipts WHERE request=?",
                                    (key,)).fetchone()
        if item != saved:
            return 409, None
    # Two synthetic faults happen after commit but before returning the receipt.
    if revision == "trial" and key in (20, 80):
        return 500, None
    return 200, receipt


class Checkout(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE receipts(request INTEGER UNIQUE, item TEXT)")
        self.trial = Trial()

    def exercise(self):
        for number in range(1, 101):
            revision = self.trial.route(number)
            status, _ = checkout(self.db, revision, number, "fixture")
            self.trial.record(revision, status)
        self.assertEqual(self.trial.evaluate(), "stop")

    def test_blended_rate_hides_trial_errors(self):
        self.exercise()
        self.assertEqual(self.trial.attempts, {"stable": 95, "trial": 5})
        self.assertEqual(self.trial.rate(), 0.02)
        self.assertEqual(self.trial.rate("stable"), 0)
        self.assertEqual(self.trial.rate("trial"), 0.40)

    def test_sparse_traffic_is_inconclusive(self):
        self.assertIsNone(self.trial.rate("trial"))
        for _ in range(4):
            self.trial.record("trial", 500)
        self.assertEqual(self.trial.evaluate(), "insufficient data")

    def test_retry_after_switch(self):
        self.exercise()
        stable = self.trial.route(120)
        self.assertEqual(stable, "stable")
        for key in (20, 80):
            prior = self.db.execute("SELECT rowid FROM receipts WHERE request=?", (key,)).fetchone()
            self.assertEqual(checkout(self.db, stable, key, "fixture"), (200, prior[0]))
        self.assertEqual(self.db.execute("SELECT count(*) FROM receipts").fetchone()[0], 100)

    def test_changed_retry_is_rejected(self):
        self.exercise()
        self.assertEqual(checkout(self.db, self.trial.route(120), 20, "other"), (409, None))
        self.assertEqual(checkout(self.db, "stable", 20, "fixture")[0], 200)

    def test_in_flight_route_survives_switch(self):
        held = self.trial.route(120)
        self.exercise()
        self.assertEqual(self.trial.route(140), "stable")
        self.assertEqual(held, "trial")
        self.assertEqual(checkout(self.db, held, 120, "fixture")[0], 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
