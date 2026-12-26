# What still needs attention after cancelling CI?

Check the GitHub run, the latest Floo job record and the resources your steps created. Each can finish at a different time.

## Rehearse without an account

From this repository's root with Python 3.10+, run

```bash
python3 -B runner-jobs/stop/check.py
python3 -B runner-jobs/stop/test_check.py
```

The sample uses invented data. Job 1 is still queued. Job 2 was cancelled after starting and has a reported cost of $0.00175. Job 3 was cancelled without a recorded start. Job 4 disappeared from the latest export. Check it in GitHub. Job 5 is running when first observed. This does not establish when the cap took effect.

The nine tests use a fake Docker client. Both commands work offline.

## Check a specific incident

1. Pause the source of unwanted pushes or retries. Save the affected GitHub run IDs. [Cancel the unwanted runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/cancel-a-workflow-run) and check that each reached a terminal status. Keep required checks intact.
2. For the same Floo org, save the output of `floo billing spend-cap get --json` as `cap.json` and two [runner jobs responses](https://getfloo.com/docs/api-reference/github-runners/list-github-runner-jobs) as `before.json` and `after.json`, oldest first. Keep these files in a private directory outside the repository and CI logs. Set `REPORT_DIR` to its absolute path. Do not delay cancellation to save a snapshot.
3. Pass those three file paths to the script in that order. It reads local files only. The API returns at most 50 recent jobs. A missing ID needs follow-up. A retry with a different ID counts separately.

```bash
python3 -B runner-jobs/stop/check.py "${REPORT_DIR:?}/cap.json" "$REPORT_DIR/before.json" "$REPORT_DIR/after.json"
```

The report shows the latest observed cost per job. Null means no cost reported. Costs can arrive later. Reconcile charges after metering settles. Check [billing authority and enforcement](https://getfloo.com/docs/cli/billing#balance) separately for monthly credits. Confirm outstanding runs in GitHub before restoring spending authority.

## Check Docker cleanup locally

Use a trusted local engine on a Unix socket and a trusted, already cached `alpine:3.22` image. Confirm the socket connects directly to your own machine. The script rejects remote context URLs and a `DOCKER_HOST` override. It cannot detect a forwarded socket.

```bash
python3 -B runner-jobs/stop/cleanup.py
```

The script runs a fixed sleep command as a non-root user with networking disabled and a read-only named volume. It stops the container, checks that [removing it with `-v`](https://docs.docker.com/reference/cli/docker/container/rm/) left the named volume, then removes that volume. Expect `trial containers=0 volumes=0`.

If the process dies before its final check, look for the printed trial name and the label `example.job-check=<trial name>` on both resources. Confirm ownership before removing either. Keep shared volumes, images and other jobs untouched. This tests local Docker behavior. It cannot establish when a hosted VM ends or what it costs.

## Did every unwanted attempt stop?

A release waiting for a [GitHub concurrency group](../release-queue) can be missing from the runner list. Start with the intended cancellations in GitHub. Use one row per attempt and job, plus a row for any pending request without a known job.

```bash
python3 -B runner-jobs/stop/reconcile.py
python3 -B runner-jobs/stop/test_reconcile.py
```

In the synthetic incident, A was cancelled with $0.00175 reported. B is pending with no known job ID. C is still queued at an org limit. D is marked closed but its job has fallen out of the latest snapshot. Check B, C and D before restoring capacity. A charge can change after cancellation.

For saved files, pass a JSON array and the latest jobs snapshot as two paths after `reconcile.py`. Keep exports private. A normalized row looks like `{"id":"A","stage":"closed","job_id":2}`. Use distinct IDs and the stages `pending`, `active` or `closed` from your review of GitHub. Set `job_id` to the numeric Actions job ID or null when unknown. Supply the job snapshot in [the sample’s](sample.json) `after` shape.

`check_runs` names unresolved or conflicting records. `missing_charge` means no amount could be confirmed for that row. `reported_usd` sums available amounts for linked IDs only. The script cannot find an omitted attempt, prove a final bill or decide whether to restore capacity.
