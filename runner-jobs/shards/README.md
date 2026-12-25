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
