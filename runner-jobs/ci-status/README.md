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
