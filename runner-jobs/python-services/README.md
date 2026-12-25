# Can two Python tests share Postgres and Redis safely?

Run locally with Python 3.10 or later and Docker. The script can pull the pinned images on first use. Run from the repository root.

```bash
python3 -B runner-jobs/python-services/check.py
```

The two disposable containers have no external network or published ports. Python invokes `psql` and `redis-cli` through `docker exec`. It checks TCP readiness, a SQL query and a Redis ping before starting two threads. Both write before either reads. A shared cache key fails the test. Each worker deletes its own key and reads its row again. Expect Postgres values 101 and 102. The local path removes both containers on exit.

## What does a passing job cost?

```bash
python3 -B runner-jobs/node-cache/compare.py runner-jobs/python-services/jobs.csv
```

The three paired jobs in [jobs.csv](jobs.csv) have invented durations of 63, 123 and 54 seconds. The middle attempt fails. Each job includes both threads and both services. The sample assumes no queue and identical billed seconds across private Linux x64 runners.

- [GitHub](https://docs.github.com/en/billing/reference/actions-runner-pricing) rounds each two-core job up to a minute. Six minutes at $0.006 divided by two passes costs $0.018 per pass.
- [Floo](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) counts 240 seconds on `floo-2vcpu-ubuntu-2404` at 0.0035 credits per minute. At $1 per extra credit that costs $0.007 per pass.

Both calculations assume existing plans with the included usage exhausted. Compare [monthly totals](https://getfloo.com/docs/guides/github-actions-runners#monthly-linux-bill) before adding a subscription. Include image pulls, setup, failed health checks, retries and shutdown in measured job charges. Compare the same successful checks. Two passing threads count as one passing job.

## Try the same checks on Actions

Use [trial.yml](trial.yml) only on a trusted private default branch with Floo Runners connected. Keep the original checks. Copy the script at its repository path and save the workflow under `.github/workflows/`. Each manual dispatch can bill two jobs. It uses [service container IDs](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#job-context) to run the same checks. Only use the job's own disposable containers. GitHub handles cleanup.

This tests service health and data isolation through the container CLIs. Test your application's drivers and network route separately. For a job running on the host, map ports and connect to localhost. A container job uses [service names on its Docker network](https://docs.github.com/en/actions/tutorials/use-containerized-services/use-docker-service-containers). Compare image versions, test results and peak disk use before changing `runs-on`. Remove the trial afterward.
