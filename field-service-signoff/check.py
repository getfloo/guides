"""Replay a local offline visit upload and detect changed evidence on the same ID."""
from hashlib import sha256
import sqlite3


def store(db, visit, signer, image):
    photo = sha256(image).hexdigest()
    with db:
        found = db.execute("SELECT signer, photo FROM visits WHERE id=?", (visit,)).fetchone()
        if found:
            if found != (signer, photo):
                raise ValueError("visit retry differs from recorded evidence")
            return "duplicate"
        db.execute("INSERT INTO visits VALUES (?, ?, ?)", (visit, signer, photo))
        return "recorded"


with sqlite3.connect(":memory:") as db:
    db.execute("CREATE TABLE visits (id TEXT PRIMARY KEY, signer TEXT, photo TEXT)")
    evidence = b"synthetic placeholder, not an actual photo"
    assert store(db, "visit-1", "demo-customer", evidence) == "recorded"
    assert store(db, "visit-1", "demo-customer", evidence) == "duplicate"
    try:
        store(db, "visit-1", "demo-customer", b"different evidence")
    except ValueError:
        pass
    else:
        raise AssertionError("changed evidence was accepted as retry")
    assert db.execute("SELECT count(*) FROM visits").fetchone() == (1,)
    print("One visit and signer reference saved; duplicate skipped; different evidence blocked.")
