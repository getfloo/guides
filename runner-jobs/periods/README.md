# Which workflow changed when total runner spend stayed flat?

Run from the repository root with Python 3.10+. Both weeks are synthetic.

```bash
python3 -B runner-jobs/periods/sample.py | python3 -B runner-jobs/periods/compare.py
python3 -B runner-jobs/periods/test_periods.py
```

| Repository ID / workflow ID | Prior week | Current week | Change |
| --- | ---: | ---: | ---: |
| 1 / 10 | $0.70 | $0.50 | −$0.20 |
| 2 / 20 | $0.00 | $0.20 | +$0.20 |

In both weeks, the newest 50 jobs cost $0.01 each on workflow 10. An older $0.20 charge moves to a failed job on workflow 20. A second job on workflow 20 was cancelled before a runner started. It has no reported cost. The checker counts it separately. A job cancelled after starting still needs a settled amount.

Look at the failed step and retries before changing size. A dollar increase alone says nothing about CPU or memory pressure.

## What counts as a complete input?

This is a local ledger format. The [Floo jobs response](https://getfloo.com/docs/api-reference/github-runners/list-github-runner-jobs) returns at most 50 recent jobs and an org total for this month. It cannot fill this example. A [dated sandbox export](https://getfloo.com/docs/cli/billing#sandboxes) still needs a verified link from each billed resource to the job that ran.

Use only a trusted, authorized export. Each side has an independently supplied scope, immutable snapshot identifier, page count, row count, metered total and unattributed amount. A snapshot must be closed and reconciled upstream. The checker cannot detect an omission if the source rewrites all counts and totals to match. Never infer completeness from polling.

- Use two adjacent equal-length UTC date windows. Include the start and exclude the end. Both cover the same authorized scope. Reject stale pages and get a fresh snapshot if late charges arrive.
- Number pages from 1 and copy the scope, snapshot and both dates onto each. Include each numeric job ID once per window. Use stable repository and workflow IDs from trusted job metadata. Count each rerun under its own job ID.
- Sum charges for the actual job within that window in integer millionths of a US dollar. A job spanning midnight can have a slice in each window. Never copy the lifetime cost into both. Keep settled zero distinct from a missing meter.
- Use `no_runner` with a null amount only for a confirmed cancellation before start. Hold the comparison on unknown charges, missing pages, duplicate jobs, unmatched spend or a total mismatch.

## Reproduce a missing page

```bash
python3 -B runner-jobs/periods/sample.py |
  python3 -c 'import json,sys; d=json.load(sys.stdin); d["current"]["pages"].pop(); print(json.dumps(d))' |
  python3 -B runner-jobs/periods/compare.py
```

Expect a nonzero exit and `Hold: missing page`. The tests also remove only the cancellation. The amount still reconciles but the row count fails.
