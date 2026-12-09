"""Verify synthetic exported app seams independently of any hosted identity or edge provider."""
import sqlite3


def orders_route(db, session):
    if not session or session["role"] != "viewer":
        return 401, None
    rows = db.execute("SELECT count(*) FROM orders WHERE account=?", (session["account"],)).fetchone()
    return 200, summarize(rows[0])


def summarize(count):
    # A fixture adapter replacing the exported app's remote function call.
    return {"visible_orders": count}


with sqlite3.connect(":memory:") as db:
    db.executescript("""
        CREATE TABLE orders (id TEXT, account TEXT);
        INSERT INTO orders VALUES ('one','demo-a'),('two','demo-b');
    """)
    assert orders_route(db, None) == (401, None)
    assert orders_route(db, {"role":"viewer","account":"demo-a"}) == (200, {"visible_orders": 1})
    assert orders_route(db, {"role":"member","account":"demo-b"}) == (401, None)
print("Restored fixture data, trusted session input, and local function adapter stayed separate.")
