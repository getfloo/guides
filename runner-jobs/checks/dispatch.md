# Why did my runner comparison finish without two test results?

The [comparison workflow](https://getfloo.com/docs/guides/github-actions-runners#compare-one-github-actions-job-on-floo-and-ubuntu) has one job definition and two matrix entries. GitHub checks the [job condition before expanding the matrix](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idif).

| What you see | What to check first |
| --- | --- |
| No Run workflow button | Put the workflow with `workflow_dispatch` on the default branch. [Manual runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) require write access. |
| Comparison skipped | The example requires a private repository and the default branch. Selecting a feature branch skips the job before either runner is requested. |
| One side stays queued | Check that job's requested labels. For Floo, verify the [selected repository and org](https://getfloo.com/docs/cli/runners#check-the-connection), credits and capacity. |
| Checkout fails after assignment | Inspect checkout logs, the checkout action policy and contents read permission. Keep deployment credentials out of the test. |
| Only one job passed on a retry | Check when each job started. A new ID can refer to an earlier result. Re-run the full pair if you need a fresh comparison. |

## Rehearse offline

Run from the repository root with Python 3.10+. Synthetic cases include a public repository, a feature branch, a tag, mixed labels, a missing assignment and an incomplete retry.

```bash
python3 -B runner-jobs/checks/test_dispatch.py
```

The tests model the guide's condition. They cannot check live GitHub policy, installation scope or queue capacity.

## Read an existing attempt

Use an authorized GitHub CLI with Actions read access. Set the four values from the trusted manual run you want to check. Use the repository in owner/name form, numeric run ID and attempt, and the full lowercase commit SHA. Keep private exports local.

```bash
attempt_path="repos/${REPO:?}/actions/runs/${RUN_ID:?}/attempts/${ATTEMPT:?}"
start=$(gh api "$attempt_path" --jq .run_started_at)
gh api --paginate --slurp "$attempt_path/jobs?per_page=100" |
  python3 -B runner-jobs/checks/dispatch.py "$RUN_ID" "$ATTEMPT" "${HEAD_SHA:?}" --attempt-started-at "${start:?}"
```

Use the [jobs for one attempt](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt). The checker expects exactly two successful jobs named `compare (ubuntu-latest)` and `compare (floo-2vcpu-ubuntu-2404)` with recorded runner IDs, start and completion times. It prints the numeric job IDs in that order. Supply the [attempt start](https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run-attempt) on every retry. [Replay a carried result](README.md#replay-three-retries) before counting a second sample.

For an existing [Blacksmith Linux](https://docs.blacksmith.sh/blacksmith-runners/overview) job, use `blacksmith-2vcpu-ubuntu-2404` instead of `ubuntu-latest` as the first matrix entry. Append `--baseline blacksmith-2vcpu-ubuntu-2404` to the checker command. Use this only if that runner is already connected. Combining provider labels in one job requires a single runner matching both.

A label is a request. Check the actual assignment and checked-out SHA in the logs. Match the second job ID to its [Floo receipt](https://getfloo.com/docs/guides/github-actions-runners#job-receipt). Inspect test output before changing the original job. Restore its previous label on a new commit to [roll back](rollback.md).
