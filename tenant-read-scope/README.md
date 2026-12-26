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

## Does a separate database login remove a former member’s access?

A copy can keep a membership row after the source removes it. Check the reviewer’s current access separately.

Run these commands from a fresh directory with Git, Docker, Python 3.10+ and the [Floo CLI](https://getfloo.com/docs/guides/install).

```bash
git clone https://github.com/getfloo/guides.git customer-check
cd customer-check
python3 -B tenant-read-scope/preview.py --cli
```

Omit `--cli` to run the database checks alone.

```text
WIDGET: shop 6, review 7, sibling 8. Six cross-database connections denied.
Local API: dev returned 6. The explicit copy ID returned 7.
Removing Kim in the shop left both copies readable. Removing Kim there hid both rows.
```

- [Database test](preview.py). One disposable PostgreSQL 19.0 container has no external network or published port. Three databases use separate logins with generated passwords. Only the assigned database grants each login `CONNECT`. The reader can query Kim’s fixed reporting view. It cannot read or change the underlying stock table. A second customer has 90 units of the same SKU.
- [CLI test](query_target.py). The installed CLI uses a temporary profile and a synthetic key. A loopback server accepts one fixed inventory query and routes it to the local database chosen by the request. Check that the first request has no copy ID and the second carries the expected ID.
- **Limits**. Local database templates model two copies. The reporting view represents one person. A real app resolves identity from a verified session and checks current membership. This test does not exercise hosted sign-in, a hosted branch or a hosted API.

**Agent prompt**

> Run the inventory test. Show which database each query reached. Explain why the copied report still works after the source removes Kim and how to stop serving it.
