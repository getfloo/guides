# Does a restored Go module cache run the same tests?

From the repository root, use Python 3.10+ and Go 1.22+.

```bash
python3 -B runner-jobs/go-cache/check.py
```

The script builds a local file proxy for one synthetic dependency. It runs 300 cart cases with empty caches, then disables the proxy and confirms that a fresh module directory misses. It copies only the module cache, rebuilds with an empty build cache and reruns with both caches warm. All three runs must pass the same 300 named subtests. [Go's `-count=1`](https://pkg.go.dev/cmd/go#hdr-Test_packages) forces the tests to run each time.

The default 4 MiB payload appears in both the downloaded zip and the extracted module. Use `--mib 64` for a larger local check. The script reports module file bytes, excluding compiled objects. It uses isolated Go settings and a synthetic module with no checksum server. Keep normal dependency verification in your project. This test measures neither remote transfer time nor runner speed.

## How many cold jobs erase the price difference?

Run the [paired cost comparison](../node-cache) on [invented charges](jobs.csv).

```bash
python3 -B runner-jobs/node-cache/compare.py runner-jobs/go-cache/jobs.csv
```

Assume private Linux x64 jobs, the same commit and tests, two shared vCPUs on Floo and two standard cores on GitHub. Assume both plans are in place and included usage is exhausted. A miss costs 180 seconds and a hit costs 60 seconds, including setup. All three attempts pass.

| Cache outcomes | Total billed seconds | [GitHub Ubuntu](https://docs.github.com/en/billing/reference/actions-runner-pricing) | [Floo 2 vCPU, 8 GiB](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) |
| --- | ---: | ---: | ---: |
| Miss, hit, hit | 300 | $0.030 | $0.0175 |
| Miss, miss, miss | 540 | $0.054 | $0.0315 |

The CSV pairs the first row on both runners. GitHub rounds each job to a whole minute at $0.006. Floo bills by the second at 0.0035 credits/minute with $1 per extra credit. Three misses on Floo cost more than one miss and two hits on GitHub. Include the [plan floor and unused credits](https://getfloo.com/docs/guides/github-actions-runners#monthly-linux-bill) when switching plans.

For your repo, keep the Go version, flags, architecture and [setup-go](https://github.com/actions/setup-go#caching-dependency-files-and-build-outputs) revision fixed. Include the relevant `go.mod` and `go.sum` paths in `cache-dependency-path`. Inspect restore and save logs. Measure disk use after checkout, restore and build. Keep failed charges in the total, divide by passing jobs and report queue time separately.

## Can I retire the worker that holds my Go cache?

Keep the self-hosted runner if another workload still needs it and moving CI would add expense without solving a capacity problem. If the worker can go away, compare the bill you can remove with the added cost of a managed runner at the same number of passes.

### Replay six public builds

The [GitHub CLI workflow](https://github.com/cli/cli/blob/0c8853fe5d5b5ec65e967daaf026b1f8ea130771/.github/workflows/go.yml#L23-L34) runs `go test -count=1 -race -tags=integration ./...`. Its [setup action](https://github.com/cli/cli/blob/0c8853fe5d5b5ec65e967daaf026b1f8ea130771/.github/actions/setup-go/action.yml#L29-L49) caches modules and compiled objects together under a separate race-build key. All six selected Linux jobs passed on December 23, 2026.

| Trunk revision | Cache outcome | Archive bytes restored | Whole job seconds |
| --- | --- | ---: | ---: |
| [54073f32](https://github.com/cli/cli/actions/runs/51377021409/job/158736583995) | Exact | 531,866,220 | 166 |
| [b8a559fa](https://github.com/cli/cli/actions/runs/51385312514/job/158765453076) | Exact | 531,866,220 | 163 |
| [3deaf6ce](https://github.com/cli/cli/actions/runs/51388682713/job/158777231068) | Exact | 531,866,220 | 174 |
| [70c7d98b](https://github.com/cli/cli/actions/runs/51390078786/job/158782080829) | Miss | 0 | 322 |
| [fd25ccd2](https://github.com/cli/cli/actions/runs/51393794264/job/158794987063) | Exact | 531,160,806 | 170 |
| [0c8853fe](https://github.com/cli/cli/actions/runs/51394248910/job/158796568672) | Exact | 531,160,806 | 161 |

The [job and log snapshot](trunk.json) totals 1,156 job-seconds and 2,657,920,272 bytes restored. Each window already includes cache work. The commits differ, so the time gap cannot be attributed to one cache miss. Measure peak disk usage separately from archive transfers. These [standard public jobs ran free](https://docs.github.com/en/billing/concepts/product-billing/github-actions).

### Compare the worker bill you can remove

Run from the repository root with Python 3.10+. Each command repeats the sample 100 times at unchanged durations to model 600 successful private jobs a month. The hypothetical worker costs USD 20 per month. Changes below include the remaining worker expense.

```bash
python3 -B runner-jobs/go-cache/worker.py
python3 -B runner-jobs/go-cache/worker.py --unused 0
python3 -B runner-jobs/go-cache/worker.py --unused 0 --after 20
python3 -B runner-jobs/go-cache/test_worker.py
```

| Scenario | Added Floo USD per pass | Monthly change in USD |
| --- | ---: | ---: |
| Retire worker and buy Pro for CI | 0.041667 | +5.00 |
| Retire worker, existing Pro credits used | 0.022478 | -6.51 |
| Keep worker, existing Pro credits used | 0.022478 | +13.49 |

The [four-vCPU, 16 GiB label](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) uses 0.007 credits per minute. [Pro](https://getfloo.com/pricing) costs USD 25 with 25 shared credits. Extra usage costs USD 1 per credit. The second scenario breaks even at 171,428 whole job-seconds per month, about 93 more seconds per pass than the sample. This assumes the fixed bill can be removed in full. Include any remaining storage or minimum commitment in `--after`. Top-up timing, taxes and migration work are outside the model.

For your own month, supply `--before` and `--after` in USD. Use `--unused` only for an existing Pro org, with the credits still available for CI. Set `--seconds` to total billed seconds on this label, including failures and cancellations, and `--passes` to successful jobs with the required tests. Both are required together.

[Try one trusted private job](https://getfloo.com/docs/guides/github-actions-runners#first-linux-job). Keep the commit, Go version, flags and test selection fixed. Start with an empty cache, then confirm the next job restores it. Check the expanded files fit the 16 GiB disk. Compare [settled charges](https://getfloo.com/docs/guides/github-actions-runners#job-receipt) and time to pass against the persistent worker. Restore its original label if the tests differ or the deadline slips.
