"""Reconcile synthetic signed events; not a payment provider protocol."""
import hashlib
import hmac
import json
import sqlite3

secret = b"public-fixture-secret"


def signed(payload):
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def apply(db, payload, signature):
    if not hmac.compare_digest(signed(payload), signature):
        raise ValueError("fixture signature mismatch")
    event = json.loads(payload)
    with db:
        accepted = db.execute("INSERT INTO received VALUES (?) ON CONFLICT DO NOTHING",
                              (event["id"],)).rowcount
        if accepted and event["state"] == "paid":
            db.execute("UPDATE orders SET state='paid', transitions=transitions+1 "
                       "WHERE id=? AND state='unpaid'", (event["order"],))


with sqlite3.connect(":memory:") as db:
    db.executescript("""
        CREATE TABLE orders(id TEXT PRIMARY KEY,state TEXT,transitions INT);
        INSERT INTO orders VALUES('demo','unpaid',0);
        CREATE TABLE received(id TEXT PRIMARY KEY);
    """)
    for eid, state in (("evt-a","unpaid"),("evt-b","paid"),("evt-b","paid"),("evt-c","unpaid")):
        payload = json.dumps({"id": eid, "state": state, "order": "demo"}).encode()
        if eid == "evt-a":
            try:
                apply(db, payload, "incorrect")
            except ValueError:
                pass
            else:
                raise AssertionError("invalid fixture signature accepted")
            assert db.execute("SELECT count(*) FROM received").fetchone() == (0,)
        apply(db, payload, signed(payload))
    assert db.execute("SELECT state,transitions FROM orders").fetchone() == ("paid",1)
    assert db.execute("SELECT count(*) FROM received").fetchone() == (3,)
print("Verified paid event changed order once; retries and stale unpaid events did not roll it back.")
