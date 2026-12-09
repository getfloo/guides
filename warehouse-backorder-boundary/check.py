"""Reserve stock in the assigned warehouse or leave it untouched on backorder."""
import sqlite3

with sqlite3.connect(":memory:") as db:
    db.executescript("""
       CREATE TABLE stock (warehouse TEXT PRIMARY KEY, qty INT);
       INSERT INTO stock VALUES ('west',4),('east',1);
       CREATE TABLE orders (id TEXT PRIMARY KEY, warehouse TEXT, qty INT, state TEXT);
    """)

    def assign(order, warehouse, qty):
        with db:
            existing = db.execute("SELECT state FROM orders WHERE id=?", (order,)).fetchone()
            if existing:
                return existing[0]
            changed = db.execute("UPDATE stock SET qty=qty-? WHERE warehouse=? AND qty>=?",
                                 (qty,warehouse,qty)).rowcount
            state = "reserved" if changed else "backorder"
            db.execute("INSERT INTO orders VALUES (?,?,?,?)", (order,warehouse,qty,state))
            return state

    assert assign("order-e","east",2) == "backorder"
    assert assign("order-w","west",2) == "reserved"
    assert assign("order-w","west",2) == "reserved"
    assert db.execute("SELECT * FROM stock ORDER BY warehouse").fetchall() == [
        ("east",1),("west",2)]
print("East backordered without touching West; West reservation deducted once.")
