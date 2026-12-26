# Floo guide examples

Run these checks from the repository root without Floo credentials. The Python examples need Python 3.10+ and the Postgres import needs Bash and a running Docker engine.

| Product and guide | Command | What to look for |
|---|---|---|
| [Managed GitHub Actions runners](https://getfloo.com/docs/guides/github-actions-runners#overlapping-checks) | `python3 -B runner-jobs/attempts/paired.py` | In [PR 79](https://github.com/getfloo/guides/pull/79), two GitHub-hosted jobs ran for 21 and 180 seconds. Their checkouts had the same Git tree and occupied two slots for 20 seconds. |
| [Agent Computers (AI sandboxes)](https://getfloo.com/docs/guides/collect-artifacts-from-parallel-sandboxes) | `python3 -B sandbox-artifact-manifest/check.py` | Two workers each write `result.csv`. Both files survive under separate paths and both checksums match. |
| [Managed Postgres](https://getfloo.com/docs/guides/postgres-import-failed) | `bash postgres-import/check.sh` | Docker runs Postgres 17. A full import hits an existing table and rolls back. A data-only import restores two orders and the next ID is 3. |
| [App hosting](https://getfloo.com/docs/guides/retry-nightly-supplier-sync) | `python3 -B supplier-sync/check.py` | Interrupt a nightly stock update, retry the page and replay stale rows. The local SQLite copy ends with eight widgets and two gadgets. |

The [six saved jobs](runner-jobs/attempts#did-the-push-and-pull-request-use-two-runner-slots) show when checks overlapped. They contain no charges or Floo runner timings. Compare the coverage of each trigger before dropping a check.

## More examples

Browse the [Floo guides](https://getfloo.com/docs/guides/overview) for deployment steps.

| Example | What it checks |
|---|---|
| [CI and worker credentials](ci-and-worker-credentials) | Run the Floo CLI against a local API to check job identity and retry a worker restart without rewriting the secret. |
| [Request logging](request-log-boundaries) | Compare a file and a forwarded event with the proxy and server logs. |
| [Checkout rollback](rollback-after-failing-release) | Spot failures in a small trial and retry committed work on stable code. |
| [Resumable video handoff](upload-handoff) | Find a committed conversion even if its Postgres notification was missed. |
| [Invoice worker shutdown](invoice-drain) | Compare a graceful stop and an abrupt exit during the same invoice. |
| [Public form allowance](form-allowance) | Hold a model reservation across a lost response and settle it once. |
| [Private PR checks](isolated-preview-config) | Check environment overrides, explicit routes and reviewer lists separately. |
| [Portal recovery](portal-recovery) | Trace log exports and verify the first authorized file read after a restore. |
| [Regional CSV edits](regional-csv) | Roll back a whole file on a stale office revision and recognize a retry. |
| [Customer hostname handoff](customer-hostname) | Reject a previous customer’s proof even when a retained certificate is active. |
| [Frontend build arguments](frontend-env-var) | The Docker build stage writes the public value into a browser asset. |
| [Sandbox preview listener](sandbox-preview) | A local HTTP probe fails on the wrong port and returns 204 on the listening port. |
| [Postgres dump import](postgres-import) | A full dump conflicts with an existing schema. A data-only import succeeds and the next generated ID is unused. |
| [Support dashboard reconnect](support-reconnect) | Reopen a WebSocket, replay missed updates and deny a revoked reader. |
| [Missing cron output](cron-job) | A missing command fails in the container. The corrected command exits successfully and writes a report. |
| [Laravel workers and Nuxt migrations](framework-release) | Recover an encrypted job after a key mismatch. Check the migration in the same image that served the Nuxt page. |
| [Container listening port](container-port) | Probe a wrong port and loopback bind, then verify the fixed listener. |
| [Monorepo build context](monorepo-context) | Build and run a service that imports a sibling package. |
| [Supplier sync retries](supplier-sync) | Commit stock and cursor together, then replay duplicates and stale data. |

The [preview migration](https://github.com/getfloo/postgres-preview-example) and [sandbox CSV follow-up](https://github.com/getfloo/sandbox-csv-followup-example) examples have their own repositories.

[Reconcile ecommerce payouts by order](payout-reconciliation): allocate synthetic
captures, fees and refunds, then flag differences against separate deposit rows.

[Stage and retry a Postgres CSV import](csv-postgres-staging) ·
[Check evidence of builder removal](sign-in-audit-events) ·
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

[Check a hosted finance app’s ingress](split-finance-service-networks) ·
[Retire links to corrected reports](customer-report-sharing).

[Restrict an admin action and a finance report](admin-route-and-api) ·
[Reconcile a supplier reminder after a lost response](vendor-checklist).

[Diagnose API route prefixes](api-prefix) ·
[Verify a scoped Postgres read-only role](postgres-read-role) ·
[Track partial return refunds](partial-return-refunds).

[Send an HTTP task to a separate worker](http-to-worker) ·
[Keep audit history after rolling back app code](audit-log-rollback) ·
[Apply delayed warehouse acknowledgments](warehouse-ack).
