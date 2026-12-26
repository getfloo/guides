# Recover a committed write when the reply goes missing

Run a command from the repository root with Python 3.10+ and Docker.
Each starts and removes a network-isolated Postgres 17 container.
Everything uses synthetic data. No payment, hosted database, agent
or warehouse service runs.

## Retry a transfer in flight

```sh
python3 -B replay-receipts/check.py wallet
```

[Reconcile wallet credits](https://getfloo.com/docs/guides/reconcile-wallet-transfers-in-postgres)
with an independent list of successful requests. Two sessions submit
the same 250 points. The test observes one waiting on the other, discards
the first reply and verifies balances of 750 and 250. A changed amount
or destination conflicts. Another ledger can use the same request number.

Deleting both legs from the export leaves its sum at zero. Comparing
expected and exported rows in both directions with `EXCEPT ALL` finds
two missing legs. The list here is fixed test data. In an app, verify
access before replay and keep the same ID until the outcome is known.

## Lose a connector acknowledgement

```sh
python3 -B replay-receipts/check.py connector
```

[Recover the warehouse checkpoint](https://getfloo.com/docs/guides/resume-a-warehouse-connector-after-an-outage)
with two databases in one cluster. One ordered reader peeks one
transaction using `test_decoding`. A rollback leaves no progress. After
commit, the same events arrive again. Their total stays 9. The reader
consumes through the first commit only. A later transaction brings the
total to 15. Reusing an event ID with different units aborts the batch.

The [slot functions](https://www.postgresql.org/docs/17/functions-admin.html#FUNCTIONS-REPLICATION)
stand in for acknowledgement. The parser only accepts these two integer
columns. This checks a missed acknowledgement in a short local run.
Verify plugin access, retention and catch-up with your own provider.

## Apply only the reviewed prices

```sh
python3 -B replay-receipts/check.py branch
```

[Rehearse on a database copy](https://getfloo.com/docs/guides/postgres-for-agents)
using a second local database created with `TEMPLATE`. Two proposed
prices carry their original revisions. A concurrent repricing of one
item aborts the whole batch. A new review keeps the first edit alone.
Its price becomes 110 and its stock stays at 9. A retry cannot repeat
the edit or change its terms. Every source price change must increase
the revision. The fixture trusts the reviewed input and simulates approval.

The [Floo Postgres model](https://getfloo.com/docs/guides/hybrid-postgres#pricing)
assumes 2.80 credits of other usage on one full-month service and one
`small` copy awake at its CPU floor. At 0.01875 credits per hour, 2 and
24 hours add 0 and 0.25 credits respectively above the 3-credit minimum.
This excludes sleep, higher CPU use, other services and the plan fee.
