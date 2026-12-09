"""Run a department-scoped approval using synthetic member identities."""
import sqlite3


def approve(db, reviewer, request):
    with db:
        changed = db.execute("""
            UPDATE request SET status='approved', approved_by=?
            WHERE id=? AND status='pending'
              AND EXISTS (SELECT 1 FROM member
                          WHERE id=? AND role='manager' AND dept=request.dept)
        """, (reviewer, request, reviewer)).rowcount
    return changed == 1


with sqlite3.connect(":memory:") as db:
    db.executescript("""
        CREATE TABLE member (id TEXT PRIMARY KEY, dept TEXT, role TEXT);
        INSERT INTO member VALUES ('sam','a','employee'),('dev','b','manager'),('lee','a','manager');
        CREATE TABLE request (id TEXT PRIMARY KEY, dept TEXT, status TEXT, approved_by TEXT);
        INSERT INTO request VALUES ('equipment-1','a','pending',NULL);
    """)
    assert not approve(db, "sam", "equipment-1")
    assert not approve(db, "dev", "equipment-1")
    assert approve(db, "lee", "equipment-1")
    assert not approve(db, "lee", "equipment-1")
    assert db.execute("SELECT status,approved_by FROM request").fetchone() == ("approved", "lee")
    print("Only the same-department manager could approve; retry did not rewrite the decision.")
