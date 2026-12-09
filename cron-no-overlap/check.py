"""Run two separate processes against the same transaction lock."""
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory


def worker(path, slot):
    with sqlite3.connect(path, timeout=0) as db:
        try:
            db.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            print("skipped: lock held", flush=True)
            return
        print("locked", flush=True)
        input()
        db.execute("INSERT INTO output VALUES (?) ON CONFLICT DO NOTHING", (slot,))


if len(sys.argv) > 1:
    worker(*sys.argv[1:])
else:
    with TemporaryDirectory() as temp:
        path = str(Path(temp) / "output.db")
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE output (slot TEXT PRIMARY KEY)")
            cmd = [sys.executable, __file__, path]
            with subprocess.Popen(
                [*cmd, "02:00"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
            ) as first:
                assert first.stdout.readline().strip() == "locked"
                try:
                    second = subprocess.run(
                        [*cmd, "02:05"], check=True, capture_output=True, text=True, timeout=5
                    )
                    assert second.stdout.strip() == "skipped: lock held"
                    assert db.execute("SELECT count(*) FROM output").fetchone() == (0,)
                finally:
                    _, _ = first.communicate(input="commit\n", timeout=5)
                assert first.returncode == 0
            subprocess.run([*cmd, "02:00"], input="retry\n", text=True, check=True,
                           capture_output=True, timeout=5)
            assert db.execute("SELECT slot FROM output").fetchall() == [("02:00",)]
        print("One process committed; overlapping run skipped; retry did not duplicate.")
