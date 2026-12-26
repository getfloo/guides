# Why did GitHub Actions minutes remain after moving CI to Floo?

Each workflow chooses its own runners. Moving a test job leaves [CodeQL default setup](https://docs.github.com/en/code-security/concepts/code-scanning/setup-types) on its configured runners. Check the labels on each analysis job before budgeting for a private repository.

## Replay four revisions

Run with Python 3.10+ from the repository root. The example reads [36 public job records](jobs.csv) offline. It never runs a scan or changes settings.

```bash
python3 -B runner-jobs/codeql/split_cost.py --remaining 20
python3 -B runner-jobs/codeql/test_split_cost.py
```

| PR head | CI on Floo | Package on Floo | CodeQL on GitHub | Private minutes |
| --- | --- | --- | --- | ---: |
| `258a0e88` | [Failed](https://github.com/getfloo/floo-cli/actions/runs/51687381475) | [Passed](https://github.com/getfloo/floo-cli/actions/runs/51687381454) | [Passed](https://github.com/getfloo/floo-cli/actions/runs/51687379600) | 9 |
| `60182b39` | [Passed](https://github.com/getfloo/floo-cli/actions/runs/51687793508) | [Passed](https://github.com/getfloo/floo-cli/actions/runs/51687793482) | [Passed](https://github.com/getfloo/floo-cli/actions/runs/51687787348) | 7 |
| `1267512f` | [Failed](https://github.com/getfloo/floo-cli/actions/runs/51733214196) | [Passed](https://github.com/getfloo/floo-cli/actions/runs/51733214292) | [Passed](https://github.com/getfloo/floo-cli/actions/runs/51733211184) | 7 |
| `55da41ae` | [Passed](https://github.com/getfloo/floo-cli/actions/runs/51733510783) | [Passed](https://github.com/getfloo/floo-cli/actions/runs/51733510872) | [Passed](https://github.com/getfloo/floo-cli/actions/runs/51733507008) | 8 |

For each head, count one pass when the three selected workflows succeed. Include the failed revisions' time. This sample uses first attempts only. Coverage and publication skipped on every head. Analysis completion says nothing about findings or branch protection.

## Price the two parts separately

- **Floo.** Four test jobs used 569 seconds on `floo-4vcpu-8gib-ubuntu-2404`. Four summaries and four package builds used 67 seconds on `floo-2vcpu-4gib-ubuntu-2404`. At [0.005 and 0.0025 credits per minute](https://getfloo.com/docs/guides/github-actions-runners#runner-rates), the estimate is 0.050208 credits total, or 0.025104 per passing revision. Use [metered costs](https://getfloo.com/docs/guides/github-actions-runners#job-receipt) for billing.
- **GitHub.** Sixteen `ubuntu-latest` CodeQL jobs used 1,434 seconds. [Standard public compute](https://docs.github.com/en/billing/concepts/product-billing/github-actions) costs $0. In a private model with identical durations, [round each job up](https://docs.github.com/en/billing/reference/actions-runner-pricing) before adding. The result is 31 minutes. Rounding once gives only 24.

Set `--remaining` to your unused standard Linux minutes before this batch. At $0.006 per excess minute, 20 remaining leave 11 billable minutes, or $0.033 per passing revision. Zero remaining gives $0.093 per pass. At least 31 cover the sample. The model assumes access to CodeQL and standard GitHub Linux x64 two-core pricing. It excludes plan fees, security licenses, storage and VM time outside GitHub's timestamps.

For your own report, group jobs by repository, full head SHA, workflow path and attempt. Include `dynamic/github-code-scanning/codeql` even when the repository has no CodeQL YAML. Reconcile the separate providers' receipts before deciding which work to move.
