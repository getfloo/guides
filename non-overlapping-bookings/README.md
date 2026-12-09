# Reject overlapping room bookings in Postgres

With Docker running, run from the cloned repo root:

```bash
bash non-overlapping-bookings/check.sh
```

The script keeps one booking transaction open, verifies that the second
session waits, then commits the first. The second insert fails with SQLSTATE
`23P01`. An adjacent slot for the same room and an overlapping slot for another
room both succeed. The example uses half-open time ranges `[start, end)`.

The temporary PostgreSQL 17 container has no network or published ports.
The script removes the container, volume, and temporary files on exit. It
does not deploy a service or use a hosted database.
