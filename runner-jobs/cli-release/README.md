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
