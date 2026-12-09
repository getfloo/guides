# Show data refreshed by a scheduled job

With Docker running, execute `python3 nightly-dashboard-sync/check.py` from the repo root. A loopback dashboard reads the same isolated Postgres table that a synthetic job updates. The response changes from 2 to 7, and Docker resources are removed. No scheduler or hosted service is used.
