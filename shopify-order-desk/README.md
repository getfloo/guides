# Can two pickers take the same short order?

Order 42 needs six units. East can allocate four. Two people open the two-unit shortage and click Claim. A third person works at West.

Run from the repository root with Docker and Python 3.10 or newer.

```bash
python3 -B shopify-order-desk/check.py
```

Expect the following after the Postgres version.

```text
Location checks passed. Order 42 needs 6, can pick 4, short 2.
ROLLBACK second picker waited, owner bea
COMMIT second picker waited, owner alex
Restock committed while the old claim waited. Refresh required.
PASS: retry kept stock unchanged, restock closed the task, new shortage unclaimed
```

The [local harness](check.py) uses the [pinned Postgres 17 image](../field-checks/db.py) and [two-session helpers](../field-checks/kits.py). Docker may pull the image. The disposable container has networking disabled. The test observes each lock wait through `pg_blocking_pids` before allowing the other transaction to finish.

[desk.sql](desk.sql) checks a current location grant, locks the order and compares the version on the picker’s screen with the committed row. Claiming assigns responsibility. It never subtracts units. Repeating the winning request returns the same owner. Revoking the other picker’s location hides the row and blocks a direct claim.

A restock clears the owner. The old claim must refresh even if the same person owned the earlier shortage. A late snapshot and a duplicate leave the desk empty. A new shortage for the same line starts unassigned.

## What the application supplies

- One synthetic shop with one line per order. Use shop, location, order and line identifiers in every key and grant check for a multi-shop app.
- Simulated staff identities passed by the server. Derive them from the verified session in a real app. Clients must never receive direct table access. When removing a picker with open assignments, route their work back to a supervisor.
- A local ordered snapshot version and a quantity that the warehouse can allocate to this order. Serialize reads per line before assigning versions. A delivery ID cannot tell you which inventory snapshot is newer.
- Read-only store integration. This fixture makes no Shopify requests and tests neither hosted sign-in nor a scheduler.

See [Host a private Shopify order and stock exception queue](https://getfloo.com/docs/guides/review-shopify-order-exceptions).
