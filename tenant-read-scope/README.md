# Test tenant-scoped reads

Run `python3 tenant-read-scope/check.py` from the repo root. Each known synthetic identity can read its own record and cannot read the other tenant's record. An unregistered identity also receives no record. This tests app-query filtering, not an authentication service or Postgres RLS.

## Can two customers both have report 7?

Run `python3 -B tenant-read-scope/views.py` from the repository root with
Python 3.10+. A list, a detail query and a fresh CSV export all check the
signed-in person's membership in the selected org. The test removes one
of Kim's two memberships. The next export for that org has only the header.
Kim still sees the other org's report 7.

The example supplies synthetic user IDs to SQLite. In a real app, derive
the user from a verified session. An existing download needs its own access
check. [Scope reads on the server](https://getfloo.com/docs/guides/scope-customer-record-reads-by-tenant).
