# Expand and contract a Postgres column rename

With Docker running, execute `bash postgres-rename/check.sh` from the repo root. The replay checks old and bridge operations side by side, then checks that the final operations preserve the existing rows. The temporary Postgres 17 container and its volume are removed on exit. No ports are published.
