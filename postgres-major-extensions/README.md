# Verify Postgres extension behavior across a major upgrade

With Docker running, execute `bash postgres-major-extensions/check.sh` from the repo root. Two isolated temporary containers check that pgcrypto functions and ordered synthetic row hashes match after a Postgres 16 to 17 logical restore. No hosted database is used.
