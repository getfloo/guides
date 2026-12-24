# Can I move one Postgres worker check to a different GitHub Actions runner?

Keep the syntax check on `ubuntu-24.04`. Change only the recovery job to `floo-2vcpu-ubuntu-2404`, then restore the original workflow byte for byte. The recovery job tests whether two workers can finish the same queued report.

## Run locally

From the repo root, use Python 3.10+ and a local Docker engine on a Unix socket. The first command downloads a pinned Postgres 17 Alpine image if you need it. Skip it when the image is cached.

```sh
docker pull "$(cat worker-recovery-ci/image.txt)"
```

```sh
python3 worker-recovery-ci/check.py
python3 worker-recovery-ci/runner_switch.py
```

Expect these results and a one-line runner change.

```text
busy: second worker skipped job 7, no partial report visible
retry: one completed job and one report for 4200 cents
replay: no pending job, one unchanged report
```

The database runs without a network or published port. The script removes the container and volume when it exits. The runner check rejects an edit to both jobs, a renamed check, a permission change and a label array. Neither script dispatches a workflow.

## What puts the job back in the queue?

The [same SQL statement](check.py) claims one row with [SKIP LOCKED](https://www.postgresql.org/docs/17/sql-select.html#SQL-FOR-UPDATE-SHARE), marks it complete and inserts the report. A second session skips the locked row. Closing the first session before commit rolls both writes back. The next poll finds the pending row. After commit, another poll finds no work.

A [private worker](https://getfloo.com/docs/guides/multi-service-routing#can-i-keep-the-reporting-api-and-export-worker-private) can poll this queue. Your app must schedule the next poll. Keep this transaction short. For a long tool call, [claim with a lease](https://getfloo.com/docs/guides/send-http-tasks-to-a-python-worker#what-if-a-release-interrupts-a-job) and reconcile external effects separately. A database rollback cannot undo an email or payment.

## Inspect the runner change

[trial.yml](trial.yml) is an inactive example for a trusted private repository. With [actionlint](https://github.com/rhysd/actionlint) installed, check both files locally.

```sh
(
  set -eu
  d=$(mktemp -d)
  trap 'rm -f "$d/candidate.yml"; rmdir "$d"' EXIT
  python3 worker-recovery-ci/runner_switch.py "$d/candidate.yml"
  actionlint -config-file worker-recovery-ci/actionlint.yaml worker-recovery-ci/trial.yml "$d/candidate.yml"
)
```

The script checks this exact two-job template. GitHub requires a runner to satisfy [all labels in an array](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job). A list containing both providers' labels is not a fallback. Keep the original `runs-on` value for rollback, including its Ubuntu version.

For a hosted comparison, use the [manual same-commit trial](https://getfloo.com/docs/guides/github-actions-runners#compare-one-github-actions-job-on-floo-and-ubuntu) with trusted code only. Compare queue time, execution time and actual charges separately. This local check establishes no hosted performance or price.
