# Test concurrent assignments and missing acknowledgments on Postgres

Run from the repository root. Use Python
3.10+ and Docker. Each command starts a disposable, network-isolated Postgres
19.0 container and removes it on exit. The initial pull may need network
access. All records are synthetic. No hosted database, printer or payment service is used.

## Move an extension handoff

```bash
python3 -B assignment-checks/check.py handoff
```

A directory has already scheduled two moves for extension 412. One editor
postpones April 1 to April 8. Another tries April 15 from the same schedule
revision. Postgres reports the second session waiting on the first. An
unrelated reader still sees the committed dates. Once the first editor
commits, the stale edit fails.

| Date | Before | After |
| --- | --- | --- |
| April 7 | Employee 2 | Employee 1 |
| April 8 | Employee 2 | Employee 2 |
| May 1 | Employee 3 | Employee 3 |

[handoff.sql](handoff.sql) shrinks the second interval first, then extends
the first. Both changes and the receipt commit together. The test also
disconnects before commit, retries a committed edit, changes its payload,
tries to eliminate the whole second assignment and inserts an overlap.
One receipt remains at revision 8.

The example has one trusted directory and dates fixed by the test.
Authenticate the editor, check the scope of every retry and enforce your
effective-date policy before calling it. Every assignment writer must
lock the same extension. See the [directory guide](https://getfloo.com/docs/guides/keep-employee-directory-history).

## Recover a print job after a timeout

```bash
python3 -B assignment-checks/check.py printer
```

[print.sql](print.sql) distinguishes an expired claim from a possible
external send. Only a committed change from claimed to uncertain authorizes
one send. The first claim expires before dispatch. The old worker cannot
send. The next worker records the intent and the simulated spooler accepts
the label, but the reply is lost. The replacement worker claims job 2.

The second worker stops before sending job 2, after recording its intent.
An absent receipt leaves job 2 for review. Only a trusted receipt for the
right attempt, token, device and document revision can mark job 1 accepted.
Replaying that receipt makes no second change.

Expect one accepted submission and one uncertain job. The second local
database stands in for a printer queue that would accept duplicates. Only
the fixture knows that job 2 never reached it. Real printers differ in
whether they expose a durable reference or searchable history. Stop for
manual reconciliation if the result is unknown. A receipt does not prove
that a sheet reached the output tray. The [worker guide](https://getfloo.com/docs/guides/send-http-tasks-to-a-python-worker#twenty-printers)
covers claiming jobs with a locked head row.

## Revoke a manager during approval

```bash
python3 -B assignment-checks/check.py roster
```

In a 30-worker roster, one session removes manager 72's grant. The
approval waits for that transaction. After the removal commits, the
approval fails without a decision. A manager from another team also fails.

Restore the grant and let two managers assign overlapping shifts to
worker 30. The first wins. The other shift stays with worker 20. A shift
that starts at noon, exactly when the first ends, succeeds. Expect two
decisions. [roster.sql](roster.sql) locks the grant, checks the revision
and relies on a range exclusion constraint. Supply verified manager IDs
on the server and check worker eligibility before calling this example.
See [overlapping shifts](https://getfloo.com/docs/guides/prevent-overlapping-bookings-in-postgres#what-if-two-managers-approve-overlapping-shifts).

## Replay a payment after a seat changes hands

```bash
python3 -B assignment-checks/check.py seats
```

The five-minute hold on seat 8 started six minutes ago. Buyer 20 claims it
while buyer 10's payment waits. The late payment goes to review. A lost
connection rolls back buyer 20's first attempt. Two concurrent deliveries
then return the same decision. One seat and two receipts remain. Reusing
buyer 10's payment reference for buyer 20 raises an error.

[seats.sql](seats.sql) assumes one seller, one payment source, verified
events and Read Committed isolation. Validate the amount and order before
calling it. Keep ticket delivery separate and deduplicate it by payment ID.
The example records no real charge, refund or delivery.
See [seat holds](https://getfloo.com/docs/guides/test-concurrent-reservations-in-postgres#late-payment).

## Can one customer take every export worker?

From a new directory with Python 3.10+ and Docker, run the local replay.

```bash
git clone https://github.com/getfloo/guides.git export-replay &&
cd export-replay &&
python3 -B assignment-checks/exports.py
```

```text
job locks: A1 A2, customer leases: A1 B1, third claim empty
A1 reclaimed, one result after rollback and retry, A2 next
```

[exports.py](exports.py) holds one transaction open while a second
session claims work. Both customers have a job numbered 1. With job
locks alone, A takes both workers. [exports.sql](exports.sql) locks a
customer first and saves a ten-tick lease before work starts. A sequence
gives each claim a different number. Swapping live numbers fails, even
for the same job number. An expired worker loses the right to publish.
After a simulated rollback the replacement saves one result. Retrying
cannot overwrite it.

Use short READ COMMITTED transactions and route every claim and publication
through the same functions. The synthetic ticks stand in for a trusted
clock checked under the lock. The workers are trusted. The lease number
is no substitute for checking who can request or download an export.
A stalled worker can still consume CPU after expiry. Choose a retry limit
and move repeated failures aside before they block that customer's next
job. This test covers database writes only.

**Agent prompt** · Run the export replay locally. Add a third customer
with job 1. Prove three live leases can coexist and a fourth claim is
empty. Keep the wrong-customer and rollback checks.
