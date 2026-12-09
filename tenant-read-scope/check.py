"""Verify that application queries scope known local fixture IDs to the caller's tenant."""
import sqlite3


def retrieve(db, caller_id, object_id):
    return db.execute("""
        SELECT resource.label FROM resource JOIN member ON resource.tenant=member.tenant
        WHERE member.id=? AND resource.id=?
    """, (caller_id, object_id)).fetchone()


with sqlite3.connect(":memory:") as db:
    db.executescript("""
        CREATE TABLE member(id TEXT PRIMARY KEY, tenant TEXT);
        CREATE TABLE resource(id TEXT PRIMARY KEY, tenant TEXT, label TEXT);
        INSERT INTO member VALUES ('caller-a','tenant-a'),('caller-b','tenant-b');
        INSERT INTO resource VALUES ('object-a','tenant-a','only A'),('object-b','tenant-b','only B');
    """)
    assert retrieve(db, "caller-a", "object-a") == ("only A",)
    assert retrieve(db, "caller-b", "object-b") == ("only B",)
    assert retrieve(db, "caller-a", "object-b") is None
    assert retrieve(db, "caller-b", "object-a") is None
    assert retrieve(db, "unregistered", "object-a") is None
    print("Both callers read their own tenant only; unknown caller received no record.")
