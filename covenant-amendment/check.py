"""Evaluate synthetic covenant observations using terms effective on each observation date."""
from datetime import date
import sqlite3

with sqlite3.connect(":memory:") as db:
    db.executescript("""
        CREATE TABLE terms(version INT PRIMARY KEY, starts TEXT UNIQUE, maximum INT);
        INSERT INTO terms VALUES (1, '2026-01-01', 300);
        CREATE TABLE observations(as_of TEXT PRIMARY KEY, ratio_hundredths INT);
        INSERT INTO observations VALUES ('2026-06-30', 315), ('2026-07-01', 315);
    """)

    def check(as_of):
        date.fromisoformat(as_of)
        version, maximum, actual = db.execute("""
            SELECT t.version, t.maximum, o.ratio_hundredths FROM observations o
            JOIN terms t ON t.starts = (SELECT max(starts) FROM terms WHERE starts <= o.as_of)
            WHERE o.as_of = ?
        """, (as_of,)).fetchone()
        return version, actual <= maximum

    before = check("2026-06-30")
    assert before == (1, False)
    db.execute("INSERT INTO terms VALUES (2, '2026-07-01', 350)")
    assert check("2026-06-30") == before
    assert check("2026-07-01") == (2, True)
    print("June 30 stayed failing under v1; July 1 passed under v2 using the same ratio.")
