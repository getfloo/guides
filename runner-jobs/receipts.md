# Did cheaper CI pass the same tests on the same code?

Match one GitHub job to one Floo charge with the numeric job ID. Count the charges from failed and cancelled attempts as well as the final pass.

From this repository's root, run the synthetic comparison with Python 3.10+.

```bash
python3 -B runner-jobs/receipt_sample.py | python3 -B runner-jobs/compare_receipts.py -
python3 -B runner-jobs/test_compare_receipts.py
```

| Two revisions | Successful jobs | Earlier failure and cancellation | Total | Per passing revision |
| --- | ---: | ---: | ---: | ---: |
| Baseline | $0.20 | $0.04 | $0.24 | $0.12 |
| Candidate | $0.16 | $0 | $0.16 | $0.08 |

Job 1001 appears twice. The later $0.02 replaces its provisional $0.01. Job 1002 was cancelled after starting and cost $0.02. All amounts, test reports and revisions are invented.

## Build a comparison file

Run `python3 -B runner-jobs/receipt_sample.py` to see the JSON shape. Keep private exports outside the repository. Use one repository, one full workflow per variant and revision, and full reruns only. Include every job in the workflow. Partial reruns and jobs without a Floo charge need separate reconciliation.

1. Before the trial, fix the repository, revision list and required job names, including matrix values. Under each job, list the exact test IDs including parameters. Set `scope` to the same measurement settings on both sides. Include the tool version, source roots, exclusions, branch mode and thresholds.
2. Under each revision set `sha` to the full checked-out commit from `git rev-parse HEAD`. If GitHub reports a different run head, also set `head_sha` to that expected value. Compare the same tested merge on both sides.
3. Use [all GitHub attempts](attempts#read-a-real-job-without-scheduling-one). Copy each run ID and its latest attempt number into `run_id` and `attempts` from the run record. Flatten all pages into `jobs`. Keep each job's `id`, `run_id`, `run_attempt`, `name`, `head_sha` and `conclusion`.
4. For every successful final job, attach `proof` from trusted test and coverage reports. Include the job ID, tested SHA, measured scope and all case IDs with their results. Include covered lines as `file:line` and taken [branches](https://coverage.readthedocs.io/en/latest/branch.html) as `file:source->destination`. This example requires nonempty line and branch evidence for each check. Equal percentages can cover different paths.
5. Put saved [Floo jobs responses](https://getfloo.com/docs/api-reference/github-runners/list-github-runner-jobs) in `snapshots`, oldest first. Capture them while the jobs are visible and refresh after metering settles. The reader keeps the last observation of each job ID. It checks the repository, job name and result against the run. Each response has at most 50 recent jobs. The org total cannot fill a missing receipt.

Pass the path to your combined JSON file in place of `-`. The comparison prints individual receipts and divides each side's observed job charges by its distinct passing revisions. It withholds the comparison if a revision fails, a report changes or a receipt is missing. A null cost is unknown. Check every variant's job list, reports and settled charges against the original sources. The script cannot detect a whole run omitted from the plan or authenticate the reports. This measures job charges for the supplied runs only. Account for plan fees and included usage separately.
