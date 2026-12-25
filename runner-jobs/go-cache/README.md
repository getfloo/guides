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
