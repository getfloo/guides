# Retry a nightly supplier feed without duplicating stock

From the repo root, run with Python 3:

```bash
python3 supplier-sync/check.py
```

Expected: an interrupted write leaves the original rows and cursor; a retry,
repeated page, and stale rows leave two SKUs, WIDGET=8, GADGET=2, and cursor=done.
This uses synthetic rows and a temporary SQLite database. It does not call a
supplier, use a Floo deployment, or run against Postgres. The database is removed
on exit.
