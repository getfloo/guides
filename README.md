# Floo guide examples

Runnable companions to the [Floo Guides](https://getfloo.com/docs/guides/overview). Each example checks a failure and its fix on synthetic data. These checks run locally and do not create Floo resources.

| Example | What it checks |
|---|---|
| [Regional CSV edits](regional-csv) | Roll back a whole file on a stale office revision and recognize a retry. |
| [Customer hostname handoff](customer-hostname) | Reject a previous customer’s proof even when a retained certificate is active. |
| [Frontend build arguments](frontend-env-var) | The Docker build stage writes the public value into a browser asset. |
| [Sandbox preview listener](sandbox-preview) | A local HTTP probe fails on the wrong port and returns 204 on the listening port. |
| [Postgres dump import](postgres-import) | A full dump conflicts with an existing schema. A data-only import succeeds and the next generated ID is unused. |
| [Support dashboard reconnect](support-reconnect) | Reopen a WebSocket, replay missed updates and deny a revoked reader. |
| [Missing cron output](cron-job) | A missing command fails in the container. The corrected command exits successfully and writes a report. |
| [Container listening port](container-port) | Probe a wrong port and loopback bind, then verify the fixed listener. |
| [Monorepo build context](monorepo-context) | Build and run a service that imports a sibling package. |
| [Supplier sync retries](supplier-sync) | Commit stock and cursor together, then replay duplicates and stale data. |

The [preview migration](https://github.com/getfloo/postgres-preview-example) and [sandbox CSV follow-up](https://github.com/getfloo/sandbox-csv-followup-example) examples have their own repositories.

[Reconcile ecommerce payouts by order](payout-reconciliation): allocate synthetic
captures, fees and refunds, then flag differences against separate deposit rows.

[Stage and retry a Postgres CSV import](csv-postgres-staging) ·
[Keep a business-day schedule across DST](business-day-schedule) ·
[Reserve the last item under concurrent checkouts](last-item-reservation).

[Reject overlapping room bookings](non-overlapping-bookings) ·
[Alert on a missed job output deadline](job-freshness-alert).

[Validate a Parquet import](parquet-schema) ·
[Skip an overlapping scheduled run](cron-no-overlap) ·
[Search a product catalog](catalog-search).

[Rename a Postgres column using a bridge release](postgres-rename) ·
[Recover a checkpoint after a timeout](checkpoint-before-timeout) ·
[Replay a dead-letter file](dead-letter-replay).

[Restrict an admin action and a finance report](admin-route-and-api) ·
[Reconcile a supplier reminder after a lost response](vendor-checklist).

[Diagnose API route prefixes](api-prefix) ·
[Verify a scoped Postgres read-only role](postgres-read-role) ·
[Track partial return refunds](partial-return-refunds).

[Send an HTTP task to a separate worker](http-to-worker) ·
[Keep audit history after rolling back app code](audit-log-rollback) ·
[Apply delayed warehouse acknowledgments](warehouse-ack).
