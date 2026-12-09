import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


def apply_page(db, from_cursor, next_cursor, records, interrupt=False):
    """Apply a synthetic supplier page and its checkpoint in one transaction."""
    db.execute("BEGIN IMMEDIATE")
    try:
        current = db.execute("SELECT cursor FROM checkpoint").fetchone()[0]
        if current != from_cursor:
            raise ValueError("stale delivery cursor")
        db.executemany(
            """
            INSERT INTO stock (sku, version, quantity) VALUES (?, ?, ?)
            ON CONFLICT (sku) DO UPDATE SET
                version = excluded.version, quantity = excluded.quantity
            WHERE stock.version < excluded.version
            """,
            records,
        )
        if interrupt:
            raise RuntimeError("interrupted before saving checkpoint")
        db.execute("UPDATE checkpoint SET cursor = ?", (next_cursor,))
    except BaseException:
        db.rollback()
        raise
    else:
        db.commit()


def snapshot(db):
    return (
        db.execute("SELECT sku, version, quantity FROM stock ORDER BY sku").fetchall(),
        db.execute("SELECT cursor FROM checkpoint").fetchone()[0],
    )


with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "supplier.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE stock (sku TEXT PRIMARY KEY, version INTEGER NOT NULL, quantity INTEGER NOT NULL);
            CREATE TABLE checkpoint (cursor TEXT NOT NULL);
            INSERT INTO checkpoint VALUES ('start');
        """)
        apply_page(db, "start", "page-1", [("WIDGET", 1, 3)])
        try:
            apply_page(db, "page-1", "page-2", [("WIDGET", 2, 8), ("GADGET", 1, 2)], interrupt=True)
        except RuntimeError:
            assert snapshot(db) == ([("WIDGET", 1, 3)], "page-1")
        else:
            raise AssertionError("expected interruption")
    print("Interrupted page: rows and checkpoint rolled back")

    with closing(sqlite3.connect(path)) as db:
        batch = [("WIDGET", 2, 8), ("GADGET", 1, 2)]
        apply_page(db, "page-1", "page-2", batch)
        try:
            apply_page(db, "page-1", "page-2", batch)
        except ValueError:
            pass
        else:
            raise AssertionError("expected cached page rejection")
        apply_page(db, "page-2", "done", [("WIDGET", 1, 99), ("GADGET", 1, 99)])
        assert snapshot(db) == ([("GADGET", 1, 2), ("WIDGET", 2, 8)], "done")
    print("Retry, duplicate page and stale rows: two SKUs, WIDGET=8, GADGET=2, cursor=done")
