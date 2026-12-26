# Test which records a customer can use

Run from the repository root with Docker and Python 3.10+. Each command
removes its network-isolated Postgres 17 container. The setup downloads
dependencies if needed. The rows, coordinates and signed events are
synthetic. No hosted database, Stripe API or payment is involved.

## Resume a directory page

```sh
python3 -B customer-access/check.py directory
```

[Compare Swedish and German order](https://getfloo.com/docs/guides/keep-employee-directory-history)
with a frozen list. Swedish starts with employees 1 and 2, German with
2 and 3. A rename moves employee 1 but the Swedish continuation still
returns only 3. Reader, team, locale and expiry are checked on a new
connection. Rotate the membership version when access changes. Removing
and readmitting the same reader must not revive the old list.

The fixture uses a fixed token and clock. Use server-generated snapshot
IDs, the server clock and a verified identity. Each list here contains
one whole team. Bind any extra filters and permissions to the snapshot
and purge expired data separately.

## Choose a store on a shared edge

```sh
python3 -B customer-access/check.py zones
```

[Match a delivery point](https://getfloo.com/docs/guides/match-addresses-to-delivery-zones)
with PostGIS. The Dockerfile installs PostGIS 3 for a pinned Postgres base.
The package revision depends on the repository at build time.

The first order locks store 1. A second waits, then takes the last unit
at store 2. A closed store with better priority keeps all nine units.
Retrying the first order returns store 1. A new address under the same
order number and a third order after sellout both fail. The test uses one
catalog item, one trusted order namespace and fixed zone boundaries. A
real dispatcher must check access to the order before returning a route.

## Verify subscription events

```sh
uv run --no-project --with stripe==9.12.0 python -B customer-access/check.py subscription
```

[Reconcile paid access](https://getfloo.com/docs/guides/reconcile-subscription-access-after-missed-webhooks)
with the Stripe Python SDK and a fresh local signing secret. Five valid
deliveries leave four receipts after a lost reply. A changed body and
expired signature fail before deduplication. A full refund closes access.
An older paid event and two stale worker results cannot reopen it. A
failed renewal grants no new period.

This fixture uses one subscription per customer. A counter ahead of the
last processed value queues work. An event receipt and the counter change
commit together. The indexed customer mapping is synthetic. Provider
reads are fixed tuples, including the current invoice, refund and plan
facts. The demo uses a ten-minute freshness rule and no grace period.
Verify the signed-in customer's membership separately. No HTTP endpoint,
live Stripe object or scheduler is tested.
