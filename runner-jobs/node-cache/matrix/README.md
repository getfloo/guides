# Should I combine four Node tests on one warm worker?

Keep the four Linux jobs separate for a two-minute deadline at the speeds below. Running the tests in sequence takes 131 seconds even if checkout, Node setup and dependency installation take no time. Keep your own workers if they already meet the deadline and you would still pay for them after switching.

## Replay the Linux jobs

From the repository root with Python 3.10+, run the following offline. Change `--deadline` to the seconds available after the Linux jobs are created.

```bash
python3 -B runner-jobs/node-cache/matrix/matrix.py --deadline 120
python3 -B -m unittest discover -s runner-jobs/node-cache/matrix
```

In [Fastify’s workflow](https://github.com/fastify/fastify/blob/66476eb40977eb2c8648fc005c9f0026e4253a46/.github/workflows/ci.yml#L54-L87), each job restored the npm cache, installed packages and ran the unit tests. The four Ubuntu jobs below passed on attempt 1 of [one public push](https://github.com/fastify/fastify/actions/runs/51337699753). Their common creation time was 12:59:04 UTC on December 23, 2026. The last finished at 13:00:15. Earlier dependencies, macOS and Windows fall outside those 71 seconds.

| Node | Creation to start | Job | Install | Run tests |
| --- | ---: | ---: | ---: | ---: |
| [20](https://github.com/fastify/fastify/actions/runs/51337699753/job/158602175024) | 7s | 64s | 17s | 37s |
| [22](https://github.com/fastify/fastify/actions/runs/51337699753/job/158602175181) | 6s | 55s | 17s | 30s |
| [24](https://github.com/fastify/fastify/actions/runs/51337699753/job/158602175089) | 5s | 48s | 13s | 28s |
| [26](https://github.com/fastify/fastify/actions/runs/51337699753/job/158602175163) | 8s | 60s | 15s | 36s |

`linux.json` holds selected fields from [GitHub’s jobs API](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt). The cache fields come from the job logs. Each reported a restore of the same primary key and an archive size of 61,900,762 bytes. The sum describes four restores. It does not measure network traffic. [setup-node](https://github.com/actions/setup-node#caching-global-packages-data) caches package data. Every job still runs its own install.

## How many workers do I need?

Hold job durations fixed, give each free worker the next job immediately and vary the order. With two workers, starting 20 and 22, then 26 and 24, takes 115 seconds. Starting 26 and 24, then 22 and 20, takes 124. The script checks all 24 orders. A [matrix parallelism limit](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/run-job-variations) sets a ceiling. It does not reserve slots or choose the fastest order.

At the [four-vCPU, 16 GiB rate](https://getfloo.com/docs/guides/github-actions-runners#runner-rates), 227 job-seconds × 0.007 credits per minute ÷ 60 gives 0.026483 credits per passing Linux matrix, or 0.006621 per passing job. This assumes the same times and no additional billed setup. Fastify used public GitHub runners. This estimate excludes plan fees and makes no claim about Floo speed.

## Try one job

[Connect a private repository](https://getfloo.com/docs/guides/github-actions-runners#first-linux-job) and move one trusted, read-only Linux test to `floo-4vcpu-ubuntu-2404`. Keep its Node version, dependency inputs and test command fixed. Compare a cold run and an exact hit. Check the test report, creation-to-finish time and [job charge](https://getfloo.com/docs/guides/github-actions-runners#job-receipt). Count failed attempts in spend. Restore the old label if the result differs. Measure the full matrix before retiring capacity.
