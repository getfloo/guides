"""Apply a reviewer decision only to the revision it actually reviewed."""
import sqlite3

with sqlite3.connect(":memory:") as db:
    db.executescript("""
        CREATE TABLE memo(id TEXT PRIMARY KEY, revision INT, state TEXT);
        INSERT INTO memo VALUES('synthetic-1',1,'pending');
        CREATE TABLE decisions(memo TEXT, revision INT, reviewer TEXT);
    """)

    def decide(version):
        with db:
            updated = db.execute(
                "UPDATE memo SET state='approved' WHERE id='synthetic-1' AND revision=? AND state='pending'",
                (version,),
            ).rowcount
            if updated:
                db.execute("INSERT INTO decisions VALUES ('synthetic-1',?,'test-reviewer')",(version,))
        return updated == 1

    db.execute("UPDATE memo SET revision=2 WHERE id='synthetic-1'")
    assert not decide(1)
    assert decide(2)
    assert not decide(2)
    assert db.execute("SELECT revision FROM decisions").fetchall() == [(2,)]
print("The stale revision could not be approved; one decision recorded for the current revision.")
