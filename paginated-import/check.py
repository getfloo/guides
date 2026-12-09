"""Restart a paginated importer with opaque cursors and a failed transaction."""
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

PAGES = {
    "start": ([("a", 1)], "page/K=+"),
    "page/K=+": ([("b", 2)], "next/az?x"),
    "next/az?x": ([("c", 3)], None),
}


def run(path, interrupt=False):
    db = sqlite3.connect(path)
    try:
        while (token := db.execute("SELECT token FROM cursor").fetchone()[0]) is not None:
            rows, next_token = PAGES[token]
            with db:
                db.executemany("INSERT INTO imported VALUES (?,?) ON CONFLICT DO NOTHING", rows)
                if interrupt and token == "page/K=+":
                    return_before_commit = RuntimeError("interrupted before cursor advance")
                    raise return_before_commit
                db.execute("UPDATE cursor SET token=?", (next_token,))
    finally:
        db.close()


with TemporaryDirectory() as scratch:
    path = Path(scratch) / "progress.db"
    with sqlite3.connect(path) as db:
        db.executescript("""CREATE TABLE cursor (token TEXT);
        INSERT INTO cursor VALUES ('start');
        CREATE TABLE imported (id TEXT PRIMARY KEY, amount INT);""")
    try:
        run(path, interrupt=True)
    except RuntimeError as exc:
        assert str(exc) == "interrupted before cursor advance"
    else:
        raise AssertionError("interruption was not reached")
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT token FROM cursor").fetchone() == ("page/K=+",)
        assert db.execute("SELECT id FROM imported").fetchall() == [("a",)]
    run(path)
    run(path)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT token FROM cursor").fetchone() == (None,)
        assert db.execute("SELECT * FROM imported ORDER BY id").fetchall() == [
            ("a", 1), ("b", 2), ("c", 3)]
    print("Resumed at the exact opaque cursor and imported three rows once.")
