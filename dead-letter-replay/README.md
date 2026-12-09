# Replay a dead-letter file safely

Run `python3 dead-letter-replay/check.py` from the repo root. Expect one new event, two quarantined lines, no duplicates when replayed, and a batch reversal that preserves the original event. All data is synthetic and scoped to a temporary directory and an in-memory database.
