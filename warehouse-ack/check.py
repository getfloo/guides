"""Handle delayed, out-of-order and repeated fulfillment acknowledgments."""
import sqlite3


def apply(db, event_id, fulfillment, sequence, state):
    with db:
        prior = db.execute(
            "SELECT fulfillment, seq, state FROM receipts WHERE id=?", (event_id,)
        ).fetchone()
        if prior:
            if prior != (fulfillment, sequence, state):
                raise ValueError("event ID reused with different content")
            return
        db.execute("INSERT INTO receipts VALUES (?,?,?,?)",
                   (event_id, fulfillment, sequence, state))
        db.execute("UPDATE fulfillment SET seq=?, state=? WHERE id=? AND seq<?",
                   (sequence, state, fulfillment, sequence))


with sqlite3.connect(":memory:") as db:
    db.execute("CREATE TABLE fulfillment (id TEXT PRIMARY KEY, seq INT, state TEXT)")
    db.execute("CREATE TABLE receipts (id TEXT PRIMARY KEY, fulfillment TEXT, seq INT, state TEXT)")
    db.execute("INSERT INTO fulfillment VALUES ('order-9',0,'sent')")
    db.commit()
    for e in [("evt-1", 1, "accepted"), ("evt-3", 3, "packed"),
              ("evt-1", 1, "accepted"), ("evt-2", 2, "picking")]:
        apply(db, e[0], "order-9", *e[1:])
    assert db.execute("SELECT seq,state FROM fulfillment").fetchone() == (3, "packed")
    assert db.execute("SELECT count(*) FROM receipts").fetchone() == (3,)
    print("Final state packed at sequence 3; unique receipts 3; no state regression.")
