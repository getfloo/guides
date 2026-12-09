"""Test invite expiration separately from an accepted member's status."""
import sqlite3

with sqlite3.connect(":memory:") as db:
    db.executescript("""
        CREATE TABLE invite (id TEXT PRIMARY KEY, person TEXT, expires INT, accepted INT);
        CREATE TABLE member (person TEXT PRIMARY KEY);
        INSERT INTO invite VALUES ('expired','a',10,NULL), ('ready','b',30,NULL);
    """)

    def accept(invite, now):
        with db:
            person, expires, accepted = db.execute(
                "SELECT person,expires,accepted FROM invite WHERE id=?", (invite,)).fetchone()
            if accepted is not None:
                return "already used"
            if now >= expires:
                return "expired"
            db.execute("INSERT INTO member VALUES (?) ON CONFLICT DO NOTHING", (person,))
            db.execute("UPDATE invite SET accepted=? WHERE id=?", (now, invite))
            return "accepted"

    assert accept("expired", 10) == "expired"
    assert accept("ready", 20) == "accepted"
    assert accept("ready", 31) == "already used"
    assert db.execute("SELECT person FROM member").fetchall() == [("b",)]
    print("Expired pending invite denied; accepted membership survived link expiration.")
