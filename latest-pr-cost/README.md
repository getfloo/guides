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

## Should a docs edit start every job in a monorepo?

Run `python3 latest-pr-cost/test_select_ci.py` from the repo root. The test makes disposable local Git commits. It exercises a file edit while a different commit is checked out, a shared dependency change, missing history, a rename, a filename with a newline, a symlink, and a merge group. It checks 300 combinations of event, classifier status, decision and suite status.

Use only plain prose files you have proved do not feed application code, generated files, test inputs or your build. The example permits edits to two existing, non-executable files by exact name. Rename detection is off, so a rename appears as a delete and an add. The parser reads NUL-delimited records. An empty diff, a base outside the head's ancestry, a missing commit or any other ambiguity selects the full suite.

In a checkout with both exact GitHub event commits, run this with a trusted copy of the policy. The shell variables are the full base and head commit IDs supplied by the PR event.

```bash
python3 latest-pr-cost/select_ci.py classify pull_request "$BASE_SHA" "$HEAD_SHA"
```

Use the exact PR base and head SHAs to select work. Keep the tested merge SHA with the result. For a merge queue run all checks on the merge group's SHA. If the test checkout itself is unavailable, fail the check. Never let the proposed change supply the policy, result gate or workflow that authorizes its own skip.

[GitHub's required-check rules](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks) distinguish a skipped workflow from a skipped job. Keep the workflow eligible to run. Require an always-evaluated job with direct dependencies on both the classifier and the suite. Read the classifier result, its decision and the suite result independently. For a matrix, verify every required member. The example models a single suite job.

The gate command exits zero for an intentional skip and nonzero for an unexpected skip. Try the second command with a merge group.

```bash
python3 latest-pr-cost/select_ci.py gate pull_request success docs skipped
python3 latest-pr-cost/select_ci.py gate merge_group success full success
```

In the cost example, only PR 17's old head a qualifies for a skip. Both final heads still run both checks. The cancelled attempt and the failure on PR 18 still count. We remove 12 and 44 seconds, then add five three-second classifiers and four three-second gates. The cancelled run is assumed to stop before its gate starts. Total job seconds drop from 249 to 220, but per-job rounding raises GitHub minutes from 10 to 17. These are invented durations. Use the actual charges for all started jobs, including any gate that runs after cancellation.

## Does the estimate match the GitHub bill?

Run from the repository root with Python 3.10 or newer. The inputs in [billing.py](billing.py) are synthetic. The script reads no files or credentials.

```bash
python3 -B latest-pr-cost/billing.py
python3 -B latest-pr-cost/test_billing.py
```

| Workflow | Estimated minutes | Gross USD | Discount USD | Net USD | Passing final revisions | Net per pass USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| a.yml | 4 | 0.024 | 0.006 | 0.018 | 1 of 2 | 0.018 |
| b.yml | 3 | 0.018 | 0 | 0.018 | 2 of 2 | 0.009 |

Both workflows run the same required check on the same two final PR heads. In A, a started cancellation takes 20 seconds, a failure 61 and its successful retry 31. [Round each job up](https://docs.github.com/en/billing/reference/actions-runner-pricing) to get 1 + 2 + 1 minutes. Rounding 112 seconds once gives only 2. An identical observation from a second job export adds nothing.

1. For each variant, reserve a separate workflow path in the same private repository. Freeze the final head of each PR. Include started cancellations, failures and earlier revisions in spend. Keep one final observation per repository, run ID, attempt and job ID. The example expects one run per final head with one required job per attempt. Its last attempt determines the result. Zero passes gives an undefined ratio.
2. Use a single [detailed usage report](https://docs.github.com/en/billing/reference/billing-reports) from GitHub's web interface, up to 31 days. Keep private exports local. The REST usage summary lacks `workflow_path`. Select one billing account, product, UTC day, repository and runner SKU. Normalize units and paths to the sample fields before comparing. Sum all matching usage rows across users and cost centers exactly once. The report has no run IDs.
3. Check quantity and gross against the job estimate at the applicable unit rate. Subtract discounts, including covered usage, to check net. Stop on mismatches. Check the time boundary, unit price, skipped jobs and missing or overlapping exports. A missing run in both sources can escape detection.

The ratio describes the workflow group. It cannot identify the charge for a particular PR. Compare settled external runner charges separately. The example excludes storage, subscriptions, tax, mixed SKUs, runs spanning UTC days and partial reruns of multi-job workflows.
