# Postgres migration lock timeout

With Docker and Bash installed, run `bash postgres-migration-lock-timeout/check.sh` from the repo root. A temporary Postgres migration fails with SQLSTATE 55P03 before the blocker drains and then succeeds without dropping the row. Uses local synthetic data only; no hosted service is contacted. Temporary files and containers are removed.
