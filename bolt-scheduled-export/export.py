"""Local scheduled command. One store, one report per closed UTC day."""
import csv
from datetime import date
from hashlib import sha256
import io
import os
import sqlite3


def render(rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["sku", "qty"])
    writer.writerows(rows)
    return stream.getvalue().encode()


def verify(data, count, digest):
    rows = list(csv.reader(io.StringIO(data.decode(), newline="")))
    if (not rows or rows[0] != ["sku", "qty"] or len(rows) != count + 1
            or sha256(data).hexdigest() != digest):
        raise ValueError("export differs from approved snapshot")


def publish(db, day, data, grant):
    """Serialize publication with scheduler ownership changes."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT owner, generation FROM control WHERE id=1").fetchone() != grant:
            raise ValueError("stale publisher")
        expected = db.execute("SELECT n, digest FROM approved WHERE day=?", (day,)).fetchone()
        if expected is None:
            raise ValueError("unapproved day")
        verify(data, *expected)
        prior = db.execute("SELECT body FROM reports WHERE day=?", (day,)).fetchone()
        if prior:
            if prior[0] != data:
                raise ValueError("day already published with different bytes")
            return "already published"
        db.execute("INSERT INTO reports VALUES (?, ?, ?, ?)", (day, data, *grant))
        return "published"


def latest(db):
    return db.execute("SELECT day, body FROM reports ORDER BY day DESC LIMIT 1").fetchone()


def main():
    day = date.fromisoformat(os.environ["CLOSED_DAY"]).isoformat()
    owner = os.environ["PUBLISHER"]
    generation = int(os.environ["GENERATION"])
    db = sqlite3.connect(os.environ["REPORT_DB"])
    try:
        rows = db.execute("SELECT sku, qty FROM stock WHERE day=? ORDER BY sku", (day,))
        data = render(rows)
        status = publish(db, day, data, (owner, generation))
        print(day, status, sha256(data).hexdigest())
    finally:
        db.close()


if __name__ == "__main__":
    main()
