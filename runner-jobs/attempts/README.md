# How long did the first job wait, and what did the retry cost?

Run from the repository root with Python 3.10 or later.

```bash
python3 -B runner-jobs/attempts/trace.py
python3 -B runner-jobs/attempts/test_trace.py
```

The local example pairs ten single-job workflow runs per runner by revision and outcome. The test fails once on run 8 on both runners, then passes on the same commit. This is a 10% run retry rate. Each side has eleven attempts and ten passing runs.

| Synthetic runner | Ten passing attempts | Failed attempt | Total | Cost per passing run |
| --- | ---: | ---: | ---: | ---: |
| A | $0.60 | $0.30 | $0.90 | $0.090 |
| B | $0.80 | $0.08 | $0.88 | $0.088 |

A runs each passing job in 60 seconds. Its one failure takes 300 seconds. B takes 80 seconds each time. The fixture uses an invented $0.001 per running second on both sides. Ignoring the failed attempt reverses the choice.

## Read a real job without scheduling one

The following optional read uses the GitHub CLI with Actions read access to an [existing public run](https://github.com/getfloo/guides/actions/runs/51822888419). It needs no Floo credentials. Use a scratch directory for exports and keep private repository data out of source control.

```bash
jobs=$(mktemp) &&
gh api --paginate --slurp 'repos/getfloo/guides/actions/runs/51822888419/jobs?filter=all&per_page=100' > "$jobs" &&
python3 -B runner-jobs/attempts/trace.py "$jobs" --job replay --step 'Run bash frontend-env-var/check.sh'
```

The selected step is one of several checks. Time after it includes other checks. GitHub can remove older run records. For your own runs, substitute one repository and run ID per file, then supply the files together with the exact job and step names. [List jobs with filter=all](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run) to retain retries. The default returns the latest execution.

- Pre-start time runs from job creation to job start. It can include image preparation, scheduling and capacity waits. A single trace cannot separate them.
- Before-test time runs from job start to the chosen step. Test time ends when that step finishes. After-test time ends at job completion.
- Use a fixed commit, runner size, test selection, toolchain and dependency cache state for the first job after a runner update and a repeat. A first observation alone does not establish an image miss. Record independent image evidence or mark the state unknown.

## Add settled charges

Use one set of exports per runner. Add `--costs costs.json` with one settled USD charge per job ID, for example `{"11":"0.30","12":"0.06"}`. Use actual IDs and charges. No cost is inferred from time. A missing cost stops the calculation. For Floo, match [recent jobs](https://getfloo.com/docs/cli/runners#what-did-each-repository-spend) by job ID before the 50-job window moves.

The report covers one named check repeated on every attempt. Use a single-job workflow for whole-run costs. It rejects gaps in observed attempts, ambiguous names, cancelled tests and test results that disagree with the job. Account for excluded work separately. It cannot detect a missing final attempt or an omitted run from an incomplete export. Confirm the final attempt number in GitHub and match test identities, failure causes and retry policy across providers before drawing a conclusion.

## How long did the retry take to pass?

Measure from creation of the first job to completion of the first passing job. Separate the gap between jobs from the time each job waits to start. A gap can include time spent waiting for a person to request a rerun or for a dependency to finish.

```bash
python3 -B runner-jobs/attempts/retry_delay.py
python3 -B runner-jobs/attempts/test_retry_delay.py
```

Both synthetic jobs fail once and pass once on the same commit. Each attempt waits five seconds to start and spends five seconds on setup and cleanup combined.

| Case | Test per attempt | Gap before the next job exists | Time to first pass |
| --- | ---: | ---: | ---: |
| A | 20 s | 240 s | 300 s |
| B | 40 s | 15 s | 115 s |
| A with B’s gap | 20 s | 15 s | 75 s |

A’s tests finish faster. B gets a result sooner until both use the same retry gap. Compare retry policies before buying faster runners.

For a local export, run the [read-only example above](#read-a-real-job-without-scheduling-one) in the same shell. Check the last attempt number in GitHub and supply it separately. The example assumes one attempt.

```bash
python3 -B runner-jobs/attempts/retry_delay.py "$jobs" --job replay --step 'Run bash frontend-env-var/check.sh' --final-attempt 1
```

Select one identically named job and step that ran on every attempt. The report stops timing at the first pass. If every attempt failed, it reports the observed phases and a null time to pass. Cancelled or missing attempts and overlapping intervals before the first pass require separate investigation. This measures one check. It cannot attribute a delay to image initialization or measure the time until every required check passes.

## Did the push and pull request use two runner slots?

Yes, for 18 to 21 seconds in each of three public GitHub-hosted pairs. Check the actual checkout before removing a trigger. The PR jobs ran against merge commits. Keeping only the branch push would drop that check.

Run from the repository root with Python 3.10+. No network, account or runner is needed.

```bash
python3 -B runner-jobs/attempts/paired.py
python3 -B runner-jobs/attempts/test_paired.py
```

The [source records](pairs.json) cover the first successful push and PR attempts at the final heads of three consecutive changes to this repository’s runner examples on December 26, 2026 UTC. All six used the [same workflow](https://github.com/getfloo/guides/blob/7fa4a814467d9ae1d60ce933fecdc4e069e5194f/.github/workflows/examples.yml), job name `replay`, label `ubuntu-latest` and reported runner image `ubuntu-26.04 20261214.36.1`. Times are in seconds. Each link opens the corresponding job.

| PR | Push wait + running | PR wait + running | Time both ran |
| --- | ---: | ---: | ---: |
| 75 | [5 + 23](https://github.com/getfloo/guides/actions/runs/51882234707/job/160404045946) | [7 + 22](https://github.com/getfloo/guides/actions/runs/51882240120/job/160404063243) | 18 |
| 76 | [6 + 24](https://github.com/getfloo/guides/actions/runs/51884698489/job/160412028364) | [6 + 25](https://github.com/getfloo/guides/actions/runs/51884702848/job/160412043237) | 21 |
| 79 | [7 + 21](https://github.com/getfloo/guides/actions/runs/51886091238/job/160416494400) | [6 + 180](https://github.com/getfloo/guides/actions/runs/51886094340/job/160416504265) | 20 |

In each pair the reported head matched, the checked-out commits differed and their Git trees matched. GitHub’s [PR merge branch](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#how-the-merge-branch-affects-your-workflow) can change when the base advances. A matching tree today cannot establish equivalent coverage on the next push. Check required workflows, event-specific inputs, permissions and test reports before removing work. Keep checks for branches without PRs and for the merge queue where required.

## Did startup explain the slower job?

On PR 79 the PR job took 186 seconds from creation to completion versus 28 on push. Its pre-start interval was one second shorter. The [frontend Docker check](../../frontend-env-var/check.sh) took 125 seconds versus 5. The Postgres check took 40 versus 7. The remaining difference includes setup and cleanup. The jobs overlapped, so neither is a controlled warm repeat of the other.

Use [job timestamps](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run) for the wait and run intervals. Use the checkout step’s final Git SHA, the commit’s tree ID and the image version in the setup log. The sample stores durations for the four successful script steps. Logs can expire. These observations establish neither a cache miss nor a provider speed difference.

## What did the pair cost?

The public timings carry no charge evidence. The report leaves `reported_usd` null. For your own measurements, supply one normalized JSON array in the shape of `pairs.json`. Use one repository and workflow, one successful job per event, serial script steps with unique names and first attempts only. Keep private exports outside source control.

Pass `--charges` with a separate JSON file mapping each numeric job ID as a string to its settled USD amount as a decimal string. Match [Floo charges](https://getfloo.com/docs/guides/github-actions-runners#job-receipt) by job ID. Missing or extra IDs stop the calculation. The sum covers only the selected jobs. Count retries, cancellations and subscription charges separately before estimating savings.

## Will my merge queue run the tests I moved?

Check the test step on the [merge group SHA](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#merge_group) before comparing runner prices. A successful job can have a skipped test step. Try one trusted Linux job that runs for both `pull_request` and `merge_group`.

Replay [Homebrew PR 25167](https://github.com/Homebrew/brew/pull/25167) from this repository with Python 3.10+. The commands work offline.

```bash
python3 -B runner-jobs/attempts/merge_queue.py
python3 -B runner-jobs/attempts/test_merge_queue.py
```

The [sample](merge_queue.json) contains four selected jobs from each of [PR attempt 1](https://github.com/Homebrew/brew/actions/runs/51835411076/attempts/1), [PR attempt 2](https://github.com/Homebrew/brew/actions/runs/51835411076/attempts/2) and the [merge queue](https://github.com/Homebrew/brew/actions/runs/51841336603/attempts/1). Three successful PR windows appear again under new IDs on retry. Their names, labels, start and finish times and results match. Count them once. Count the failed online job and its fresh retry separately.

The [PR checkout](https://github.com/Homebrew/brew/commit/4c5a9873982605243a0163f7ac8d137de143ae48) and [queue checkout](https://github.com/Homebrew/brew/commit/7b69e9a0f4a13f3dbf03e3174e532f2415bc285a) had the same Git tree and parents. The [workflow condition](https://github.com/Homebrew/brew/blob/7b69e9a0f4a13f3dbf03e3174e532f2415bc285a/.github/workflows/tests.yml#L402-L413) runs `Run brew tests` on pull requests and skips it for online entries in the queue. The [Linux entry](https://github.com/Homebrew/brew/actions/runs/51841336603/job/160272587693) and the [online entry](https://github.com/Homebrew/brew/actions/runs/51841336603/job/160272587867) both show successful jobs.

| Selected pair | PR job-seconds including retries | Queue job-seconds | Queue test steps passed | Modeled credits per passing queue job |
| --- | ---: | ---: | ---: | ---: |
| Linux | 972 | 861 | 2 of 2 | 0.106925 |
| Online | 1,250 | 134 | 0 of 2 | Undefined |

For each pair, add all its observed job windows across both events. Divide by the number of queue jobs where both the job and test step passed. Linux uses `(972 + 861) / 60 × 0.007 / 2` at the [four-vCPU, 16 GiB rate](https://getfloo.com/docs/guides/github-actions-runners#runner-rates). The online pair consumed time without contributing a queue test pass. That matches its event policy.

The [standard public jobs were free](https://docs.github.com/en/billing/concepts/product-billing/github-actions). The model holds durations fixed and excludes other jobs, plan fees and time outside GitHub job timestamps. The sample covers one PR and its final group. It cannot establish Floo performance or a general policy for groups containing multiple PRs.

For a private comparison, [connect one repository](https://getfloo.com/docs/guides/github-actions-runners#first-linux-job) and change one eligible job’s label to `floo-4vcpu-ubuntu-2404` on a trusted trial branch. Preserve triggers, conditions, check names and permissions. Check both events on the expected commits, including the latest queue SHA after a regroup. Compare the test reports and [actual charges](https://getfloo.com/docs/guides/github-actions-runners#job-receipt). Restore the old label if the expected step is missing or skipped.
