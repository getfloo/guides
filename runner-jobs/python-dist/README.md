# Did moving CI change my Python wheel?

Compare the distribution files inside the two artifact downloads. A different ZIP digest can come from archive timestamps alone. The same file size can hide a changed wheel.

## Compare two builds locally

Use trusted exports from the same checked-out commit. Match the Python version, platform, build backend and locked build dependencies. Put only the wheels and any source distributions in separate local directories named `before` and `after`. From the example repository root with Python 3.10+ run

```bash
python3 -B runner-jobs/python-dist/distributions.py --compare before after
```

Exit 0 means every filename and file SHA-256 matches. Exit 1 lists missing, renamed or changed files. Exit 2 means the input is unsuitable. Each directory must contain at least one wheel. The checker rejects symlinks, empty files, subdirectories and anything other than `.whl` or `.tar.gz`. It reads bytes without installing a package.

A wheel mismatch warrants a file-level comparison before release. Check the build environment and generated metadata. Matching bytes alone cannot establish provenance. Keep your approval and publishing checks.

## Replay the public evidence

```bash
python3 -B runner-jobs/python-dist/distributions.py
python3 -B runner-jobs/python-dist/test_distributions.py
```

[18 successful first attempts](builds.csv) ran two package workflows across three Linux labels between December 3 and 13, 2026. Each row records one PR build. For each package the directory tree and build steps matched at the PR heads. GitHub's [PR checkout](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request) can use a merge commit. The actual checked-out trees and wheel contents remain unverified.

| Package | GitHub example | Floo example | Bytes in each archive | Distinct artifact digests |
| --- | --- | --- | ---: | ---: |
| Hosting | [Build](https://github.com/getfloo/floo-cli/actions/runs/47167531151/job/144471614167) | [Build](https://github.com/getfloo/floo-cli/actions/runs/49073608702/job/150952525109) | 9,940 | 9 of 9 |
| Sandbox | [Build](https://github.com/getfloo/floo-cli/actions/runs/47058804633/job/144088798957) | [Build](https://github.com/getfloo/floo-cli/actions/runs/49073608680/job/150952524980) | 170,466 | 9 of 9 |

The [artifact digest](https://github.com/actions/upload-artifact/blob/b7c566a772e6b6bfb58ed0dc250532a479d7789f/README.md#outputs) covers the uploaded archive. The local timestamp test illustrates one possible difference. The public records cannot identify its cause.

## What did the builds cost?

| Requested label | Passed | Total runtime | Creation to start per job | Estimated credits per pass |
| --- | ---: | ---: | ---: | ---: |
| `ubuntu-latest` | 2 | 31 s | 2 to 3 s | GitHub pricing separate |
| `floo-2vcpu-ubuntu-2404` | 6 | 116 s | 6 to 2,776 s | 0.0011278 |
| `floo-2vcpu-4gib-ubuntu-2404` | 10 | 173 s | 7 to 2,059 s | 0.0007208 |

Multiply GitHub start-to-finish seconds by [0.0035 or 0.0025 credits per minute](https://getfloo.com/docs/guides/github-actions-runners#runner-rates), then divide by 60 and the pass count. The model excludes plan fees and VM time outside those windows. Check the [metered receipts](https://getfloo.com/docs/guides/github-actions-runners#job-receipt) before budgeting. The sample mixes dates and revisions, so it cannot isolate a provider or memory effect.

To audit a row, use `run` and `job` in the getfloo/floo-cli GitHub Actions history. Match `artifact` against the run's `python-dist` metadata. `subtree` is the Git tree ID of `python/<package>` at `head`. For `steps`, read `.github/workflows/<package>.yml` with PyYAML BaseLoader, serialize `jobs.build.steps` with Python's `json.dumps(steps, sort_keys=True)`, then compute the SHA-256 of its UTF-8 bytes.
