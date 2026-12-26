# Can the required check pass before coverage fails?

Yes. In [CLI run 51733400328](https://github.com/getfloo/floo-cli/actions/runs/51733400328), the [test](https://github.com/getfloo/floo-cli/actions/runs/51733400328/job/159927413510) passed. The [summary](https://github.com/getfloo/floo-cli/actions/runs/51733400328/job/159928466867) passed at 05:41:55 UTC. The [coverage job](https://github.com/getfloo/floo-cli/actions/runs/51733400328/job/159927413831) failed 169 seconds later. The [workflow](https://github.com/getfloo/floo-cli/blob/3110e1087444702095ac2297d0bd4d5fe782f3c0/.github/workflows/ci.yml#L99-L145) makes `pr-check` depend on `test` alone and skips coverage on pull requests.

Run the fixed sample offline from the repository root with Python 3.10+.

```bash
python3 -B runner-jobs/ci-status/status.py
python3 -B runner-jobs/ci-status/test_status.py
```

## What counts as a pass?

[All 16 runs](https://api.github.com/repos/getfloo/floo-cli/actions/workflows/ci.yml/runs?created=2026-12-25..2026-12-25&per_page=100) created on December 25, 2026 UTC used the same CI workflow file. All had one attempt. The [48 records](jobs.csv) include ten expected coverage skips, two PR test failures, a cancelled PR test and the failed push coverage job.

| Event | Runs | Passing summaries | Successful workflows | Estimated credits across all runs |
| --- | ---: | ---: | ---: | ---: |
| Push to main | 6 | 6 | 5 | 0.218292 |
| Pull request | 10 | 7 | 7 | 0.125500 |

For pushes, the same work costs an estimated **0.036382 credits per passing summary** or **0.043658 per successful workflow**. The definition changes the denominator. A failed coverage step says nothing about how many lines the tests covered. Keep the same test selection, exclusions and thresholds for a runner comparison.

[Rates](https://getfloo.com/pricing#pricing-schedule) are 0.005 credits/minute for the 4-vCPU, 8-GiB test and coverage jobs and 0.0025 for the 2-vCPU, 4-GiB summary. The model multiplies each non-skipped job's start-to-finish seconds by its rate, divides by 60 and rounds after summing. It includes work before cancellation, excludes plan fees and cannot see setup outside GitHub timestamps. Match [metered charges](https://getfloo.com/docs/guides/github-actions-runners#job-receipt) by job ID before making a spending decision.

## Where did the time go?

The columns after coverage are in seconds. The failed push above breaks down as follows.

| Column | From | To | Seconds |
| --- | --- | --- | ---: |
| `before` | Test job created | Summary created | 159 |
| `wait` | Summary created | Summary started | 8 |
| `job` | Summary started | Summary finished | 4 |
| `tail` | Summary finished | Last running job finished | 169 |

The summary did not exist while its dependency ran. Across the 16 summaries the created-to-started interval ranged from five to ten seconds. It can include time outside the runner provider's control. The public timestamps cannot isolate capacity wait. Adding up parallel job durations answers a different question from timing the workflow.

To check the source, use each `run` number in the [all-attempt jobs endpoint](https://api.github.com/repos/getfloo/floo-cli/actions/runs/51733400328/jobs?filter=all&per_page=100). The CSV preserves the reported head SHA, which can differ from the PR merge commit checked out. Treat the [cancelled workflow](https://github.com/getfloo/floo-cli/actions/runs/51732204870) separately from test failures even though its summary failed.

## Should I resize a Rust coverage job or fix setup first?

Fix setup first if the tool never runs. In [three pushes](coverage.csv) the coverage jobs ended after 64 combined seconds. All three failed installing `cargo-tarpaulin`. The [first attempt](https://github.com/getfloo/floo-cli/actions/runs/51401550077/job/158821916746) never reached `Run coverage`. Cost per successful coverage job is undefined.

The [later workflow](https://github.com/getfloo/floo-cli/blob/936900f946884705bf596608e9c534091e96f1a5/.github/workflows/ci.yml#L103-L128) requests version 0.39.0 with the `wasm` feature and disables default features. All ten installs succeeded. Nine coverage jobs passed. The [failed job](https://github.com/getfloo/floo-cli/actions/runs/51733400328/job/159927413831) ran for 332 seconds and stays in the total.

| Later workflow, ten jobs | Seconds |
| --- | ---: |
| Cargo cache step | 172 |
| Installing the coverage tool | 1,080 |
| Running coverage | 1,358 |
| Other time inside the jobs | 191 |
| **Total job time** | **2,801** |

The 84 seconds from job creation to start across those jobs sit outside the table. GitHub timestamps cannot isolate the provider queue. The cache paths cover the registry, Git dependencies and `target`. They omit the default [Cargo executable directory](https://doc.rust-lang.org/cargo/commands/cargo-install.html). A successful cache step alone cannot establish a hit.

### When would 4 GiB cost more than 8 GiB?

At [list rates](https://getfloo.com/docs/guides/github-actions-runners#runner-rates), `floo-4vcpu-8gib-ubuntu-2404` costs 0.005 credits per minute. The ten job windows give 0.025935 estimated credits per pass. A move to `floo-4vcpu-4gib-ubuntu-2404` at 0.004 credits per minute breaks even at 3,501.25 total seconds for the same nine passes.

Run these offline with Python 3.10+ from the repository root.

```bash
python3 -B runner-jobs/ci-status/coverage_cost.py --extra-seconds 700
python3 -B runner-jobs/ci-status/coverage_cost.py --extra-seconds 701
python3 -B runner-jobs/ci-status/coverage_cost.py --passes 8
python3 -B runner-jobs/ci-status/test_coverage_cost.py
```

At 700 extra job seconds the smaller size costs less. At 701 it costs more. Include work before cancellation and all retries in the candidate total. The calculator stops the comparison at eight passes. Equal counts still require you to match the passing revisions, test selection and coverage reports. Check peak memory before changing the label.

The [sample](coverage.csv) includes every [push to the CLI CI workflow from December 23 through 25, 2026 UTC](https://api.github.com/repos/getfloo/floo-cli/actions/workflows/ci.yml/runs?event=push&created=2026-12-23..2026-12-25&per_page=100). Each run had one coverage job and one attempt. `workflow` is the first ten hex characters of the SHA-256 digest of the CI file at the reported head. Use the run ID in the [jobs API](https://api.github.com/repos/getfloo/floo-cli/actions/runs/51401550077/jobs?filter=all&per_page=100) to inspect steps. A blank coverage duration means the step was skipped.

The December 25 rows also appear in the summary analysis above. Count each job once. The two workflow groups ran different revisions. These observations cannot establish why an installation failed or how a smaller runner performs. The estimate excludes plan fees and any metered time outside the job window.

## Which cancelled jobs count toward cost per pass?

Keep the work that ran. In the [December 25 cancellation](https://github.com/getfloo/floo-cli/actions/runs/51732204870), the test had an assigned runner, 19 timed steps and a 136-second job window. The failed summary added three seconds on a smaller runner.

```bash
python3 -B runner-jobs/ci-status/cancellations.py
python3 -B runner-jobs/ci-status/test_cancellations.py
```

Across the ten PR workflows, the estimated 0.125500 credits divided by seven successful workflows gives **0.017929 credits per pass**. Dropping the cancelled workflow yields 0.016292. A hypothetical alternative at 0.017 credits per pass looks more expensive only when the cancelled work is omitted. Keep the required checks, revisions and measurement window fixed before choosing.

In [jobs.csv](jobs.csv), `assigned` records whether GitHub reported a positive runner ID. `timed_steps` counts successful, failed or cancelled steps with both timestamps. The replay requires both signals and ordered job timestamps for each non-skipped job. If any are missing, it withholds the estimate. These checks are conservative screening rules for GitHub timing data. Use [settled receipts](https://getfloo.com/docs/guides/github-actions-runners#job-receipt) for actual spend.

## Can a cancelled job show a start without an assignment?

Yes. These [four other workflows](cancelled.csv) have zero successful workflows between them. Cost per successful workflow is undefined. Keep them separate from the December 25 sample.

| Public record | What the export shows | Decision |
| --- | --- | --- |
| [December 16 test](https://github.com/getfloo/floo-cli/actions/runs/49700897620/job/153097704740) | 351 seconds, runner ID 0, no steps | Hold the test estimate. Its failed summary still ran for three seconds. |
| [December 12 test](https://github.com/getfloo/floo-cli/actions/runs/49024965978/job/150795238483) | Positive runner ID, no steps | Check the receipt before assigning a cost. |
| [December 13 PR](https://github.com/getfloo/floo-cli/actions/runs/49067773308) | Successful test and summary, cancelled workflow | Count no workflow pass. |
| [December 11 branch run](https://github.com/getfloo/floo-cli/actions/runs/48863538239) | Four 5,075-second windows without positive runner IDs, one 229-second build with steps, one reversed interval | Hold the five ambiguous rows. The build passed. The publication job was cancelled. |

Use [all pages for each attempt](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt). Join receipts by job ID. A missing charge is unknown. For a release metric, verify the published tag and assets separately before counting a successful release.

## Can I fit two pushes between PR checks?

On December 25, 2026, the [second push](https://github.com/getfloo/floo-cli/actions/runs/51740068409) arrived 20 seconds after the [first](https://github.com/getfloo/floo-cli/actions/runs/51740024260). Each ran test and coverage on separate four-vCPU runners. The [earlier PR](https://github.com/getfloo/floo-cli/actions/runs/51739839318) was still testing. Those five jobs requested 20 vCPUs together from 06:31:26 to 06:32:25 UTC. The PR summary lifted demand to 18 from 06:32:33 to 06:32:36.

Replay the first attempt of each of these four runs in [jobs.csv](jobs.csv) from the repository root with Python 3.10+.

```bash
python3 -B runner-jobs/ci-status/stagger.py
python3 -B runner-jobs/ci-status/test_stagger.py
```

| Available vCPUs | Seconds over capacity | Smallest delay added to the second push |
| ---: | ---: | ---: |
| 20 | 0 | 0 s |
| 16 | 62 | 70 s |
| 12 | 149 | 253 s |
| 8 | 189 | Moving that push alone cannot fit the other jobs |

The replay counts each label from GitHub start up to but excluding completion. It moves the second push as a unit in one-second steps, preserving job durations and gaps. At 12 vCPUs, moving it 252 seconds still leaves one second of overlap between four jobs requesting 16 vCPUs. The [next PR test](https://github.com/getfloo/floo-cli/actions/runs/51740611916/job/159950398408) started at 06:35:31 and the first push's coverage ended at 06:35:39.

All offsets cost the same **0.099292 modeled credits** for ten jobs. Multiply four-vCPU seconds by 0.005 and two-vCPU seconds by 0.0025, then divide the sum by 60 at [these rates](https://getfloo.com/docs/guides/github-actions-runners#runner-rates). Count the failed PR jobs and omit two skipped coverage jobs. This excludes the plan fee, VM time outside GitHub's windows and other workloads.

Subtract other attached vCPUs from the [org limit](https://getfloo.com/docs/guides/sandbox-limits) before comparing. The trace shows requested sizes in one workflow. It cannot establish CPU utilization, available hosts, the org's plan, queue order or billed time.

## Should the newest push get coverage first?

With 16 available vCPUs, giving the older push the first opening gets both pushes through all checks within six minutes. With 12, giving the newer push the first opening gets one through. This is a planning example. It assumes both coverage jobs are known when choosing their order.

[Push A](https://github.com/getfloo/floo-cli/actions/runs/51740024260) arrived before [push B](https://github.com/getfloo/floo-cli/actions/runs/51740068409). Their [workflow](https://github.com/getfloo/floo-cli/blob/9a0b04bdb9c1e335ecb9d1b5dd3b85a35bc1cc57/.github/workflows/ci.yml#L99-L145) runs coverage on pushes. The summary depends on tests alone. Keep the test and summary windows of both pushes and both adjacent PRs fixed. Give the chosen coverage job its earliest uninterrupted opening at or after its recorded start, then place the other one the same way. A job can start the second another finishes.

Run from the repository root with Python 3.10+.

```bash
python3 -B runner-jobs/ci-status/coverage_deadline.py --deadline 360
python3 -B runner-jobs/ci-status/test_coverage_deadline.py
```

Measure each push from its test job's creation through its last job's completion. Both pushes passed in the observed sample, taking 281 and 274 seconds. The table assumes the same durations and results after moving coverage.

| Available vCPUs | Place first | A seconds | B seconds | Successful within 360 s | Estimated credits per on-time success |
| ---: | --- | ---: | ---: | ---: | ---: |
| 12 | A | 371 | 430 | 0/2 | Undefined |
| 12 | B | 455 | 346 | 1/2 | 0.072125 |
| 16 | A | 281 | 346 | 2/2 | 0.0360625 |
| 16 | B | 371 | 274 | 1/2 | 0.072125 |

Keep all six push jobs in the numerator, even if a push misses the deadline. At the [runner rates](https://getfloo.com/docs/guides/github-actions-runners#runner-rates), 861 seconds at 0.005 credits per minute and nine at 0.0025 cost 0.072125 credits. With no deadline, that is 0.0360625 credits per successful push in every row. The PRs skipped coverage. Counting both the failed and passing PR costs 0.0271667 estimated credits per successful PR.

Change `--deadline` to `420` and both orders meet the target twice at 16 vCPUs. If coverage gates a release, wait for its actual result. These estimates exclude plan fees and time outside GitHub's job windows. They assume fixed cache behavior and do not establish queue order or an invoice.

## Which jobs should I move off GitHub first?

At 480 private runs a month in this model, keep GitHub if you would buy Floo Pro solely for CI. With Pro already paid for and no spare monthly credits, try moving coverage and the summary first. That leaves the tests within GitHub Team's included compute.

Compare all eight placements from the example repository root using Python 3.10+.

```bash
python3 -B runner-jobs/ci-status/switch.py --batches 30
python3 -B runner-jobs/ci-status/switch.py --batches 30 --existing-pro-left 0
python3 -B runner-jobs/ci-status/switch.py --batches 60 --standard --github-heavy-percent 135
python3 -B runner-jobs/ci-status/test_switch.py
```

One batch repeats the [16 public CI runs](jobs.csv) above. Twelve workflows passed. Keep failed and cancelled work in the numerator. Skip ten PR coverage jobs. For a private monthly estimate, repeat the 38 remaining job windows and hold results fixed. The observed times are from Floo. GitHub times are assumptions.

| Job | Executions | Seconds | GitHub minutes after per-job rounding | GitHub Linux x64 | Floo label |
| --- | ---: | ---: | ---: | --- | --- |
| Test | 16 | 2,410 | 48 | Four-core larger | `floo-4vcpu-8gib-ubuntu-2404` |
| Coverage | 6 | 1,688 | 32 | Four-core larger | `floo-4vcpu-8gib-ubuntu-2404` |
| Summary (`pr-check`) | 16 | 55 | 16 | Two-core standard | `floo-2vcpu-4gib-ubuntu-2404` |

- `--github-left` is the USD remaining from [GitHub Team's $18 monthly allowance](https://docs.github.com/en/billing/reference/product-usage-included). Apply it [once across eligible jobs](https://docs.github.com/en/billing/concepts/product-billing/github-actions). [Prices](https://docs.github.com/en/billing/reference/actions-runner-pricing) are $0.012 per four-core minute and $0.006 per standard two-core minute.
- Omit `--existing-pro-left` to charge the [$25 Pro fee](https://getfloo.com/pricing) once if any job moves, including 25 credits. For an existing plan, enter only credits that would otherwise expire after other workloads. Value each additional credit at $1. Multiply the [Floo rates](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) of 0.005 or 0.0025 credits per minute by job seconds and divide by 60.
- `--standard` puts every remaining GitHub job on two cores. `--github-heavy-percent` scales GitHub test and coverage seconds relative to the observed windows before rounding. At 960 runs, 134% gives $24.84 on standard GitHub. At 135% it costs $25.56. Moving tests and coverage to a new Pro plan costs $25 in either case.

Options sort by added monthly cost, then by fewest job types moved. Divide by successful workflows before rounding. Exclude the existing GitHub fee, storage, tax, top-up timing and other workflows. Compare [settled receipts](https://getfloo.com/docs/guides/github-actions-runners#job-receipt) after a [same-commit test](https://getfloo.com/docs/guides/github-actions-runners#compare-one-github-actions-job-on-floo-and-ubuntu). Check memory, disk, CPU sharing and peak capacity separately. This replay prices jobs without scheduling them.
