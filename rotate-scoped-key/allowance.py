"""Replay two minute counters and a shared customer allowance with synthetic data."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
from threading import Barrier
import unittest


# Stand-ins for verified app key IDs and server-side consumer membership.
KEYS = {"old": "reports", "new": "reports", "batch": "nightly", "other": "warehouse"}
CUSTOMERS = {"reports": "A", "nightly": "A", "warehouse": "B"}
UNITS = {"export": 3, "summary": 1}


class MinuteGate:
    """One instance. A two-request limit makes the fixed window visible."""

    def __init__(self):
        self.counts = Counter()

    def check(self, key, second):
        if key not in KEYS:
            return 401, None
        window = (key, second // 60)
        self.counts[window] += 1
        if self.counts[window] > 2:
            return 429, 60 - (second % 60)
        return 200, None


def reserve(path, consumer, request_id, task, month, start=None):
    """After gateway verification, before scheduling the expensive work."""
    customer = CUSTOMERS.get(consumer)
    if not customer:
        return "denied"
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        if start is not None:
            start.wait(timeout=5)
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute(
            "SELECT task FROM jobs WHERE consumer=? AND request_id=?", (consumer, request_id)
        ).fetchone()
        if previous:
            return "replay" if previous[0] == task else "conflict"
        units = UNITS[task]
        updated = db.execute(
            """UPDATE budgets SET remaining=remaining-?
               WHERE customer=? AND month=? AND remaining>=?""",
            (units, customer, month, units),
        )
        if updated.rowcount != 1:
            return "no allowance"
        db.execute("INSERT INTO jobs VALUES (?,?,?,?,?)",
                   (consumer, request_id, task, customer, month))
        return "queued"


class CustomerBudget(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "reports.db"
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""
                CREATE TABLE budgets(customer TEXT, month TEXT, remaining INTEGER CHECK(remaining>=0),
                                     PRIMARY KEY(customer, month));
                CREATE TABLE jobs(consumer TEXT, request_id TEXT, task TEXT, customer TEXT, month TEXT,
                                  PRIMARY KEY(consumer, request_id));
                INSERT INTO budgets VALUES ('A','May',3), ('A','June',3), ('B','May',3);
            """)

    def test_burst_crosses_keys_instances_and_clock_minute(self):
        first, second = MinuteGate(), MinuteGate()
        self.assertEqual(first.check("unknown", 59), (401, None))
        self.assertEqual([first.check("old", 59) for _ in range(3)],
                         [(200, None), (200, None), (429, 1)])
        self.assertEqual(first.check("new", 59), (200, None))
        self.assertEqual(second.check("old", 59), (200, None))
        self.assertEqual(first.check("old", 60), (200, None))

    def test_concurrent_consumers_share_one_allowance(self):
        start = Barrier(2)
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(
                lambda key: reserve(self.path, KEYS[key], "x", "export", "May", start),
                ("old", "batch"),
            ))
        self.assertCountEqual(results, ["queued", "no allowance"])
        self.assertEqual(reserve(self.path, KEYS["other"], "x", "export", "May"), "queued")
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT customer FROM jobs ORDER BY customer").fetchall(),
                             [("A",), ("B",)])

    def test_key_rotation_and_retry_after_month_change(self):
        self.assertEqual(reserve(self.path, "missing", "x", "export", "May"), "denied")
        self.assertEqual(reserve(self.path, KEYS["old"], "x", "export", "May"), "queued")
        self.assertEqual(reserve(self.path, KEYS["new"], "x", "export", "June"), "replay")
        self.assertEqual(reserve(self.path, KEYS["new"], "x", "summary", "June"), "conflict")
        self.assertEqual(reserve(self.path, KEYS["batch"], "y", "summary", "May"), "no allowance")
        self.assertEqual(reserve(self.path, KEYS["batch"], "y", "export", "June"), "queued")

    def test_enqueue_failure_restores_the_allowance(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""CREATE TRIGGER fail BEFORE INSERT ON jobs
                          BEGIN SELECT RAISE(ABORT, 'queue unavailable'); END""")
            with self.assertRaisesRegex(sqlite3.IntegrityError, "queue unavailable"):
                reserve(self.path, "reports", "x", "export", "May")
            db.execute("DROP TRIGGER fail")
        self.assertEqual(reserve(self.path, "reports", "x", "export", "May"), "queued")


if __name__ == "__main__":
    unittest.main(verbosity=2)
