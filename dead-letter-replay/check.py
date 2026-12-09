"""Validate a dead-letter JSONL file, commit accepted events, and undo a batch."""
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory


def replay(path, db, batch):
    quarantine = []
    with db:
        for line_no, line in enumerate(path.read_text().splitlines(), 1):
            try:
                event = json.loads(line)
                if (not isinstance(event, dict) or not isinstance(event.get("id"), str)
                        or not event["id"] or type(event.get("delta")) is not int):
                    raise ValueError("expected a nonempty id and integer delta")
            except ValueError as exc:
                quarantine.append((line_no, str(exc)))
                continue
            db.execute("INSERT INTO ledger VALUES (?, ?, ?) ON CONFLICT(id) DO NOTHING",
                       (event["id"], event["delta"], batch))
    return quarantine


with TemporaryDirectory() as temp, sqlite3.connect(":memory:") as db:
    path = Path(temp) / "dead-letter.jsonl"
    path.write_text('{"id":"a","delta":2}\n{"id":"b","delta":"bad"}\n{broken\n'
                    '{"id":"a","delta":2}\n{"id":"existing","delta":9}\n')
    db.execute("CREATE TABLE ledger(id TEXT PRIMARY KEY, delta INTEGER, batch TEXT)")
    db.execute("INSERT INTO ledger VALUES ('existing', 9, 'original')")
    db.commit()
    for _ in range(2):
        assert [line for line, _ in replay(path, db, "replay-1")] == [2, 3]
        assert db.execute("SELECT id, delta FROM ledger ORDER BY id").fetchall() == [
            ("a", 2), ("existing", 9)]
    with db:
        db.execute("DELETE FROM ledger WHERE batch = ?", ("replay-1",))
    assert db.execute("SELECT * FROM ledger").fetchall() == [("existing", 9, "original")]
    print("Applied one event, quarantined lines 2 and 3, and reversed only replay-1.")
