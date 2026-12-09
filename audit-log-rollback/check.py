"""Append audit events before and after reverting application code."""
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as temp:
    path = Path(temp) / "audit.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE audit(seq INTEGER PRIMARY KEY, kind TEXT, body TEXT)")
        db.execute("INSERT INTO audit(kind,body) VALUES (?,?)",
                   ("approved", json.dumps({"request": "A"})))
        db.execute("ALTER TABLE audit ADD COLUMN actor TEXT")
        db.execute("INSERT INTO audit(kind,body,actor) VALUES (?,?,?)",
                   ("reviewed", json.dumps({"request": "B"}), "reviewer"))
    with sqlite3.connect(path) as old_release:
        old_release.execute("INSERT INTO audit(kind,body) VALUES (?,?)",
                            ("approved", json.dumps({"request": "C"})))
        assert old_release.execute("SELECT kind FROM audit ORDER BY seq").fetchall() == [
            ("approved",), ("reviewed",), ("approved",)]
    with sqlite3.connect(path) as current:
        rows = current.execute("SELECT seq, actor FROM audit ORDER BY seq").fetchall()
        assert rows == [(1, None), (2, "reviewer"), (3, None)]
    print("Old app code appended after rollback; newer audit metadata stayed intact.")
