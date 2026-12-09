# Verify a scoped read-only Postgres role

With Docker running, run `bash postgres-read-role/check.sh` from the repo root. The separate reporting login can read the allowed table; its UPDATE and unrelated schema read fail with SQLSTATE 42501. The isolated Postgres 17 container, volume and scratch files are removed.
