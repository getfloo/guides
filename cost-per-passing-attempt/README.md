# Cost per passing attempt

Run `python3 cost-per-passing-attempt/check.py` from the repo root with Python 3. Five synthetic attempts cost 0.50, with two unique passes and a 0.25 cost per pass. No hosted service, live pricing or provider benchmark is exercised.

## Which runner costs less per passing commit?

Trial A costs less in total. Trial B gets both commits through the required checks at a lower cost per passing commit. The charges in [commits.csv](commits.csv) are synthetic. Neither letter represents a provider.

From the repository root with Python 3.10+:

```sh
python3 cost-per-passing-attempt/commits.py cost-per-passing-attempt/commits.csv --required node postgres
python3 cost-per-passing-attempt/test_commits.py
```

```text
A: 1/2 passed, 0.14 USD, 0.1400 per passing commit
B: 2/2 passed, 0.18 USD, 0.0900 per passing commit
```

Divide all charges for the required checks by the number of distinct commits that passed them together at least once. Report the pass count too. Zero passes leave the ratio undefined. This is a historical measure. A later failure still counts toward cost and can still block a merge.

## Does rerunning one failed job count?

[GitHub lets you rerun failed jobs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs) in the same workflow run. In trial A, Node passes and Postgres fails. The Postgres retry passes. Its second success costs money but adds no new passing commit. The next commit has a cancelled Postgres check. It adds cost and no pass.

For each run, start with one result per required job. For each later attempt, supply only the jobs that ran again. The script replaces those results and retains the others. Two separate workflow runs that each passed half the checks cannot qualify together.

## Compare your own checks

1. Use one repository, one workflow and the same commit set for both trials. Hold job definitions, dependency versions, cache conditions and runner resources constant. Pick the same observation window and include every failed run within it.
2. Copy [the sample CSV](commits.csv). Use a unique trial name per configuration. Record the full commit SHA, workflow run ID, attempt number starting at one and a stable job name for each execution. Give matrix entries separate names. Include only the required checks listed on the command line. Use `success`, `failure` or `cancelled`. Wait for pending work to finish and investigate any skipped or missing jobs before comparing.
3. Enter each attempt's actual nonnegative charge in one common unit. Use zero only when the attempt was free on the billing basis you selected. Do not mix credits and dollars or assign the whole workflow bill to each job. Check [GitHub billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) and the other runner's usage statement. Keep queue time, plan fees and unrelated jobs separate.

The script checks duplicate rows, gaps in attempt numbers and unequal commit sets. It cannot detect an omitted final attempt, a missing run absent from both trials or a difference in workload. Reconcile the export before drawing conclusions.

[Compare a GitHub Actions job on Floo and Ubuntu](https://getfloo.com/docs/guides/github-actions-runners#compare-one-github-actions-job-on-floo-and-ubuntu) · [Run Node, Python and Docker checks offline](https://getfloo.com/blog/best-github-actions-runner-node-python-docker)
