# Verify a Postgres change before reopening writes

Run from the repository root with Python 3.10+ and Docker. The first run
can download pinned Postgres images. Each command checks the running server
version, uses synthetic data inside isolated containers and removes them.
These local checks use an administrator role. Test the permissions and
extensions of the intended destination separately.

## Who blocked checkout?

```bash
python3 -B postgres-operations/check.py index
```

One checkout inserts an order without committing. A concurrent index build
waits for that writer. A second checkout tries the same order ID and waits
for the same writer. The check inspects blocking PIDs before releasing the
writer. Expect two committed rows and a valid index. This proves lock
direction in [the checkout example](https://getfloo.com/docs/guides/fail-a-blocking-postgres-migration-fast#checkout-blocker).
It says nothing about build time or throughput on a large table.

## Can a restored app still search and write?

```bash
python3 -B postgres-operations/check.py upgrade
```

A logical export from Postgres 17.11 goes into a separate 19.0 database.
The closest text match belongs to another customer. The filtered pg_trgm
search must return row 1 on both servers. The first target insert must get
ID 3, change the target result to 3 and leave the source at 1.

The local timer covers the dump through verification of that write. It
excludes draining writers, starting servers and switching traffic. See the
[cutover checklist](https://getfloo.com/docs/guides/test-postgres-extensions-across-a-major-upgrade#write-pause).

## Which schemas still need work?

```bash
python3 -B postgres-operations/check.py rollout
```

[rollout.sql](rollout.sql) creates 600 schemas and one fixed migration.
Schema 317 disconnects before commit. The caller discards the successful
reply for 318. Only 317 needs another change. After all 600 match, the
fixture changes schema 42 from text to varchar. The release check catches
the mismatch even though its ledger still reports success.
The check covers an ordinary nullable text column with no default.
Use a separate protocol for concurrent index builds.

## What did the original report say?

```bash
python3 -B postgres-operations/check.py history
```

[history.sql](history.sql) moves the effective date of one management
change from April 1 to April 8. An April 4 export for April 2 still shows
manager 30. With the correction known on April 10, April 2 shows 10,
April 8 shows 30 and May 1 shows 40. The fixture assumes one event per
employee per effective day and increasing source revisions per event.
