"""Synthetic payroll review with a separate decision at the point of delivery."""
import os
import sqlite3
import unittest
from unittest.mock import Mock, patch


def seed():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE shift(employee TEXT PRIMARY KEY, minutes INTEGER, hourly_cents INTEGER);
        INSERT INTO shift VALUES ('demo-7', 450, 2000);
        CREATE TABLE pending(kind TEXT PRIMARY KEY, origin TEXT, target TEXT);
        INSERT INTO pending VALUES ('payment','prod','live'), ('email','prod','live');
        CREATE TABLE audit(trigger_name TEXT, kind TEXT, outcome TEXT);
    """)
    return db


def review(db):
    minutes, cents = db.execute("SELECT minutes, hourly_cents FROM shift").fetchone()
    return minutes * cents // 60  # Synthetic fixture, no payroll rules.


def deliver(kind, provider):
    # Neither a request nor a queued record can select the environment or target.
    if os.environ.get("FLOO_ENV") != "prod":
        return "skipped"
    if os.environ.get(kind.upper() + "_TARGET") != "live":
        return "skipped"
    provider(kind).send()  # In-memory spy. Resolve credentials only after both checks.
    return "simulated"


def run_job(db, trigger, provider):
    with db:
        for (kind,) in db.execute("SELECT kind FROM pending ORDER BY kind").fetchall():
            outcome = deliver(kind, provider)
            db.execute("INSERT INTO audit VALUES (?,?,?)", (trigger, kind, outcome))
            if outcome == "simulated":
                db.execute("DELETE FROM pending WHERE kind=?", (kind,))


class Payroll(unittest.TestCase):
    def setUp(self):
        self.db = seed()
        self.addCleanup(self.db.close)
        self.provider = Mock()

    def run_in(self, env, trigger, payment="live", email="live"):
        config = {"PAYMENT_TARGET": payment, "EMAIL_TARGET": email}
        if env is not None:
            config["FLOO_ENV"] = env
        with patch.dict(os.environ, config, clear=True):
            run_job(self.db, trigger, self.provider)

    def test_review_changes_without_delivery(self):
        self.assertEqual(review(self.db), 15000)
        self.run_in("preview", "startup")
        self.db.execute("UPDATE shift SET minutes=480")
        self.assertEqual(review(self.db), 16000)
        for trigger in ("schedule", "manual retry"):
            self.run_in("preview", trigger)
        self.provider.assert_not_called()
        self.assertEqual(self.db.execute("SELECT count(*) FROM pending").fetchone(), (2,))
        self.assertEqual(self.db.execute("SELECT * FROM audit ORDER BY rowid").fetchall(),
                         [(trigger, kind, "skipped")
                          for trigger in ("startup", "schedule", "manual retry")
                          for kind in ("email", "payment")])

    def test_unrecognized_runtime_stays_closed(self):
        for env in ("dev", None, "preview-42", "unknown"):
            self.run_in(env, "schedule")
        self.provider.assert_not_called()

    def test_independent_targets(self):
        self.run_in("prod", "schedule", payment="fake", email="fake")
        self.provider.assert_not_called()
        self.run_in("prod", "schedule", payment="fake")
        self.provider.assert_called_once_with("email")
        self.assertEqual(self.db.execute("SELECT kind FROM pending").fetchall(), [("payment",)])
        self.run_in("prod", "manual retry", email="fake")
        self.provider.assert_called_with("payment")
        self.assertEqual(self.provider.return_value.send.call_count, 2)
        self.assertEqual(self.db.execute("SELECT * FROM pending").fetchall(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
