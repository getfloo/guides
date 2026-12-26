"""Executed inside the disposable container. Input bytes represent one versioned object."""
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
import sys


root = Path("/index")
root.mkdir(exist_ok=True)
index = root / "catalog.db"
action = sys.argv[1]


def lookup(path):
    with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db:
        return db.execute("SELECT sku FROM catalog WHERE catalog MATCH 'copper'").fetchall()


if action == "create":
    with closing(sqlite3.connect(index)) as db, db:
        db.execute("CREATE VIRTUAL TABLE catalog USING fts5(sku, title)")
        db.executemany("INSERT INTO catalog VALUES (?, ?)",
                       [("SKU-41", "blue tile"), ("SKU-42", "copper tile")])
    # No writers remain. Export the closed, committed file for this tiny fixture.
    sys.stdout.buffer.write(index.read_bytes())
    sys.exit()

if action == "reload":
    payload = sys.stdin.buffer.read()
    pending = root / "pending.db"
    pending.write_bytes(payload)
    if hashlib.sha256(pending.read_bytes()).hexdigest() != sys.argv[2]:
        pending.unlink()
        if index.exists():
            raise RuntimeError("unverified index published")
        print("rejected")
        sys.exit()
    if lookup(pending) != [("SKU-42",)]:
        raise RuntimeError("unexpected result")
    pending.replace(index)

if not index.exists():
    print("unavailable")
elif lookup(index) == [("SKU-42",)]:
    print("SKU-42")
else:
    raise RuntimeError("incorrect index")
