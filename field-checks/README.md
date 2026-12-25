# What happens when two field teams need the same record or piece of equipment?

Run from the repository root with Python 3.10+ and Docker. Docker may fetch the pinned Postgres 17 image. Each script creates a disposable database with networking disabled and removes it on exit. The data is synthetic.

## Recover a photo after a lost response

```bash
python3 -B field-checks/photos.py
```

1. A photo reaches a temporary directory before the database commit. The visit has zero published photos. Retry with the same bytes.
2. Postgres commits revision 1 but the phone misses the response. Another photo becomes revision 2. Retrying operation 41 returns the original receipt for revision 1 and leaves revision 2 current.
3. Reusing the operation ID with different bytes or a different base revision conflicts. A new operation based on an old revision also fails.
4. The test deliberately damages the current file, then removes it. Both reads require repair. Restoring the original bytes allows the existing operation to replay. The history still has exactly two rows.

This local check assumes one authorized owner, one visit and a single writer to the file directory. The object store and Postgres commit separately. For a real [offline inspection](https://getfloo.com/docs/guides/review-inspection-photos-with-retention#missing-photo), bind each receipt to the authenticated project, actor and visit. Recheck current permissions and retention before replay or repair. Use immutable object versions, verify the bytes and serve the verified version. Never recreate evidence removed under a deletion policy. Keep unreferenced uploads private until reconciliation.

## Reserve a whole kit

```bash
python3 -B field-checks/kits.py
```

Desk A needs items 2 and 3. Desk B needs items 1 and 2. Both request the same camera. The script waits for Postgres to show that A blocks B before deciding the first transaction.

- When A commits, B's single insert fails with SQLSTATE 23505 on the [active-loan index](https://getfloo.com/docs/guides/test-concurrent-reservations-in-postgres#old-return). Item 1 stays free.
- When A rolls back, B gets both items. Item 3 stays free.

Use a single multi-row insert with sorted item IDs. A per-row conflict skip can leave a partial kit. Collect approvals before checkout, then notify the borrower only after commit. This models an immediate checkout. For future intervals use a [time-range exclusion constraint](https://getfloo.com/docs/guides/prevent-overlapping-bookings-in-postgres).
