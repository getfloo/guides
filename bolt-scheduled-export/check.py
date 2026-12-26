"""Exercise the scheduled command, storage handoff, retries and handback locally."""
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import shlex
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
import unittest

from export import latest, publish, render

ROOT = Path(__file__).resolve().parent
JOB = tomllib.loads((ROOT / "cron.example.toml").read_text())["cron"]["export-report"]
YESTERDAY, TODAY = "2026-02-17", "2026-02-18"
OLD = b"sku,qty\nA,7\n"
NEW = b"sku,qty\nA,5\nB,2\n"


class Handoff(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name, "state.db")
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE stock(day TEXT, sku TEXT, qty INTEGER, PRIMARY KEY(day,sku));
            CREATE TABLE control(id INTEGER PRIMARY KEY, owner TEXT, generation INTEGER);
            CREATE TABLE approved(day TEXT PRIMARY KEY, n INTEGER, digest TEXT);
            CREATE TABLE reports(day TEXT PRIMARY KEY, body BLOB, owner TEXT, generation INTEGER);
            INSERT INTO control VALUES (1,'legacy',1);
        """)
        with self.db:
            self.db.executemany("INSERT INTO stock VALUES (?, ?, ?)", [
                (YESTERDAY, "A", 7), (TODAY, "B", 2), (TODAY, "A", 5)
            ])
            for day, n, body in [(YESTERDAY, 1, OLD), (TODAY, 2, NEW)]:
                self.db.execute("INSERT INTO approved VALUES (?, ?, ?)",
                                (day, n, sha256(body).hexdigest()))
        self.command(YESTERDAY, "legacy", 1, "published", OLD)
        self.assertEqual(latest(self.db), (YESTERDAY, OLD))

    def change_owner(self, owner):
        with self.db:
            self.db.execute("UPDATE control SET owner=?, generation=generation+1 WHERE id=1",
                            (owner,))

    def command(self, day, owner, generation, expected, body):
        binary, script = shlex.split(JOB["command"])
        self.assertEqual((binary, script, JOB["schedule"], JOB["service"]),
                         ("python3", "export.py", "0 3 * * *", "web"))
        result = subprocess.run(
            [sys.executable, "-B", script], cwd=ROOT, timeout=10, check=True,
            env={"PATH": os.environ["PATH"], "REPORT_DB": str(self.path),
                 "CLOSED_DAY": day, "PUBLISHER": owner, "GENERATION": str(generation)},
            capture_output=True, text=True,
        )
        self.assertEqual(result.stdout.strip(),
                         f"{day} {expected} {sha256(body).hexdigest()}")

    def test_old_writer_finishes_after_handoff(self):
        with closing(sqlite3.connect(self.path)) as old:
            grant = old.execute("SELECT owner,generation FROM control WHERE id=1").fetchone()
            staged = render(old.execute("SELECT sku,qty FROM stock WHERE day=? ORDER BY sku",
                                        (TODAY,)))
            self.assertEqual(staged, NEW)
            self.change_owner("floo")
            with self.assertRaisesRegex(ValueError, "stale publisher"):
                publish(old, TODAY, staged, grant)
            self.assertEqual(latest(self.db), (YESTERDAY, OLD))
            self.command(TODAY, "floo", 2, "published", NEW)
            self.assertEqual(latest(self.db), (TODAY, NEW))

    def test_partial_or_changed_output_keeps_last_good(self):
        self.change_owner("floo")
        for data in (b"sku,qty\nA,5\n", NEW.replace(b"B,2", b"B,9"), NEW.replace(b"qty", b"bad")):
            with self.assertRaisesRegex(ValueError, "approved snapshot"):
                publish(self.db, TODAY, data, ("floo", 2))
            self.assertEqual(latest(self.db), (YESTERDAY, OLD))

    def test_lost_receipt_then_retry_and_late_day(self):
        self.change_owner("floo")
        # Ignore the first receipt. A fresh process only knows the day.
        publish(self.db, TODAY, NEW, ("floo", 2))
        self.command(TODAY, "floo", 2, "already published", NEW)
        self.command(YESTERDAY, "floo", 2, "already published", OLD)
        self.assertEqual(latest(self.db), (TODAY, NEW))
        self.assertEqual(self.db.execute("SELECT count(*) FROM reports").fetchone(), (2,))

    def test_corrected_snapshot_cannot_replace_published_day(self):
        self.change_owner("floo")
        self.command(TODAY, "floo", 2, "published", NEW)
        corrected = NEW.replace(b"B,2", b"B,9")
        with self.db:
            self.db.execute("UPDATE approved SET digest=? WHERE day=?",
                            (sha256(corrected).hexdigest(), TODAY))
        with self.assertRaisesRegex(ValueError, "different bytes"):
            publish(self.db, TODAY, corrected, ("floo", 2))
        self.assertEqual(latest(self.db), (TODAY, NEW))

    def test_handback_does_not_revive_an_old_run(self):
        self.change_owner("floo")
        self.change_owner("legacy")
        for grant in (("legacy", 1), ("floo", 2)):
            with self.assertRaisesRegex(ValueError, "stale publisher"):
                publish(self.db, TODAY, NEW, grant)
        self.command(TODAY, "legacy", 3, "published", NEW)
        self.assertEqual(latest(self.db), (TODAY, NEW))


if __name__ == "__main__":
    unittest.main(verbosity=2)
