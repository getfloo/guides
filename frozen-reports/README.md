# Reproduce a report while the inputs change

Run any command from the repository root with Python 3.10+ and Docker.
Each uses synthetic rows in a disposable, network-isolated Postgres 17
container. No hosted preview, payment, rate feed or scheduler runs.

## Count cases neither run finished

```sh
python3 -B frozen-reports/check.py cases
```

[Compare the same experiment](https://getfloo.com/docs/guides/compare-frozen-experiment-results)
on a fixed list of four equally weighted cases. The candidate improves
by five on the only paired case. One case has no score from either run.
At the limits of the 0 to 100 scale, the mean change across all four
ranges from −46.25 to +53.75. These bounds describe possible completions.
The test rejects changes to the suite or metric and checks that late
scores cannot replace the published pair.

## File during a rate correction

```sh
python3 -B frozen-reports/check.py filing
```

[Pin the rate](https://getfloo.com/docs/guides/reproduce-a-filed-expense-report)
when a report starts. Two connections use Read Committed. A correction
recorded at 11:59 commits between lines of a noon filing. The pinned
rate gives 22.12. A later timestamp lookup gives 24.12. The test uses
one pair, one effective date, immutable input lines and fixed timestamps.
A retry uses the same report ID. A changed submission needs a new ID.

## Preserve approval history in a preview

```sh
python3 -B frozen-reports/check.py approval
```

[Test the recorder login](https://getfloo.com/docs/guides/approve-equipment-requests-by-department)
against a second local database created with `TEMPLATE`. The migration
rejects the wrong database and a missing marker. A failed migration
rolls back. The next one requires a reason for new receipts, preserves
the old receipt and leaves the original schema and rows unchanged.
The recorder can insert revision 3 once. Reads, updates, deletes and
truncation fail. An insert grant still permits fabricated entries.
The app must verify each decision. A database owner can change grants.
Only run this contract step after all writers supply reasons.

## Split an export across connections

```sh
python3 -B frozen-reports/check.py parallel
```

[Run a daily export](https://getfloo.com/docs/guides/run-a-nightly-sync-next-to-a-dashboard)
with one coordinator and two readers. A fourth connection moves 50 cents
between two rows. Both workers import the same
[Postgres snapshot](https://www.postgresql.org/docs/17/functions-admin.html#FUNCTIONS-SNAPSHOT-SYNCHRONIZATION)
before the coordinator closes. Their rows total 300. Pairing the old
first row with a fresh second row gives 350. A worker joining after
the coordinator commits cannot import that snapshot. Start a fresh
batch if the original snapshot is unavailable.
