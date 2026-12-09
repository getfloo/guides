# Verify a database and file migration

With Docker running, use `bash railway-db-file-migration/check.sh` from the repo root. This synthetic fixture dumps and restores a Postgres database and archives its paired file. Ordered records and file SHA-256 match. Docker and scratch resources are removed; no provider credentials or hosted services are used.
