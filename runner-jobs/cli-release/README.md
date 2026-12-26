# What did the Linux jobs in a cross-platform release cost?

The [December 25 CLI release](https://github.com/getfloo/floo-cli/actions/runs/51727004475) used Floo Linux runners for three builds and publication. The Windows executable was cross-compiled on Linux. The two macOS builds ran on `macos-15`.

| [GitHub job](jobs.csv) | Seconds from start to finish | Estimated credits |
| --- | ---: | ---: |
| [Linux x64](https://github.com/getfloo/floo-cli/actions/runs/51727004475/job/159906906591) | 111 | 0.009250 |
| [Linux ARM64](https://github.com/getfloo/floo-cli/actions/runs/51727004475/job/159906906865) | 174 | 0.014500 |
| [Windows x64](https://github.com/getfloo/floo-cli/actions/runs/51727004475/job/159906906335) | 274 | 0.022833 |
| [Sign, attest and publish](https://github.com/getfloo/floo-cli/actions/runs/51727004475/job/159908759161) | 24 | 0.001000 |

Multiply each job's seconds by its credits per minute and divide by 60. The [rates checked December 26, 2026](https://getfloo.com/pricing#pricing-schedule) gives 0.045 credits per vCPU-hour and 0.015 per GiB-hour. That gives 0.005 per minute for `floo-4vcpu-8gib-ubuntu-2404` and 0.0025 for `floo-2vcpu-4gib-ubuntu-2404`. The estimate excludes macOS and plan fees. Floo meters the runner's lifetime, which can include setup outside GitHub's timestamps. Match the numeric job ID to [Floo's metered cost](https://getfloo.com/docs/guides/github-actions-runners#job-receipt) for billing.

## Reproduce all six releases offline

Run from the repository root with Python 3.10 or later.

```bash
python3 -B runner-jobs/cli-release/report.py
python3 -B runner-jobs/cli-release/test_report.py
```

All 24 Floo jobs in these six runs succeeded on attempt one. The estimate totals 0.315042 credits before rounding individual rows. The sample covers one team's release workflow. A fleet uptime estimate needs a wider sample.

[The run list](https://api.github.com/repos/getfloo/floo-cli/actions/workflows/release.yml/runs?created=2026-12-16..2026-12-25&per_page=100) includes every Release run created December 16 through 25, 2026 UTC, without a result filter. [jobs.csv](jobs.csv) keeps all 36 jobs, including the macOS dependencies. For each run, compare GitHub's [all-attempt job records](https://api.github.com/repos/getfloo/floo-cli/actions/runs/51727004475/jobs?filter=all&per_page=100) with the CSV. The target comes from the first matrix field in the build name. The fixed sample check stops on incomplete, repeated or unsuccessful jobs.

| Release run | Last build finish to publish job start |
| --- | ---: |
| [v2026.12.16](https://github.com/getfloo/floo-cli/actions/runs/49821288413) | 5,282 s |
| [v2026.12.16.1](https://github.com/getfloo/floo-cli/actions/runs/49896388975) | 8 s |
| [v2026.12.17](https://github.com/getfloo/floo-cli/actions/runs/49969223459) | 8 s |
| [v2026.12.21](https://github.com/getfloo/floo-cli/actions/runs/50861735233) | 6 s |
| [v2026.12.23](https://github.com/getfloo/floo-cli/actions/runs/51446201242) | 6 s |
| [v2026.12.25](https://github.com/getfloo/floo-cli/actions/runs/51727004475) | 6 s |

The December 16 publish job took 24 seconds after an 88-minute gap. Check environment approvals and runner assignment separately before changing sizes. Timestamps alone cannot explain the gap.

## Which job needs credentials?

The [pinned workflow](https://github.com/getfloo/floo-cli/blob/e2416d86b427f6eeb7d03030453340642975f8b3/.github/workflows/release.yml#L117-L201) gives builds read access to repository contents. Only the tag-gated release job references the `release` environment and requests write access for contents, identity tokens and attestations. Check the environment's allowed tags and reviewers separately in the repository settings.

Use [artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts) from the selected run for publication. A dependency cache hit cannot identify the binary that passed a test. The script checks the [December 25 asset names](https://github.com/getfloo/floo-cli/releases/tag/v2026.12.25) in [assets.txt](assets.txt) for five binaries, five checksum files and five signatures. Before installing a binary, verify its bytes and provenance against the expected repository, workflow and revision. The offline check reads filenames only.

## Which build would get the release out sooner?

The Windows cross-build on Linux finished last in all six runs. On December 25 the first build started at 04:47:59 UTC. The last one finished 281 seconds later. The publish job started after another six seconds. GitHub [published the release](https://api.github.com/repos/getfloo/floo-cli/releases/tags/v2026.12.25) 22 seconds into that job, two seconds before the job finished.

| December 25 measure | Seconds |
| --- | ---: |
| Sum of four Floo job durations, including publication | 583 |
| First build start to publication, including parallel macOS builds | 309 |
| First build start to publish job finish | 311 |

Run two timing scenarios offline from the repository root.

```bash
python3 -B runner-jobs/cli-release/timing.py --target x86_64-pc-windows-msvc --seconds 120
python3 -B runner-jobs/cli-release/timing.py --target x86_64-unknown-linux-musl --seconds 60
python3 -B runner-jobs/cli-release/test_timing.py
```

The model holds build start times, other durations, the gap after the last build and time from publish job start to publication fixed. It clips the cut at the job's duration. On December 25 a two-minute cut to the Windows cross-build moves publication up 96 seconds. The ARM64 Linux build then finishes last. Cutting the Linux x64 build by a minute saves one runner-minute and zero elapsed seconds.

If an approval stays at a fixed clock time, a faster build can leave the publication time unchanged. Inspect the approval history before assuming the gap will stay fixed.

[publications.csv](publications.csv) records GitHub's `tag_name` and `published_at` from the [release by tag endpoint](https://docs.github.com/en/rest/releases/releases#get-a-release-by-tag-name). The check matches each tag to the fixed run and requires its publication timestamp to fall inside the publish job. It measures when GitHub marked the release published. Download availability and asset integrity need separate checks.

## Will two Linux build slots meet a six-minute release target?

On December 25, the first build started **20 seconds after the release request**. The binaries became public 309 seconds later. With room for two simultaneous four-vCPU Linux builds, the modeled finish depends on which build waits.

| Linux build deferred | Seconds from request to publication | Within 360 seconds |
| --- | ---: | --- |
| None, observed | 329 | Yes |
| ARM64 | 342 | Yes |
| x64 | 344 | Yes |
| Windows cross-build | 442 | No |

```bash
python3 -B runner-jobs/cli-release/handoff.py
python3 -B runner-jobs/cli-release/test_handoff.py
```

At three-way overlap, keep two Linux starts fixed and move the third to the first Linux completion. Preserve all durations, both macOS jobs, the gap after the final build and the time to publication. The estimate assumes immediate slot reuse. GitHub scheduling, placement and approvals can change the outcome. On [December 16’s second release](https://github.com/getfloo/floo-cli/actions/runs/49896388975), only two Linux builds overlapped. The same model adds zero seconds.

Moving the three Linux builds together needs 12 available vCPUs at peak. [Paid Pro](https://getfloo.com/docs/guides/sandbox-limits) has a 16-vCPU org ceiling. With eight already in use, only two builds fit by CPU. Check placement separately. A [parallelism limit](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/run-job-variations#defining-the-maximum-number-of-concurrent-jobs) on this mixed matrix would also count the two macOS builds.

## When does the release clock start?

The [tag job](https://github.com/getfloo/floo-cli/actions/runs/51726974201/job/159906806467) started seven seconds after GitHub created the cut run. It ran for 11 seconds. GitHub created the [release run](https://github.com/getfloo/floo-cli/actions/runs/51727004475) during that job, three seconds before it finished. Measure from request creation to [public availability](https://github.com/getfloo/floo-cli/releases/tag/v2026.12.25) once. Keep the two job ledgers separate.

The [tag workflow](https://github.com/getfloo/floo-cli/blob/e2416d86b427f6eeb7d03030453340642975f8b3/.github/workflows/cut-release.yml#L112-L136) creates a tag and dispatches the next workflow. The [six handoffs](handoff.csv) pair reviewed run IDs by tag revision and dispatch window. Those checks establish consistency. For an audit, preserve the [returned run ID](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event) and the final release record. A successful tag job alone cannot prove publication.

The six tag jobs requested `floo-2vcpu-4gib-ubuntu-2404` for 57 seconds combined from job start to finish. At [0.0025 credits per minute](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) that adds 0.002375 credits to the 24 downstream Floo jobs. Across both workflows the 30 Floo job windows total **0.317417 modeled credits**, or **0.052903 per published release**. December 25 alone totals 0.048042. The model excludes macOS, plan fees and setup outside GitHub job windows.

This fixed sample covers first-attempt successes. Hold a retry or a missing publication out of this replay. For actual cost per success, include [settled charges for failed and retried work](../receipts.md) and count each published tag once. Check the existing tag and release run before retrying a failed handoff.

## Can an x64 runner produce the Linux ARM64 binary?

Yes. The [December 25 workflow](https://github.com/getfloo/floo-cli/blob/e2416d86b427f6eeb7d03030453340642975f8b3/.github/workflows/release.yml#L35-L99) requests `floo-4vcpu-8gib-ubuntu-2404` for both Linux targets. The [ARM64 job](https://github.com/getfloo/floo-cli/actions/runs/51727004475/job/159906906865) uses `cross build`. The [x64 job](https://github.com/getfloo/floo-cli/actions/runs/51727004475/job/159906906591) runs `cargo build` with musl tools. For native ARM64 tests, keep a separate job on ARM hardware such as [GitHub's `ubuntu-24.04-arm`](https://docs.github.com/en/actions/reference/runners/github-hosted-runners). Adding `arm64` to the [Floo labels](https://getfloo.com/docs/guides/github-actions-runners#labels-and-sizes) leaves no matching runner.

Run from the example repository with Python 3.10+.

```bash
python3 -B runner-jobs/cli-release/targets.py
python3 -B runner-jobs/cli-release/test_targets.py
```

[Selected step times](linux.csv) join [job records](jobs.csv) by job ID. The twelve builds passed on their first attempts across six releases. Tool time covers installing `cross` or musl tools. Job time includes that step, compilation, Rust setup, packaging and other work. Wait runs from GitHub job creation to start.

| Target | Wait | Tool | Build step | Job seconds | Modeled credits per pass |
| --- | ---: | ---: | ---: | ---: | ---: |
| Linux ARM64 | 112 | 235 | 839 | 1,186 | 0.016472 |
| Linux x64 | 65 | 40 | 622 | 786 | 0.010917 |

Multiply job seconds by [0.005 credits per minute](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) and divide by 60 and six successful outputs. This estimate excludes wait, setup outside job timestamps, plan fees, native tests and publication. Compare the same output when changing providers.

## Would caching cross pay off?

The six ARM64 tool installs took 235 seconds. Model six hits that remove those installs, with 20 seconds of cache overhead each. The net saving is 115 seconds across six builds. At 40 seconds per hit the cache adds five seconds. These are scenarios. The release job records have no explicit cache restore step.

```bash
python3 -B runner-jobs/cli-release/targets.py --overhead 40
python3 -B runner-jobs/cli-release/targets.py --overhead 20 --extra 115
```

`--extra` adds failed job seconds at the same rate while keeping six successful outputs. With 115 added seconds the second scenario breaks even. Before changing a release, measure actual restores and misses, include save time and verify the tool against its approved revision. Keep untrusted writes out of release caches.

## Check the two published Linux files

For [v2026.12.25](https://github.com/getfloo/floo-cli/releases/tag/v2026.12.25), put the two Linux binaries in `downloads/` under the example repository. Keep their original names.

```bash
python3 -B runner-jobs/cli-release/targets.py --assets downloads
```

The optional check reads the ELF machine type and compares each file with the pinned SHA-256 digest without executing it. A renamed x64 binary fails the ARM64 check. Verify [signed provenance](https://getfloo.com/docs/guides/github-actions-runners#verify-release-binary) for each file separately. A matching header and digest cannot prove native execution or test coverage.
