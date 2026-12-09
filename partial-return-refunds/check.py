"""Check a synthetic order's cumulative return refunds in integer cents."""
import sqlite3

ITEMS = {"shirt": 1900, "hat": 1100}
SHIPPING = 500
items_total = sum(ITEMS.values())

with sqlite3.connect(":memory:") as db:
    db.execute("""CREATE TABLE refunds
        (event TEXT PRIMARY KEY, item TEXT UNIQUE, item_cents INT, shipping_cents INT)""")

    def refund(event, item):
        with db:
            prior = db.execute("SELECT item FROM refunds WHERE event=?", (event,)).fetchone()
            if prior:
                if prior[0] != item:
                    raise ValueError("event content changed")
                return
            cents = ITEMS[item]
            count, already = db.execute(
                "SELECT count(*), coalesce(sum(shipping_cents), 0) FROM refunds"
            ).fetchone()
            # Example store policy: return original shipping only after all items return.
            shipping = SHIPPING - already if count + 1 == len(ITEMS) else 0
            db.execute("INSERT INTO refunds VALUES (?, ?, ?, ?)", (event, item, cents, shipping))

    refund("evt-1", "shirt")
    assert db.execute("SELECT item_cents, shipping_cents FROM refunds").fetchall() == [(1900, 0)]
    refund("evt-2", "hat")
    refund("evt-2", "hat")
    try:
        refund("evt-3", "shirt")
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("item was refunded twice")
    assert db.execute("SELECT sum(item_cents), sum(shipping_cents), count(*) FROM refunds").fetchone() == (
        items_total, SHIPPING, 2)
    print("Two item refunds total 3000 cents; original shipping refunded once (500 cents).")
