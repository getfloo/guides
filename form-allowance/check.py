"""One form, one period, fake integer cost units. No SDK or network."""
import hashlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest


FORM = 100
PERSON = 80
# Fictional rates for a text-only call with a fixed output bound. Input includes
# the entire prompt. The server must enforce both bounds on the actual call.
MAX_INPUT = 20
MAX_OUTPUT = 20


def admit(path, actor, submission, text, input_tokens):
    """Only 'send' authorizes a single dispatch after commit. No automatic retries."""
    if type(input_tokens) is not int or not 1 <= input_tokens <= MAX_INPUT:
        return "unbounded"
    bound = input_tokens + 2 * MAX_OUTPUT
    fingerprint = hashlib.sha256(text.encode()).hexdigest()
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT fingerprint FROM calls WHERE actor=? AND submission=?",
                         (actor, submission)).fetchone()
        if old:
            return "replay" if old == (fingerprint,) else "conflict"
        total, personal = db.execute("""
            SELECT coalesce(sum(coalesce(charge, reserved)), 0),
                   coalesce(sum(coalesce(charge, reserved)) FILTER (WHERE actor=?), 0)
            FROM calls
        """, (actor,)).fetchone()
        if personal + bound > PERSON:
            return "person limit"
        if total + bound > FORM:
            return "form limit"
        db.execute("INSERT INTO calls VALUES (?,?,?,?,NULL)",
                   (actor, submission, fingerprint, bound))
        return "send"


def reconcile(path, actor, submission, charge):
    """Only a trusted final outcome settles a hold. None means unknown."""
    if charge is None:
        return "pending"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT reserved, charge FROM calls WHERE actor=? AND submission=?",
                         (actor, submission)).fetchone()
        if not row or type(charge) is not int or not 0 <= charge <= row[0]:
            raise ValueError("check the receipt and bound before admitting more work")
        if row[1] is not None:
            if charge != row[1]:
                raise ValueError("conflicting receipt")
            return "duplicate"
        db.execute("UPDATE calls SET charge=? WHERE actor=? AND submission=?",
                   (charge, actor, submission))
        return "settled"


class Form(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "form.db"
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""CREATE TABLE calls(
                actor TEXT, submission TEXT, fingerprint TEXT NOT NULL,
                reserved INTEGER NOT NULL, charge INTEGER,
                PRIMARY KEY(actor, submission))""")

    def submit(self, actor, key="1", text="draft", tokens=20):
        return admit(self.path, actor, key, text, tokens)

    def test_shared_across_callers(self):
        ready = threading.Barrier(2, timeout=5)

        def race(actor):
            ready.wait()
            return self.submit(actor)

        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(race, ("a", "b")), ["send", "form limit"])

    def test_lost_response_and_late_receipt(self):
        self.assertEqual(self.submit("a"), "send")
        self.assertEqual(reconcile(self.path, "a", "1", None), "pending")
        self.assertEqual(self.submit("a"), "replay")
        self.assertEqual(self.submit("a", text="other"), "conflict")
        self.assertEqual(self.submit("b"), "form limit")
        self.assertEqual(reconcile(self.path, "a", "1", 35), "settled")
        self.assertEqual(reconcile(self.path, "a", "1", 35), "duplicate")
        with self.assertRaises(ValueError):
            reconcile(self.path, "a", "1", 0)
        self.assertEqual(self.submit("a", "2"), "person limit")
        self.assertEqual(self.submit("b"), "send")
        self.assertEqual(self.submit("c"), "form limit")

    def test_confirmed_unbilled(self):
        self.assertEqual(self.submit("a"), "send")
        self.assertEqual(reconcile(self.path, "a", "1", 0), "settled")
        self.assertEqual(self.submit("a"), "replay")
        self.assertEqual(self.submit("a", "2"), "send")

    def test_no_safe_bound(self):
        for tokens in (None, -1, 21):
            self.assertEqual(self.submit("a", tokens=tokens), "unbounded")

    def test_app_failure_after_billed_call(self):
        self.assertEqual(self.submit("a"), "send")
        # A later error rendering the form cannot release this charge.
        self.assertEqual(reconcile(self.path, "a", "1", 60), "settled")
        self.assertEqual(self.submit("b"), "form limit")
        self.assertEqual(self.submit("a"), "replay")


if __name__ == "__main__":
    unittest.main(verbosity=2)
