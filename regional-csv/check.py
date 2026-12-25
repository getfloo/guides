"""Apply a small CSV of edits atomically. Run with Python 3.10+."""
import csv
import hashlib
import io
import re
import sqlite3

HEADER = ["office_id", "revision", "seats"]


def parse(raw):
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if next(rows, None) != HEADER:
        raise ValueError("expected office_id,revision,seats")
    changes = {}
    for row in rows:
        if len(row) != 3 or any(not re.fullmatch("0|[1-9][0-9]{0,8}", x) for x in row):
            raise ValueError("expected three unsigned integers")
        office, revision, seats = map(int, row)
        if office in changes or not office or not revision:
            raise ValueError("duplicate office or invalid key")
        changes[office] = revision, seats
    if not changes:
        raise ValueError("no changes")
    return changes


def apply(db, identity, raw):
    """identity comes from the verified session. The CSV supplies no region."""
    changes = parse(raw)
    digest = hashlib.sha256(raw).hexdigest()
    with db:
        db.execute("BEGIN IMMEDIATE")
        grant = db.execute(
            "SELECT region FROM managers WHERE identity=?", (identity,)
        ).fetchone()
        if grant is None:
            raise PermissionError("manager role required")
        key = (identity, grant[0], digest)
        if db.execute("SELECT 1 FROM receipts WHERE identity=? AND region=? AND digest=?",
                      key).fetchone():
            return "already applied"
        for office, (revision, seats) in sorted(changes.items()):
            result = db.execute("""
                UPDATE offices SET seats=?, revision=revision+1
                WHERE office_id=? AND region=? AND revision=?
            """, (seats, office, grant[0], revision))
            if result.rowcount != 1:
                # A missing, stale or inaccessible row gets the same response.
                raise ValueError("refresh your export")
        db.execute("INSERT INTO receipts VALUES (?, ?, ?)", key)
    return "committed"


def main():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE managers(identity TEXT PRIMARY KEY, region TEXT NOT NULL);
        CREATE TABLE offices(office_id INTEGER PRIMARY KEY, region TEXT NOT NULL,
                             seats INTEGER NOT NULL, revision INTEGER NOT NULL);
        CREATE TABLE receipts(identity TEXT, region TEXT, digest TEXT,
                              PRIMARY KEY(identity, region, digest));
        INSERT INTO managers VALUES ('Jo','East'), ('Sam','West');
        INSERT INTO offices VALUES (1,'East',10,1),(2,'East',20,1),(3,'West',30,1);
    """)

    def state():
        return (db.execute("SELECT seats, revision FROM offices ORDER BY office_id").fetchall(),
                db.execute("SELECT count(*) FROM receipts").fetchone()[0])

    def reject(actor, raw, error=ValueError):
        before = state()
        try:
            apply(db, actor, raw)
        except error:
            assert state() == before
        else:
            raise AssertionError("unexpected write")

    header = b"office_id,revision,seats\n"
    export = header + b"1,1,12\n2,1,22\n"
    reject("Jo", header + b"1,1,12\n3,1,32\n")  # West, after a valid East row
    reject("Jo", header + b"1,1,12\n1,1,13\n")
    reject("Jo", header + b"1,1,-1\n")
    reject("Jo", b"office_id,revision,seats,region\n3,1,32,East\n")
    reject("Sam", export)
    # Someone edits office 2 after the export.
    with db:
        db.execute("UPDATE offices SET seats=25, revision=2 WHERE office_id=2")
    reject("Jo", export)
    assert state() == ([(10, 1), (25, 2), (30, 1)], 0)
    print("Stale second row: first edit rolled back. No receipt.")

    # Jo refreshes and accepts the new count for office 2.
    fresh = header + b"1,1,12\n2,2,25\n"
    result = apply(db, "Jo", fresh)
    assert result == "committed"
    retry = apply(db, "Jo", fresh)
    assert retry == "already applied"
    reject("Sam", fresh)
    with db:
        db.execute("DELETE FROM managers WHERE identity='Jo'")
    reject("Jo", fresh, PermissionError)
    assert state() == ([(12, 2), (25, 3), (30, 1)], 1)
    print("East 12,25. West 30. One receipt. Revoked retry denied.")
    db.close()


if __name__ == "__main__":
    main()
