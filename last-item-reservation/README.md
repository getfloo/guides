# Reserve the last item without overselling

With Docker running, run `bash last-item-reservation/check.sh` at the repo root.
Two live PostgreSQL connections compete for one item. The check verifies that
the second session waits on the first session's lock before it commits. Expect
one reservation and zero units left. The loser inserts nothing.

The temporary PostgreSQL 17 container has no network or published ports.
The script removes it, its volume, and temporary files. It does not start a
hosted service or initiate payments.
