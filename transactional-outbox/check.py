"""Replay after a recipient accepts an event but the sender loses the response."""
import sqlite3


def send_once(recipient, key, body):
    with recipient:
        recipient.execute("INSERT INTO inbox VALUES (?,?) ON CONFLICT DO NOTHING", (key, body))


with sqlite3.connect(":memory:") as business, sqlite3.connect(":memory:") as recipient:
    business.executescript("""
        CREATE TABLE tasks(id TEXT PRIMARY KEY);
        CREATE TABLE outbox(id TEXT PRIMARY KEY, data TEXT, sent INTEGER DEFAULT 0);
    """)
    recipient.execute("CREATE TABLE inbox(id TEXT PRIMARY KEY, data TEXT)")
    with business:
        business.execute("INSERT INTO tasks VALUES ('task-1')")
        business.execute("INSERT INTO outbox(id,data) VALUES ('confirmed-1','task-1')")
    queued = business.execute("SELECT id,data FROM outbox WHERE sent=0").fetchone()
    assert queued is not None
    send_once(recipient, *queued)
    # Transport was interrupted here, before updating the business-side receipt.
    assert business.execute("SELECT sent FROM outbox").fetchone() == (0,)
    send_once(recipient, *queued)
    with business:
        business.execute("UPDATE outbox SET sent=1 WHERE id=?", (queued[0],))
    assert recipient.execute("SELECT * FROM inbox").fetchall() == [("confirmed-1", "task-1")]
    assert business.execute("SELECT sent FROM outbox").fetchone() == (1,)
    print("Outbox survived before send, then two delivery attempts made one recipient row.")
