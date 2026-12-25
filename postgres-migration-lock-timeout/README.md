# Postgres migration lock timeout

With Docker and Bash installed, run `bash postgres-migration-lock-timeout/check.sh` from the repo root. A temporary Postgres migration fails with SQLSTATE 55P03 before the blocker drains and then succeeds without dropping the row. Uses local synthetic data only; no hosted service is contacted. Temporary files and containers are removed.

## Why did my index migration pass on retry?

A failed concurrent build left `public.receipts_ref` behind. Retrying with `IF NOT EXISTS` exited 0. Postgres found the name and skipped the build. A second test also exited 0 with a valid unique index on the wrong column.

Use Bash and Docker with a local Linux container engine. From the repository root, cache the Postgres 17.11 image once if needed:

```sh
docker pull postgres@sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73
```

Run the synthetic replay offline:

```sh
bash postgres-migration-lock-timeout/check-index.sh
```

The script starts a disposable container with networking off, accepts no database URL and removes the container and volume on exit. Expect six PASS lines. The uniqueness error and skipped-build notices are intentional.

| Case | Required evidence |
| --- | --- |
| Duplicated reference | The original build fails with SQLSTATE 23505. The retry leaves the same index OID, with valid and ready both false. |
| Corrected test data | The intended index passes verification, a fresh reference inserts and a duplicate fails. |
| Same name on the wrong column | All four flags are true. The definition still fails because the key is `id` instead of `ref`. |
| Wrong table or schema | Neither a different table nor a matching name in another schema satisfies the check. |
| Active build | One session holds a write open. The check stops while the build waits and passes after that session commits. |

[verify-index.sql](verify-index.sql) checks one exact fixture definition. It rejects a missing index, a visible build in progress, the wrong table or definition and unusable flags. Run the concurrent DDL outside a transaction. In CI, use a separate `psql -X -v ON_ERROR_STOP=1` step for the check so an exception fails the job. Compare the expected definition on your Postgres version. Equivalent expressions can print differently.

The replay removes only its own failed fixture index. On a live database, check the target schema, dependencies, duplicate data and [active builds](https://www.postgresql.org/docs/current/progress-reporting.html#CREATE-INDEX-PROGRESS-REPORTING) with sufficient visibility. An empty progress view is a snapshot. Coordinate writers and migration jobs before planning a repair. [An invalid unique index can still enforce uniqueness](https://www.postgresql.org/docs/current/sql-createindex.html#SQL-CREATEINDEX-CONCURRENTLY).

[Diagnose a failed migration on Floo](https://getfloo.com/docs/guides/deploy-migration-failed#what-if-a-failed-migration-left-an-index-behind) · [Postgres catalog flags](https://www.postgresql.org/docs/current/catalog-pg-index.html) · [GitLab's operational checks](https://support.gitlab.com/hc/en-us/articles/30507531079964-Database-Diagnostics-Schema-health-check-reports-missing-deployments-and-events-indexes)
