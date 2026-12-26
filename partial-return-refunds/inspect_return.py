"""Replay synthetic return facts in a local SQLite file. No provider requests."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

SCHEMA = """
CREATE TABLE sold(unit TEXT PRIMARY KEY, channel TEXT NOT NULL, sku TEXT NOT NULL);
INSERT INTO sold VALUES ('shop-42/A','shop','hat'), ('shop-42/B','shop','hat'),
                        ('shop-42/C','shop','hat'), ('ebay-79/A','ebay','hat');
CREATE TABLE stock(sku TEXT PRIMARY KEY, available INTEGER NOT NULL);
INSERT INTO stock VALUES ('hat',4);
CREATE TABLE events(
    source TEXT, event_id TEXT, unit TEXT NOT NULL REFERENCES sold, fact TEXT NOT NULL,
    PRIMARY KEY(source,event_id)
);
CREATE TABLE receipts(unit TEXT PRIMARY KEY REFERENCES sold);
CREATE TABLE inspections(
    unit TEXT PRIMARY KEY REFERENCES receipts,
    outcome TEXT NOT NULL CHECK(outcome IN ('damaged','accepted'))
);
"""

# These are normalized facts from distinct example channels, not provider payloads.
FACTS = {
    "stripe": {"refund_pending", "refund_succeeded", "refund_failed"},
    "ebay": {"refund_succeeded", "relist_succeeded"},
    "warehouse": {"received", "damaged", "accepted"},
}


def connect(path):
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    return db


def record(db, source, event_id, unit, fact):
    """One row per physical unit of the original order. Return the stock delta."""
    if fact not in FACTS[source]:
        raise ValueError("unexpected fact for source")
    with db:
        db.execute("BEGIN IMMEDIATE")
        sold = db.execute("SELECT channel,sku FROM sold WHERE unit=?", (unit,)).fetchone()
        if not sold or (source != "warehouse" and sold[0] != {"stripe": "shop", "ebay": "ebay"}[source]):
            raise ValueError("unknown sale for source")
        key = (source, event_id)
        prior = db.execute("SELECT unit,fact FROM events WHERE source=? AND event_id=?", key).fetchone()
        if prior:
            if prior != (unit, fact):
                raise ValueError("event changed")
            return 0
        db.execute("INSERT INTO events VALUES (?,?,?,?)", (*key, unit, fact))
        if fact == "received":
            db.execute("INSERT INTO receipts VALUES (?) ON CONFLICT DO NOTHING", (unit,))
        if fact not in ("damaged", "accepted"):
            return 0
        # FK requires receipt. A different scan ID cannot override a disposition.
        previous = db.execute("SELECT outcome FROM inspections WHERE unit=?", (unit,)).fetchone()
        if previous:
            if previous[0] != fact:
                raise ValueError("conflicting inspection needs review")
            return 0
        db.execute("INSERT INTO inspections VALUES (?,?)", (unit, fact))
        if fact == "damaged":
            return 0
        changed = db.execute("UPDATE stock SET available=available+1 WHERE sku=?", (sold[1],))
        if changed.rowcount != 1:
            raise ValueError("missing stock row")
        return 1


class ReturnTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "store.db"
        self.db = connect(self.path)
        self.addCleanup(lambda: self.db.close())
        self.db.executescript(SCHEMA)

    def check(self, source, key, unit, fact, delta=0, total=4):
        self.assertEqual(record(self.db, source, key, unit, fact), delta)
        self.assertEqual(self.db.execute("SELECT available FROM stock WHERE sku='hat'").fetchone(), (total,))

    def test_two_of_three_hats_returned(self):
        self.check("stripe", "r1", "shop-42/A", "refund_succeeded")
        self.check("stripe", "r1", "shop-42/A", "refund_succeeded")
        self.check("warehouse", "s1", "shop-42/A", "received")
        self.check("warehouse", "s2", "shop-42/A", "damaged")
        self.check("warehouse", "s3", "shop-42/B", "received")
        self.check("stripe", "r2", "shop-42/B", "refund_pending")
        self.check("stripe", "r3", "shop-42/B", "refund_failed")
        self.check("warehouse", "s4", "shop-42/B", "accepted", 1, 5)
        self.db.close()  # Lost acknowledgement. Retry after restart.
        self.db = connect(self.path)
        self.check("warehouse", "s4", "shop-42/B", "accepted", 0, 5)
        self.check("warehouse", "s5", "shop-42/B", "accepted", 0, 5)
        self.check("stripe", "r4", "shop-42/B", "refund_succeeded", 0, 5)
        print("4 available -> 2 received -> 1 damaged, 1 accepted -> 5 available after retries")

    def test_relist_never_receives_a_unit(self):
        self.check("ebay", "e1", "ebay-79/A", "refund_succeeded")
        self.check("ebay", "e2", "ebay-79/A", "relist_succeeded")
        self.assertEqual(self.db.execute("SELECT count(*) FROM receipts").fetchone(), (0,))
        self.check("warehouse", "s1", "ebay-79/A", "received")
        self.check("warehouse", "s2", "ebay-79/A", "damaged")

    def test_conflicts_cannot_release_damaged_stock(self):
        self.check("warehouse", "s1", "shop-42/A", "received")
        self.check("warehouse", "s2", "shop-42/A", "damaged")
        for key in ("s2", "s3"):
            with self.assertRaises(ValueError):
                record(self.db, "warehouse", key, "shop-42/A", "accepted")
        self.check("warehouse", "s4", "shop-42/A", "received")

    def test_receipt_required_even_after_refund(self):
        self.check("stripe", "r1", "shop-42/A", "refund_succeeded")
        with self.assertRaises(sqlite3.IntegrityError):
            record(self.db, "warehouse", "s2", "shop-42/A", "accepted")
        self.check("warehouse", "s1", "shop-42/A", "received")
        self.check("warehouse", "s2", "shop-42/A", "accepted", 1, 5)

    def test_failed_stock_write_rolls_back_scan(self):
        self.check("warehouse", "s1", "shop-42/B", "received")
        self.db.executescript("""CREATE TEMP TRIGGER fail BEFORE UPDATE ON stock
            BEGIN SELECT RAISE(ABORT, 'write failed'); END;""")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "write failed"):
            record(self.db, "warehouse", "s2", "shop-42/B", "accepted")
        self.db.execute("DROP TRIGGER fail")
        self.check("warehouse", "s2", "shop-42/B", "accepted", 1, 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
