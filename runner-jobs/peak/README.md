# Can I finish a twenty-minute CI batch in ten minutes?

Run these from the repository root with Python 3.10 or later. No account or workflow run is needed.

```bash
python3 -B runner-jobs/peak/plan.py
python3 -B runner-jobs/peak/test_plan.py
```

## Choose a fixed split for the peak

A private repository runs 100 batches of 24 independent jobs per month. Each job occupies a slot for exactly five minutes. Other work leaves six standard two-core Linux slots available on GitHub Team and consumes the included minutes. The GitHub subscription stays the same.

[GitHub Linux overage](https://docs.github.com/en/billing/reference/actions-runner-pricing) costs $0.006 per job minute, rounded up per job. On Floo the model uses [floo-2vcpu-ubuntu-2404](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) at 0.0035 credits per minute billed per second. It includes a new dedicated paid Pro plan at $25 with 25 credits or Team at $250 with 250 credits, plus $1 per credit above the allowance. The table models consumed usage, excluding top-up timing. Rates checked December 25, 2026.

| Jobs per batch | GitHub overage | Floo plan and usage | Monthly total | Earliest finish |
| --- | ---: | ---: | ---: | ---: |
| 24 GitHub | $72 | $0 | $72 | 20 min |
| 24 Pro | $0 | $42 | $42 | 15 min |
| 8 GitHub and 16 Pro | $24 | $28 | $52 | 10 min |
| 12 GitHub and 12 Pro, six Floo slots | $36 | $25 | $61 | 10 min |
| 24 Team | $0 | $250 | $250 | 5 min |

For the $52 split, assign eight fixed matrix entries to GitHub and the remaining 16 to Floo before dispatch. Both groups run concurrently. The slower group determines completion. Assign each test ID exactly once. A list of labels in one `runs-on` requires a runner matching all of them.

Paid Pro and Team have [16 and 64 shared vCPUs](https://getfloo.com/docs/guides/sandbox-limits). The model subtracts other attached vCPUs, divides by two and also limits placement. Set `placement_slots` to a conservative simultaneous job count for your workflow. Include host availability and matrix limits. Five Floo slots and six GitHub slots cannot fit 24 jobs in two waves. Even with eight Floo slots, a one-second initial wait breaks the ten-minute target.

Edit `Peak` in [plan.py](plan.py) to try different slot counts, durations and remaining GitHub minutes. The model assumes identical independent batches with fixed capacity and no retries. Include setup and teardown in slot occupancy. For an existing Floo plan, use only extra charges beyond the credits left for CI. Measure [time through verification](../shards#measure-a-completed-trial) and compare [the same passing revisions](../receipts.md) before moving work.

## Can the release start during a nightly matrix?

```bash
python3 -B runner-jobs/peak/headroom.py
python3 -B runner-jobs/peak/test_headroom.py
```

Suppose four vCPUs are already in use. Twelve nightly jobs each take five minutes on two vCPUs. Compare a batch running alone with a batch leaving room for one four-vCPU release check. The release size here differs from the two-vCPU template below.

| Paid plan | Available VM placements | Release vCPUs | Nightly jobs at once | Earliest nightly finish |
| --- | ---: | ---: | ---: | ---: |
| Pro | 7 | 0 | 6 | 10 min |
| Pro | 7 | 4 | 4 | 15 min |
| Pro | 4 | 4 | 3 | 20 min |
| Team | 4 | 4 | 3 | 20 min |

Edit `other` and `available` in `headroom.py`. Count placements for this specific mix after other work. Use observed capacity as a scenario, never as a reservation. Changing plans adds vCPUs but cannot fix a separate placement constraint.

A positive width is a candidate for [`strategy.max-parallel`](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/run-job-variations#defining-the-maximum-number-of-concurrent-jobs) on one matrix. At zero, defer the batch. Other workflows can still take the space. Queueing, setup, retries and a delayed schedule can push completion later.

## Separate a nightly run from release checks

These two templates sit outside the active workflow directory. Both require trusted code. They run the local capacity tests as a small example. They never publish or request deployment credentials. Enabling them on GitHub can incur charges.

| Workflow | Event | Job key | Display name | Floo label |
| --- | --- | --- | --- | --- |
| [Nightly](nightly.yml) | schedule, 03:17 UTC | regression | nightly-regression | floo-2vcpu-4gib-ubuntu-2404 |
| [Release check](release-check.yml) | workflow_dispatch | candidate | release-check | floo-main-2vcpu-4gib-ubuntu-2404 |

The templates use the 4 GiB labels. The peak cost table above uses the 8 GiB label. Confirm the requested labels with `floo runners list`.

[Scheduled jobs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) use the default branch and can be delayed or dropped. Check the expected run exists and verify which commit passed. Keep nightly concurrency separate. Queue preference requires both the default branch and a `floo-main-` label. It reserves no slots.

The release check compares a supplied SHA with the dispatch SHA and the actual checkout. A SHA input and the protected-ref flag cannot prove approval. Verify the review independently. A real deploy belongs in a separate job after the check, using a preconfigured [protected environment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) restricted to the release branch. Check reviewer availability for your plan and repository visibility. Keep credentials out of both test jobs. Do not deploy the nightly artifact.

Record the repository, workflow, run ID, attempt, checked-out SHA and numeric GitHub job ID. The [job key](https://docs.github.com/en/actions/reference/workflows-and-actions/variables) repeats across runs. Use the numeric ID for the Floo receipt.

## Rehearse without dispatching

With Bash, Git 2.28+, Python 3.10+ and PyYAML available, run the following from a trusted copy. The test executes the shell steps in the two templates. Never point it at contributor changes you have not reviewed.

```bash
python3 -IB runner-jobs/peak/rehearse.py
```

Expect four tests. The synthetic checkout rejects a stale SHA, tag, non-default branch, unprotected ref, short SHA, scheduled release request, fork, public repository and mismatched checkout. It cannot verify GitHub scheduling, actual branch rules, environment approvals or hosted execution.

## Can I move two repositories to Floo at once?

Start with one trusted Linux job. Keep [Depot](https://depot.dev/docs/github-actions/runner-types) if that job needs its 130 GB disk. The four-vCPU [Floo label](https://getfloo.com/docs/guides/github-actions-runners#labels-and-sizes) `floo-4vcpu-ubuntu-2404` has 16 GiB of memory and 16 GiB of disk. Check space for the checkout, toolchain, layers and output together.

On December 23, 2026, [uv](https://github.com/astral-sh/uv/actions/runs/51381778263/attempts/1) and [Ruff](https://github.com/astral-sh/ruff/actions/runs/51384570672/attempts/1) ran CI at the same time. Exactly four jobs across those two attempts requested only `depot-ubuntu-24.04-4`. All four passed. The [selected windows](overlap.json) exclude every other label. These are observations on Depot.

| Job | Start UTC | End UTC |
| --- | --- | --- |
| [uv simulated benchmark](https://github.com/astral-sh/uv/actions/runs/51381778263/job/158753739513) | 16:28:34 | 16:43:03 |
| [Ruff instrumented build](https://github.com/astral-sh/ruff/actions/runs/51384570672/job/158763250842) | 16:41:22 | 16:45:26 |
| [Ruff wall time build for ty](https://github.com/astral-sh/ruff/actions/runs/51384570672/job/158763250861) | 16:41:22 | 16:44:57 |
| [Ruff wall time build for Ruff](https://github.com/astral-sh/ruff/actions/runs/51384570672/job/158763251154) | 16:41:22 | 16:45:21 |

Replay the same times on paper for one Floo org. Paid [Pro](https://getfloo.com/docs/guides/sandbox-limits) has 16 shared vCPUs. With two already in use, either repository fits alone. Together the four jobs need 18 including that other work for 101 seconds. Keeping the uv job on Depot brings the peak down to 14. These numbers describe overlapping requests. The actual start order, job lengths and queue delay on Floo are unknown.

```bash
python3 -B runner-jobs/peak/overlap.py --pilot 158763250842 --list
python3 -B runner-jobs/peak/overlap.py --other-vcpus 2
python3 -B runner-jobs/peak/overlap.py --other-vcpus 2 --keep 158753739513
python3 -B runner-jobs/peak/test_overlap.py
```

### Check your own job windows

Read one completed [attempt](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt) per file with [GitHub CLI](https://cli.github.com/manual/gh_api). From a temporary directory, run this for each attempt. Use a different run or attempt number each time. Keep the files local.

```bash
(
set -euC
umask 077
printf 'Repository (owner/name) '; read -r repo
printf 'Run ID '; read -r run
printf 'Attempt '; read -r attempt
gh api --paginate --slurp "repos/$repo/actions/runs/$run/attempts/$attempt/jobs?per_page=100" > "jobs-$run-$attempt.json"
)
```

From the repository root, pass the saved files as arguments after `--pages`. For example, set `job_dir` to the directory holding only those exports.

```bash
(
printf 'Absolute directory of job exports '; read -r job_dir
python3 -B runner-jobs/peak/overlap.py --pages "${job_dir:?}"/jobs-*.json --other-vcpus 2 --list
)
```

The script checks page counts and job IDs. It includes failures, cancellations and timeouts with valid start and end times for the exact label, skips unexecuted jobs marked `skipped` and treats a finish at the next start as zero overlap. Add all relevant attempts. Set `--other-vcpus` to the fixed allowance you want to leave for other work. The model cannot see omitted runs or demand hidden by an existing queue.

After [connecting one repository](https://getfloo.com/docs/cli/runners#connect-a-github-account), change only the selected job’s `runs-on`. Compare the same revision, required steps and result. Restore `depot-ubuntu-24.04-4` to revert. Check each [matrix limit](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/run-job-variations) separately.
