# Skip an overlapping scheduled run

Run `python3 cron-no-overlap/check.py` from the repo root with Python 3.11+. Expect one commit, one skipped overlap, and no duplicate on retry. The temporary SQLite file is removed. In production, put the lock in a database shared by your workers.
