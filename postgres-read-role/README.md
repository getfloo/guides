# Verify a scoped read-only Postgres role

With Docker running, run `bash postgres-read-role/check.sh` from the repo root. The separate reporting login can read the allowed table; its UPDATE and unrelated schema read fail with SQLSTATE 42501. The isolated Postgres 17 container, volume and scratch files are removed.

## Can a reporting login read a column outside its approved tables?

From the repository root use Python 3.10+ and Docker.

```bash
python3 -B postgres-read-role/audit.py
```

A dedicated Postgres login can read balances and returns. An inherited column grant also exposes the ID in a private notes table. A table-level SELECT check misses that grant. The script detects it with [has_any_column_privilege](https://www.postgresql.org/docs/17/functions-info.html#FUNCTIONS-INFO-ACCESS-TABLE), removes the old membership, then probes the actual login. Only two relations in the reports schema pass. Updates and direct access to the notes ID fail.

The simulated service maps each report to fixed SQL and uses a separate recorder login. Its successful response requires an audit commit. Read the reviewer output as request ID, report, decision and rows ready.

| Request | Expected outcome |
| --- | --- |
| 1 and 2 | One row from each approved table |
| 3 | Unknown report refused before SQL |
| 4 | Recorder lacks INSERT. No receipt and no row released |
| 5 and 6 | Removed returns grant denied. Balances still readable |
| 7 | A disabled database login cannot start a fresh session |

Use a separate alarm for missing receipts. These records describe service decisions. They cannot prove delivery, reconstruct direct SQL, or survive a database owner deleting them. The fixture assumes a verified consumer, stores no key, and tests only the named schema and fixed queries. Check executable functions, other schemas, inherited roles and existing connections separately. The isolated local Postgres 17 container uses synthetic records and is removed on exit.

## Can I reproduce the same masked CSV after a contact correction?

Run from the repository root with Docker and Python 3.10+.

```bash
python3 -B postgres-read-role/cohort.py
```

The analyst reads a fixed two-row batch. Support reads a corrected email from the live table. A new customer arrives with an earlier join date and an order count changes. Both exports still have SHA-256 `4b5cbeb1716b871bcb13cccddc9a126214969cc501bd6574f059192d2e75e7a7`.

Four queries must return SQLSTATE 42501. Support cannot read orders. The analyst cannot read contacts, edit the batch or export again after revocation. This tests real local Postgres 19.0 logins with synthetic rows in a disposable container. Support can read the email column across the table. Case-level access needs its own rule. Masking one column does not anonymize a report.
