"""POSIX worker checkpoint test. Synthetic invoices, one active process at a time."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import selectors
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

INPUT = ((1, "sample-A"), (2, "sample-B"), (3, "sample-C"))


def digest(rows):
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


def worker(path, mode):
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    rows = INPUT if mode != "changed" else INPUT[:1] + ((2, "replacement"),) + INPUT[2:]
    with closing(sqlite3.connect(path)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            batch, version, cursor, done = db.execute("SELECT * FROM batch").fetchone()
            if digest(rows) != version:
                return 41
            if done:
                return 0
            for number, value in rows[:cursor]:
                saved = db.execute("SELECT checksum FROM results WHERE id=?", (number,)).fetchone()
                if saved != (digest((version, value)),):
                    return 42

        for number, value in rows[cursor:]:
            if stopping:
                return 0
            with db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("INSERT INTO results VALUES (?,?)", (number, digest((version, value))))
                if mode in {"term", "kill"} and number == 2:
                    # Pause with the result still uncommitted. The parent signals us here.
                    print("invoice 2 in progress", flush=True)
                    deadline = time.monotonic() + 15
                    while not stopping:
                        if time.monotonic() > deadline:
                            raise TimeoutError("no signal received")
                        time.sleep(0.01)
                updated = db.execute("UPDATE batch SET cursor=? WHERE id=? AND cursor=? "
                                     "AND version=? AND done=0", (number, batch, number-1, version))
                if updated.rowcount != 1:
                    raise RuntimeError("checkpoint moved")
            if stopping:
                return 0
        if mode == "lost-ack":
            return 43
        with db:
            db.execute("UPDATE batch SET done=1 WHERE id=? AND cursor=? AND version=?",
                       (batch, len(rows), version))
        return 0


class Shutdown(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "ledger.db"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("""
                CREATE TABLE batch(id int PRIMARY KEY,version text,cursor int,done int);
                CREATE TABLE results(id int PRIMARY KEY,checksum text);
            """)
            db.execute("INSERT INTO batch VALUES (7,?,0,0)", (digest(INPUT),))

    def invoke(self, mode, expected=0):
        command = [sys.executable, "-B", __file__, "worker", str(self.path), mode]
        with subprocess.Popen(command, text=True, stdout=subprocess.PIPE) as process:
            try:
                if mode in {"term", "kill"}:
                    with selectors.DefaultSelector() as events:
                        events.register(process.stdout, selectors.EVENT_READ)
                        self.assertTrue(events.select(timeout=10), "worker never reached invoice 2")
                        self.assertEqual(process.stdout.readline().strip(), "invoice 2 in progress")
                    if mode == "term":
                        process.terminate()
                    else:
                        process.kill()
                self.assertEqual(process.wait(timeout=10), expected)
            finally:
                if process.poll() is None:
                    process.kill()

    def state(self):
        with closing(sqlite3.connect(self.path)) as db:
            cursor, done = db.execute("SELECT cursor,done FROM batch").fetchone()
            rows = db.execute("SELECT id,checksum FROM results ORDER BY id").fetchall()
            self.assertEqual(rows, [(i, digest((digest(INPUT), value))) for i, value in INPUT[:cursor]])
            return cursor, done

    def test_terminate(self):
        self.invoke("term")
        self.assertEqual(self.state(), (2, 0))
        self.invoke("resume")
        self.assertEqual(self.state(), (3, 1))

    def test_abrupt_stop(self):
        self.invoke("kill", -signal.SIGKILL)
        self.assertEqual(self.state(), (1, 0))
        self.invoke("resume")
        self.assertEqual(self.state(), (3, 1))

    def test_changed_input(self):
        self.invoke("term")
        self.invoke("changed", 41)
        self.assertEqual(self.state(), (2, 0))

    def test_damaged_output(self):
        self.invoke("term")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE results SET checksum='damaged' WHERE id=1")
        self.invoke("resume", 42)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT cursor,done FROM batch").fetchone(), (2, 0))

    def test_ack_after_last_commit(self):
        self.invoke("lost-ack", 43)
        self.assertEqual(self.state(), (3, 0))
        self.invoke("resume")
        self.invoke("resume")
        self.assertEqual(self.state(), (3, 1))


if __name__ == "__main__":
    if sys.argv[1:2] == ["worker"]:
        sys.exit(worker(sys.argv[2], sys.argv[3]))
    unittest.main(verbosity=2)
