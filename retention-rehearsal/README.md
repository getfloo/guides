# Check a recovery before reopening writes

Run each command at the repository root with Python 3.10+ and Docker.
Each starts and removes a network-isolated Postgres 17 container. The
checks use synthetic records. They need no API key or hosted database.

## Finish an interrupted detach

```bash
python3 -B retention-rehearsal/check.py detach
```

An old reader holds a transaction. Once Postgres reports that reader
blocking the second phase of [the detach](https://getfloo.com/docs/guides/expire-a-month-of-meter-readings),
the test cancels its own DDL and checks SQLSTATE 57014. A new reading
commits while the detach remains pending. After the reader commits,
`FINALIZE` leaves 9 units in the parent and 7 in the detached table.
This tests two rows, with one maintenance session. No table is dropped.

## Keep a deleted customer out

```bash
python3 -B retention-rehearsal/check.py deletion
```

A logical dump restores two orders into a separate local database.
[Selective recovery](https://getfloo.com/docs/guides/backups#deletion-checkpoint)
reads from that copy. In the original, removal marks customer 7 while
the repair waits for the same customer row. Once removal commits, the
repair skips 101 and writes only order 102 and its item. A second pass
inserts nothing. Both orders still exist in the disconnected copy.

The original retains a permanent eligibility record for each customer.
All writers must lock that row and check eligibility. This test covers
an empty destination and an identical retry. Reconcile conflicting live
orders separately. A full rewind needs a deletion record outside the
rewound database. File and backup deletion are separate operations.

## Match orders to reservations

```bash
python3 -B retention-rehearsal/check.py pair
```

Two apps have separate [copy windows](https://getfloo.com/docs/api-reference/managed-services/get-postgres-copy-window).
The test checks synthetic window responses for both prod databases,
then selects revisions by fixture timestamp in two local databases.
A known receipt requires revision 2 of order 101 with three pens.

| UTC | Sales | Warehouse | Result |
| --- | --- | --- | --- |
| 11:15 | 1 | 1 | Both precede the required revision |
| 11:30 | 2 | 1 | Only sales has committed the change |
| 11:32 | 2 | 2 | Both match the receipt |

The test also rejects an extra unit. It models one reservation per
single-item order. Check all affected lines and cancellations before
[copying an order back](https://getfloo.com/docs/guides/recover-one-postgres-order).
The timestamps model commit order. No hosted restore or copy request runs.
