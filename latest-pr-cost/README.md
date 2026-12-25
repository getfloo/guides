# What does it cost to get the latest PR revision through CI?

Run from the repo root with Python 3. No network requests, installs or workflows.

```bash
python3 latest-pr-cost/check.py
python3 latest-pr-cost/test_check.py
```

Two PRs each need unit and integration tests. PR 17 has an early green commit, a cancelled job, a job replaced before it starts, and a green final revision. PR 18 passes on a full rerun.

| Synthetic policy | Final revisions passing | GitHub minutes | Assumed Floo seconds |
|---|---:|---:|---:|
| Each push | 2/2 | 10 | 249 |
| Skip draft work | 2/2 | 7 | 185 |
| Each push without the retry | 1/2 | 8 | 193 |

Keep the same checks and commit cohort. Removing the retry costs fewer minutes but leaves PR 18 red. A green earlier commit cannot qualify PR 17.

The two rates are alternatives applied to one invented trace. As of December 25, 2026, [GitHub Linux x64 two-core overage](https://docs.github.com/en/billing/reference/actions-runner-pricing) costs $0.006 per started job minute. [Floo](https://getfloo.com/pricing#pricing-schedule) bills the full 2 vCPU, 8 GiB runner at 0.21 credits/hour by the second. The example assumes equal billable seconds before rounding. Actual startup, cache and run times can differ. Standard public GitHub jobs are free and private usage can be included. Floo requires Pro or above. These figures exclude plan charges, included usage, storage and discounts.

To adapt the example, replace HEADS with each PR's final head at a fixed cutoff and edit the job rows. Use a single repository, one complete two-job workflow per attempt and an increasing attempt number per PR. Record explicit zeroes only for verified unstarted jobs. Partial job reruns, merge queues and parallel workflows require a different model. Missing entire attempts cannot be detected. Reconcile the export with both providers' final billing records before comparing paid amounts in one currency.

[Compare one job without changing required checks](https://getfloo.com/docs/guides/github-actions-runners#compare-one-github-actions-job-on-floo-and-ubuntu).
