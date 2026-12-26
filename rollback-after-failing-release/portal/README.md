# Can I roll back a portal and keep new orders?

The manager adds a cost center to an order in v2. Switch back to v1 and check that the order, cost center and daily report survive. The same portal runs in Node and workerd against separate databases in one disposable Postgres container.

Choose [Floo](https://getfloo.com/docs/guides/cron-jobs) to run the report as a command in the web service image alongside managed Postgres. Choose [Cloudflare Workers](https://developers.cloudflare.com/workers/configuration/cron-triggers/) to call a scheduled handler with a Hyperdrive binding to your Postgres database.

## Run both locally

Use Git, Node 24, npm and a running Docker daemon. From a fresh terminal, run four commands. Docker may pull the pinned image.

```bash
git clone https://github.com/getfloo/guides.git portal-replay
cd portal-replay/rollback-after-failing-release/portal
npm ci --ignore-scripts --no-audit --no-fund
npm test
```

Tested with Node 24.24.0, npm 11.21.3, PostgreSQL 17.11, postgres.js 3.4.9, esbuild 0.25.12, Miniflare 5.20261217.1 and workerd 1.20261217.1. The lockfile pins the packages. [verify.mjs](verify.mjs) pins the database image by digest.

Expected last line:

```text
PASS: identical portal responses and daily reports through v1 -> v2 -> v1.
```

## What changed on each request?

The test compares the status and body of all 17 requests across runtimes. It seeds synthetic reader and manager sessions. Counts show current orders and the latest daily report.

| Check | Build | Request | Expected result |
| --- | --- | --- | --- |
| 1 | v1 | GET /health | 200, v1 ready |
| 2 | v1 | GET / without a session | 401 |
| 3 | v1 | Reader POST /order | 403 |
| 4 | v1 | Manager POST /order | 201, first order |
| 5 | v1 | GET / after day one report | 200, 1 current and 1 reported |
| 6 | v1 | GET / after adding the nullable column | 200, 1 current |
| 7 | v2 | GET /health | 200, v2 ready |
| 8 | v2 | Manager POST /order with cost center Operations | 201 |
| 9 | v2 | Retry the same order | 200, same order |
| 10 | v2 | Retry the same ID with a different amount | 409 |
| 11 | v2 | GET / after rerunning day one | 200, 2 current and 1 reported |
| 12 | v2 | GET / after day two | 200, 2 current and 2 reported |
| 13 | v1 | GET /health on the original build | 200, v1 ready |
| 14 | v1 | GET / after rollback | 200, 2 current and 2 reported |
| 15 | v1 | Manager POST /order | 201, third order |
| 16 | v1 | Same manager POST /order after revocation | 401 |
| 17 | v1 | GET / after day three | 200, 3 current and 3 reported |

Between 5 and 6, a separate v2 candidate returns **503** from its authenticated health check while v1 stays up. This extra probe runs once per runtime. The test adds `orders.center`, then retries the same v2 build. At 13 the script explicitly selects the saved v1 bundle and checks its SHA-256. After 14 it reads Postgres directly to verify both amounts, the old null and the new cost center. The schema stays expanded.

## What still needs a deployment?

[portal.mjs](portal.mjs) shares the SQL and role checks. [node.mjs](node.mjs) serves HTTP and runs the report in a separate process. [cloudflare.mjs](cloudflare.mjs) handles fetch and scheduled events. The harness triggers four reports per runtime with fixed UTC dates. A unique report day preserves the first snapshot on retry.

The config fragments supply test inputs. Before deploying, build the entry points, configure real sign-in and scoped database access, apply the migration, configure the schedule and verify the deployed health route. Use a check the platform can reach. The local check needs a session. [Local Hyperdrive](https://developers.cloudflare.com/hyperdrive/configuration/local-development/) connects directly to Postgres.

Verify release approval, live traffic, job execution and recovery separately on [Floo](https://getfloo.com/docs/guides/rollbacks) or [Workers](https://developers.cloudflare.com/workers/versions-and-deployments/rollbacks/). This replay measures neither provider setup time nor recovery time. No live scheduler, hosted identity, managed pool, automatic rollback or cross-service cutover runs here.
