# Will all 20 test shards finish with the right reports?

Run from the repository root with Python 3.10 or later. Both commands work offline.

```bash
python3 -B runner-jobs/shards/check.py
python3 -B runner-jobs/shards/test_check.py
```

The example splits 1,000 integer-cent round trips into 20 sets. Expect `20 reports, 1000 cases, 0 failures`. The verifier requires one report per shard from the current run, attempt and commit. Missing or duplicate cases, failed tests and stale reports fail verification. These consistency checks assume a trusted producer.

## Try the matrix on one private repository

The optional [workflow](trial.yml) starts 20 Floo jobs and one GitHub-hosted verifier. Both can incur charges. First confirm [repository access and the runner label](https://getfloo.com/docs/cli/runners). With two vCPUs per shard, 20 simultaneous shards need 40 available vCPUs. Other workloads, account limits and host availability can reduce concurrency.

1. Copy `runner-jobs/shards/check.py` and `runner-jobs/shards/timing.py` at the same paths and save `trial.yml` as `.github/workflows/shards.yml` on the trusted default branch. Use a repository without an existing `reports` directory. Keep required checks unchanged.
2. Dispatch **Verify 20 shards** on the default branch. Each shard uploads a separate artifact, retained for one day. A test failure leaves the other shards running. A cancelled worker can stop before upload.
3. Require a successful **verify** job with all 20 reports. If an upload fails, keep the run red. Use **Re-run all jobs** for a fresh set. Re-running only failed jobs leaves holes because the attempt number changes.
4. Remove the temporary workflow and example when finished. Restore any changed runner label on a new commit.

For your own test suite, derive the expected test IDs from a trusted manifest, split them deterministically and verify the complete set. Keep the artifact name unique by run, attempt and shard. Avoid putting credentials or raw environment dumps in reports.

## Measure a completed trial

In a checkout of the trial repository with GitHub CLI Actions read access, set `RUN_ID` and `ATTEMPT` to the trial's numeric values. The first attempt is 1. Keep these exports private.

```bash
jobs=$(mktemp) &&
gh api --paginate --slurp "repos/{owner}/{repo}/actions/runs/${RUN_ID:?}/attempts/${ATTEMPT:?}/jobs?per_page=100" > "$jobs" &&
python3 -B runner-jobs/shards/timing.py "$jobs"
```

The script reads one complete [job export](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt) per attempt. It reports the longest shard wait and seconds from the first shard's creation through verifier completion. Workflow-level waits before job creation fall outside this interval. In the synthetic test, eight slots and 60 seconds per shard put the last wave at 120 seconds. Verification ends at 192 seconds including its wait and work. No provider timing is assumed.

## Do releases wait behind PRs?

Use [separate labels](https://getfloo.com/docs/cli/runners#can-pr-checks-and-releases-use-separate-runners). A default-branch job on a `floo-main-` label gets queue preference. It cannot interrupt a running job. Reserve headroom by limiting concurrent PR work across repositories.

Export the first attempt of each release to a separate file using the read command above. Pick the first job with no dependencies and use its exact name, label and default branch. For example, for a job named `resolve` on `main`:

```bash
python3 -B runner-jobs/shards/timing.py release-*.json --release resolve floo-main-2vcpu-4gib-ubuntu-2404 main
```

Keep one repository, workflow and runner size per comparison. Use separate sets of files for quiet periods and confirmed PR backlogs. Report the sample count, unstarted jobs, median, nearest-rank p95 and maximum creation-to-start delay. Investigate unstarted jobs separately. Queue delay alone cannot establish how many PR jobs were waiting. Confirm the backlog independently before comparing the two periods.

## Should the matrix stop at the first failure?

Use [GitHub’s `fail-fast` setting](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idstrategyfail-fast) when the first failure tells you what to fix. Keep `fail-fast: false` when later reports can save a full test run on another revision.

```bash
python3 -B runner-jobs/shards/fail_fast.py --failures 10
python3 -B runner-jobs/shards/fail_fast.py --failures 10 50
python3 -B runner-jobs/shards/test_policy.py
```

The model starts all 20 shards together on every revision of one PR. Passing jobs take 60 seconds. A failed job stops when it reports its error. With cancellation on, other jobs finish or stop within five more seconds. A result at the cutoff counts. Fix every reported defect before pushing again. Independent defects hidden by cancellation recur on the next revision.

| Failures | Stop at first failure | Finish all shards |
| --- | --- | --- |
| At 10 s | 2 revisions, 1,495 runner-seconds | 2 revisions, 2,350 runner-seconds |
| At 10 s and 50 s | 3 revisions, 2,590 runner-seconds | 2 revisions, 2,340 runner-seconds |

With both defects, the first cancellation uses 10 seconds plus 19 jobs at 15 seconds. The next revision uses 50 seconds plus 19 jobs at 55 seconds. Both strategies end with all 20 jobs passing in 1,200 runner-seconds. Confirm the final reports with [the verifier](check.py) before counting an actual PR.

Each `--failures` value is the time to a distinct failing shard’s result. Set `--runtime` and `--lag` in whole seconds to test different assumptions. An empty `--failures` list models a clean PR. The price uses [Floo’s two-vCPU, 8 GiB label](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) at 0.0035 credits per minute. The model excludes plan fees, the separate GitHub verifier, setup outside the supplied times, human time and queues. Actual job order and cancellation timing can differ. For a real comparison, include every settled charge on the path to the passing PR.

## Did releases start by the deadline?

Add `--deadline 30` to the [release report](#do-releases-wait-behind-prs) to measure confirmed starts within 30 seconds of job creation.

```bash
python3 -B runner-jobs/shards/timing.py release-*.json --release resolve floo-main-2vcpu-4gib-ubuntu-2404 main --deadline 30
```

Start with a list of expected release runs and export each first attempt once. Wait until each job has had 30 seconds to start. Confirm that `total` equals your expected count. A missing file or a release blocked before job creation needs separate investigation.

The synthetic deadline test has 18 starts at 10 seconds and two cancellations without recorded starts. The p95 among starts is 10 seconds. Only 18 of 20 jobs have a confirmed on-time start. The report includes missing start times or runner IDs in `unstarted`. Inspect them separately from `late_starts` before assigning a cause.

## Can a failed matrix job switch providers on retry?

A [GitHub rerun](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs) uses the original commit and ref. If the matrix hardcodes a runner label, editing it after a failure takes effect on a new run. Retry the existing job when you want another attempt on the original label and the artifacts it needs are still available.

Replay the [first attempt](https://github.com/pytest-dev/pytest/actions/runs/51803666680/attempts/1) and [retry](https://github.com/pytest-dev/pytest/actions/runs/51803666680/attempts/2) locally with Python 3.10+.

```bash
python3 -B runner-jobs/shards/matrix_retry.py
python3 -B runner-jobs/shards/test_matrix_retry.py
```

The [pytest workflow](https://github.com/pytest-dev/pytest/blob/1fb1f5d97befb9d0250d72c104731d798fec8a8e/.github/workflows/test.yml#L184-L187) assigned `ubuntu-latest` to `ubuntu-py310-xdist`. The test failed after 112 seconds and [passed on retry](https://github.com/pytest-dev/pytest/actions/runs/51803666680/job/160162231733) in 108. The [dependent check](https://github.com/pytest-dev/pytest/actions/runs/51803666680/job/160163082115) took another three seconds. These results do not identify the cause of the failure.

All 33 job IDs changed. The [snapshot](pytest_retry.json) contains selected fields from both [attempts](https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run-attempt) and their [job lists](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt). For this run, 31 earlier successes matched by name, label, result and exact timestamps before attempt 2 began. Sixteen were Linux jobs totaling 4,715 seconds.

| Linux scope | Retry job-seconds | Modeled retry credits | Modeled credits including first attempt |
| --- | ---: | ---: | ---: |
| Observed partial retry | 111 | 0.012950 | 0.576800 |
| Full replay at unchanged durations | 4,826 | 0.563033 | 1.126883 |

Both rows include 4,833 initial Linux job-seconds in the last column. The full replay adds the 16 earlier Linux windows to the two new ones. The estimate applies [0.007 credits per minute](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) to summed job time, excluding plan fees, Windows, macOS and time outside GitHub job timestamps. The public project used [standard GitHub runners without a usage charge](https://docs.github.com/en/billing/concepts/product-billing/github-actions). No Floo execution, price paid or speedup was observed.

For a private trial, [connect one repository](https://getfloo.com/docs/guides/github-actions-runners#first-linux-job). On a trusted branch, change only the selected Linux entry's `os` to `floo-4vcpu-ubuntu-2404` if `runs-on` reads `matrix.os` and the job fits. Leave the package, check and native platforms on their original labels. Start a new run and compare the same input artifact, tests, reports and [job charges](https://getfloo.com/docs/guides/github-actions-runners#job-receipt). Restore the original entry on a new commit to roll back.
