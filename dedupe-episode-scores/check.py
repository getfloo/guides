"""Submit duplicate episode outcomes concurrently and advance the score only once."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory


def submit(dbfile, episode, score):
    with sqlite3.connect(dbfile, timeout=5) as db:
        return db.execute("INSERT INTO accepted VALUES (?, ?) ON CONFLICT DO NOTHING",
                          (episode, score)).rowcount


with TemporaryDirectory() as scratch:
    path = Path(scratch) / "scores.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE accepted (episode TEXT PRIMARY KEY, score INT)")
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(submit, path, name, score)
                   for name, score in (("a", 2), ("a", 2), ("b", 7))]
        assert sum(f.result() for f in futures) == 2
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT count(*), sum(score) FROM accepted").fetchone() == (2, 9)
print("Three deliveries produced two accepted episode rows and total score 9.")
