# Can one GitHub org split PR checks from releases and see what each job cost?

[Match a passing test to its Floo charge](first-job.md) using one GitHub job ID. Try the offline sample before connecting a repository.

Use one Floo label per job. The two labels in [trial.yml](trial.yml) request the same 2 vCPU and 4 GiB size. Use `floo-2vcpu-4gib-ubuntu-2404` for checks and `floo-main-2vcpu-4gib-ubuntu-2404` for releases. A default-branch job on the second label gets queue preference. Both draw on the org's capacity. Any eligible workflow can request the second label. Keep release approval and secrets behind a [protected environment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).

[Compare passing checks and successful workflows](ci-status/) in 16 public runs, including a coverage failure after the summary passed.

[Keep Windows and macOS tests on GitHub](platforms/) and trial one Ubuntu job without skipping setup.

[Inspect a cross-platform CLI release](cli-release/) with per-job estimates and a separate signing job.

[Check labels before dispatch and verify all required jobs passed in one attempt](checks).

## Read a sample without running Actions

From the repository root with Python 3.10 or later, run

```bash
python3 -B runner-jobs/report.py < runner-jobs/sample.json
python3 -B runner-jobs/test_check.py
```

The sample uses invented amounts. Job 102 waited 5 seconds and ran for 35. The report keeps the failed job's cost, separates the running job's provisional amount and leaves an unpriced job's cost null. The older job falls outside the current month. The snapshot and monthly total cover different jobs.

For your own data, pipe one saved [runner jobs response](https://getfloo.com/docs/api-reference/github-runners/list-github-runner-jobs) into `report.py`. Keep repository names and costs private. It reads the newest 50 jobs at most. The same job can appear in successive snapshots with a later cost. Keep the latest row per job ID before totaling. The API can miss jobs between snapshots. Use the org's period summary for the monthly figure.

[Compare two complete workflow cost periods](periods) and see why a missing page invalidates the comparison.

[Compare cost per passing revision](receipts.md) with the same required tests, covered lines and branches.

## Why do December jobs and costs disagree?

Run from the repository root with Python 3.10+. The three completed examples use synthetic amounts and a UTC month boundary.

```bash
python3 -B runner-jobs/month.py
python3 -B runner-jobs/test_month.py
```

| Job | Queued | Started | Finished | Whole job | December charge |
| --- | --- | --- | --- | ---: | ---: |
| 101 | Nov 30 23:57 | Nov 30 23:59 | Dec 1 00:01 | $0.0070 | $0.0035 |
| 102 | Nov 30 23:59 | Dec 1 00:01 | Dec 1 00:03 | $0.0070 | $0.0070 |
| 103 | Dec 1 00:02 | Never | Cancelled Dec 1 00:03 | Unpriced | None |

December counts one queued job (103), two minutes from jobs started in December (102) and $0.0105 from charge intervals beginning in December (101 and 102). An interval that begins in November stays there even if it ends in December.

The example supplies the interval starts. The [jobs response](https://getfloo.com/docs/cli/runners#what-did-each-repository-spend) gives whole-job costs so far and a separate monthly total. You cannot reconstruct the split by prorating the displayed duration.

## Check a cache restore on a single repository

The local tests run the Python workload with a missing marker, a matching marker and a marker for another revision. They never call GitHub or Floo. With actionlint installed, run `actionlint -config-file runner-jobs/actionlint.yaml runner-jobs/trial.yml` to check the workflow syntax.

1. [Check the installation](https://getfloo.com/docs/cli/runners) and confirm both labels appear in `floo runners list`. Use one trusted private repository. Each attempt starts two billable jobs.
2. Save `trial.yml` as `.github/workflows/runner-probe.yml` on the default branch. Leave existing required jobs alone. Dispatch **Check runner labels and cache** on that branch.
3. Both jobs must print the same SHA and `rows=2 units=10`. The first attempt uses a new key for each label. Confirm the post-job cache save succeeded.
4. To check restoration, choose **Re-run all jobs** on that run. A new dispatch changes the run ID and the keys. Look for `exact_hit=True` on each rerun. A miss still runs the import. A hit with a marker for the wrong label or revision fails.
5. Compare queue time, run time and cost by job ID in the [Runners dashboard](https://app.getfloo.com/runners) or jobs response. One pair cannot establish a queue advantage. The marker tests restoration, not build speed.

Remove the probe workflow when done. Restore any changed label on a new commit. Revoke the trial repository's access separately if needed.

For a Node job, [compare npm restore rates and cost per passing job](node-cache) on two runners.

[Check whether a fresh checkout preserves the version string](checkout) before moving a packaging job.

[Separate first-job wait and test time](attempts) and keep the failed attempt when a run passes on retry.

[Check a cancelled run](stop) for queued jobs, late costs and leftover Docker volumes.

[Check for files left by a previous job](contributors) and rehearse a read-only PR check.

[Split a peak batch between GitHub and Floo](peak) and keep nightly tests separate from release checks.

[Try one caller of a reusable workflow](reusable) and keep the existing runner as the default.

[Pass one report from a Floo job to a GitHub-hosted job](artifacts).

[Verify 20 shard reports](shards) and measure release job waits.

## Compare a four-core Rust build

[Build the monthly cost calculator twice](rust/README.md). Check the change in Cargo artifact reuse and compare the extra build time that a lower rate can absorb.

[Compare requested previews with previews on every push](preview-demand) while required checks stay fixed.

[Check a pnpm workspace from its saved store](node-cache#can-a-fresh-pnpm-workspace-build-with-only-the-saved-store) and [test Python with Postgres and Redis](python-services).

[Check intended cache access](node-cache#did-a-cache-miss-mean-the-job-lacked-read-access), [compare local Buildx manifests](image) and [exercise two Playwright contexts](browser).

[Replay 300 Go subtests across cache states](go-cache) and [check Terraform plan exit codes offline](terraform).

[Rebuild a Maven project offline](maven), [check whether Gradle executed the tests](gradle) or [compare two C++ build sizes](cpp).

[Compare public and private CI costs and account for overnight deadlines](mix.md).

[Keep a receipt for every release](release-queue) and [check outstanding work before restoring capacity](stop#did-every-unwanted-attempt-stop).
