# Keep audit history across app rollback

Run `python3 audit-log-rollback/check.py` from the repo root. It applies an additive schema change, writes a new-format event, then uses old-style SQL for the next event. All three remain, including the new event's actor. The temporary database is removed.
