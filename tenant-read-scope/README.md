# Test tenant-scoped reads

Run `python3 tenant-read-scope/check.py` from the repo root. Each known synthetic identity can read its own record and cannot read the other tenant's record. An unregistered identity also receives no record. This tests app-query filtering, not an authentication service or Postgres RLS.
