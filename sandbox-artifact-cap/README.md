# Bound sandbox artifact bytes

Run `python3 sandbox-artifact-cap/check.py` from the repo root with Python 3.8+. The replay keeps 3072 bytes and rejects a write over a 4096-byte limit. The partial file and temporary directory are deleted. The result measures file bytes, not a hosted disk quota.
