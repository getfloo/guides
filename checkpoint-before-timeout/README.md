# Save a checkpoint before a sandbox time limit

Run `python3 checkpoint-before-timeout/check.py` from the repo root on macOS or Linux with Python 3. The subprocess is killed after publishing one shard and starting another. The parent recovers the first and ignores the unfinished shard. A temporary local directory is removed; no hosted sandbox runs.
