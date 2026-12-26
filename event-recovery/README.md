# Which event did the app miss?

Use Python 3.10+ and Docker. From the repository root run one case at a time. Each starts a new network-isolated Postgres 17 container with synthetic data, publishes no ports and removes the container on exit. The first run can download the pinned image.

## Refresh a customer chart

```bash
python3 -B event-recovery/check.py rollup
```

The worker captures a daily count of one. A second event commits before the worker publishes. The old revision cannot clear the new work. A rollback leaves the refresh due. A retry publishes two once.

Moving both events to day 2 marks both days dirty. Replacing the old count with zero matters. A GROUP BY over only days with rows would leave a stale total of two. The second customer stays at one.

[rollup.sql](rollup.sql) uses one marker per customer and day. It retains each revision even when the day empties. This small test covers correctness. The marker serializes writers on a hot day. Measure contention before choosing this layout. Publish a separate complete revision if the chart needs a consistent multi-day view during refresh.

## Fill a gap without moving a parcel backward

```bash
python3 -B event-recovery/check.py delivery
```

The carrier supplies complete status snapshots with contiguous positions starting at 1 per shipment leg. Position 3 holds the shipment lock while 2 waits. The customer sees delivered at 3, but the complete history stops at 1. When 2 arrives the history advances through 3. Losing the reply to 3 and retrying it creates no extra receipt.

[delivery.sql](delivery.sql) rejects two conflicting retries and keeps the new carrier's state when an old leg sends another message. It assumes one shipment and two trusted legs. In a real service verify the sender and assigned leg first. Compare the full payload and bound the catch-up loop for long gaps. If a carrier sends only changes, withhold derived state until missing changes arrive.

## Resume a consumer after a database rewind

```bash
python3 -B event-recovery/check.py rewind
```

A fixed source history has amounts 20 and 5. A second history has 20 and 8. Both end at position 2. Asking for positions above 2 returns nothing. Rebuild a disposable chart from a verified snapshot and switch its total, position and history ID together. A failed switch leaves 25 visible. The committed switch shows 28. The old worker's next event is refused. A new amount of 2 applied twice leaves 30.

[consumer.sql](consumer.sql) keeps a single chart outside the source databases. This example uses [local database templates](https://www.postgresql.org/docs/17/sql-createdatabase.html) and a paused source during the rebuild. It does not run a provider restore, measure recovery time or decide whether an external order really happened. Reconcile irreversible actions separately. In a live system use a durable coordinator to assign a fresh history ID and verify the chosen source before resuming consumers.
