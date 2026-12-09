# Probe rollback after a failed release

Run `python3 rollback-after-failing-release/check.py` from the repo root. A local synthetic revision returns 500. Switching back recovers the previously written record and accepts a new one in the same temporary database. No real release or rollback happens.
