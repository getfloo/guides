# Import a CSV into Postgres without duplicating orders

With Docker running, run `bash csv-postgres-staging/check.sh` at the repo root.
It streams synthetic CSV rows into a temporary staging table, keeps invalid
rows in a reject table, and runs the same import twice. Expect two orders and
two rejects. A change to a quantity under an existing immutable order ID
fails and leaves those rows unchanged.

The script starts an isolated PostgreSQL 17 container with no network or
published ports, and removes it and its volume afterward. It does not use a
Floo database. The checked-in CSV is intentionally small; use the same
`COPY FROM STDIN` mechanism for large files.
