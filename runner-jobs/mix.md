# Which builds should move off GitHub-hosted runners?

Keep occasional public PR checks on standard GitHub-hosted runners. For a separate private repository, compare **the same private jobs** with the same remaining monthly allowance on every route.

Run from the repository root with Python 3.10+. All inputs are synthetic. No workflow runs.

```bash
python3 -B runner-jobs/peak/mixed.py
python3 -B runner-jobs/peak/mixed.py --public 30 --private 717 --remaining-usd 6
python3 -B runner-jobs/attempts/night.py
python3 -B runner-jobs/test_mix.py
```

## Public checks and private builds

Assume 30 public jobs, an existing GitHub Team plan and ten-minute private Ubuntu x64 jobs. [Standard public checks](https://docs.github.com/en/billing/concepts/product-billing/github-actions) cost zero compute on GitHub. Keep those repositories outside the Floo installation. [Larger runners](https://docs.github.com/en/billing/reference/actions-runner-pricing) are billed even in public repositories.

- GitHub Team has [$18 of included compute](https://docs.github.com/en/billing/reference/product-usage-included). At $0.006 per started minute on standard two-core Linux this covers 300 whole private jobs. Substitute the remaining dollar amount after other usage.
- [Floo Pro](https://getfloo.com/docs/guides/github-actions-runners#monthly-linux-bill) costs $25 with 25 shared credits. The model adds Pro only if at least one job moves. It uses the regular two-vCPU 8 GiB label at 0.0035 credits per minute, billed by the second, with $1 per extra credit. It assumes no other Floo usage.
- The GitHub-only route subtracts the allowance once. The split keeps as many whole private builds on GitHub as the allowance covers, then runs overflow on Floo. Moving all private jobs leaves the GitHub allowance unused. The public jobs stay where they are in all three cases.

| Private jobs | GitHub only | Split | All private jobs on Floo |
| ---: | ---: | ---: | ---: |
| 716 | $24.96 | $25 | $25.06 |
| 717 | $25.02 | $25 | $25.095 |
| 720 | $25.20 | $25 | $25.20 |
| 721 | $25.26 | $25 | $25.235 |

These amounts exclude the unchanged GitHub subscription, storage, taxes and top-up timing. They assume equal billed durations. A slower checkout or different cache hit rate can reverse a small difference. Include failed attempts in the job count. Compare [passing revisions](receipts.md) when outcomes differ.

## Intermittent overnight checks

A passing one-minute test can still miss a five-minute deadline. Begin with the expected schedule, including slots with no observed job. Compare that list to the [workflow runs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) and [settled charges](https://getfloo.com/docs/guides/github-actions-runners#job-receipt).

[The sample](attempts/night.csv) has four scheduled slots across midnight. Job 102 passes in 60 seconds, after 200 seconds to queue and 60 seconds waiting. The result arrives 320 seconds after the intended start. Jobs 103 and 104 share a slot. Both charges count, and the retry finishes on time. Two of four slots have a passing result within 300 seconds. The fourth remains unobserved. The four observed jobs cost $0.01225 in this example.

For your own private CSV, pass its path to `night.py`. Supply one final row per observed job ID, with timezone-aware timestamps, pass or fail, and a settled dollar amount. Use the original scheduled instant on retries. Add an unobserved row for each missing slot. Verify the workflow, commit and test selection before grouping attempts. Resolve cancellations and pending receipts separately before using this sample format. Queue and run timestamps cannot reconstruct the bill. A missing run in a partial export proves neither a drop nor a zero cost.

## Is Pro worth buying for one private nightly suite?

Keep standard public checks on GitHub. They consume none of the private allowance. For trusted private jobs, compare the added cost on a plan you already pay for with the full cost of a new plan.

From the repository root with Python 3.10+ run

```bash
python3 -B runner-jobs/peak/overnight.py
python3 -B runner-jobs/peak/overnight.py --github-usd 0.18 --unused-pro-credits 0.10 --floo-seconds 206
python3 -B runner-jobs/peak/test_overnight.py
```

The default is 30 private attempts in one billing period, each taking 121 billed seconds on either host. Both hosts use two-core Linux x64. Include setup and retries. Substitute your own durations with `--github-seconds` and `--floo-seconds` and the total attempt count with `--attempts`. The model assumes equal attempts of a fixed duration on each host. Rounding an average can give the wrong total for jobs of varying lengths.

| Choice | Calculation | Added cost |
| --- | --- | ---: |
| GitHub with $0.18 of included compute left | [Round each job](https://docs.github.com/en/billing/reference/actions-runner-pricing) to 3 minutes. Deduct $0.18 from 90 × $0.006. | $0.36 |
| Existing paid Pro with no unused monthly credits | 3,630 seconds at [0.21 credits per hour](https://getfloo.com/pricing) for two vCPUs and 8 GiB. | $0.21175 |
| New Pro for this suite | The $25 fee includes 25 credits. | $25 |

For the existing Pro case, 205 seconds per Floo attempt still costs less than GitHub. At 206 seconds the usage is worth $0.36050. With 0.10 monthly credits otherwise expiring, the same 206 seconds costs $0.26050 extra. If GitHub covers all 90 minutes, staying costs $0 extra.

Use only [monthly credits that would expire](https://getfloo.com/docs/guides/budget-controls#monthly-credits) for `--unused-pro-credits`. Reserve credits for other work first. Extra credits retain value at $1 each. The comparison excludes taxes, storage and card charge timing. Each automatic top-up buys 10 credits for $10. A plan started solely for CI adds the full fee. Starter excludes runners.

Compare the same private revision and test selection. Check the [deadline replay](attempts/night.py) separately. A lower charge cannot tell you whether the result arrived on time.
