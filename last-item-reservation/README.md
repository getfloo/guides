# Reserve the last item without overselling

With Docker running, run `bash last-item-reservation/check.sh` at the repo root.
Two live PostgreSQL connections compete for one item. The check verifies that
the second session waits on the first session's lock before it commits. Expect
one reservation and zero units left. The loser inserts nothing.

The temporary PostgreSQL 17 container has no network or published ports.
The script removes it, its volume, and temporary files. It does not start a
hosted service or initiate payments.

## Can two agents reserve the last unit on separate copies?

Both can succeed on their own copy. Run the conditional reservation again on the shared database to decide the sale.

With Docker and Python 3.10+ in a fresh directory, run

```bash
git clone https://github.com/getfloo/guides.git stock-check
cd stock-check
python3 -B last-item-reservation/parallel.py
```

```text
Copies: A and B each reserved one. Shop still has one.
Shop: B waited for A. Only A reserved the last item.
Recovery: A restored, C kept. Retrying A left one unit available.
```

The [test](parallel.py) runs [the same statement](reserve.sql) on two local restores and a shared shop. It checks that B is blocked by A before committing A. The app then loses A’s receipt in a known accidental deletion. Stock was never released. After a two-unit restock and sale C, the test reads A from a pre-deletion dump and inserts only the missing receipt.

A retry after restocking can reach the decrement again. The unique request ID makes that statement fail with SQLSTATE `23505`, rolling the decrement back. Read the saved receipt before reporting success. A real shop must also check cancellations, releases and payment state before [restoring a row](https://getfloo.com/docs/guides/recover-one-postgres-order).

The script uses one disposable Postgres 19.0 container without networking or published ports. The copies use `pg_dump` and separate databases. No hosted API, payment, pause or point-in-time restore runs.

**Agent prompt**

> Run the local test. Show me which session waited, the winning ID and the remaining stock after the retry. Explain why the rehearsal result alone cannot authorize a shipment.
