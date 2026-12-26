# Which job can leave a long-lived runner first?

Start with a trusted Linux test that passes on a fresh checkout. Check versioned output separately. A persistent worker can have tags and commits from earlier fetches. A new worker starts with the history your workflow requests.

## Try the same commit at two depths

Run from the repository root with Git and Python 3.10+. Both commands work offline in temporary directories.

```bash
python3 -B runner-jobs/checkout/history.py
python3 -B runner-jobs/checkout/test_history.py
```

The script creates two commits, tags the first with an annotated `v1.0` and makes two local clones. The commit and tree match. [`git describe --first-parent --always`](https://git-scm.com/docs/git-describe) reports a short SHA in the depth-one clone and `v1.0-1-g` followed by that SHA in the full clone. This isolates the effect of missing history while keeping Git metadata in both clones.

## Check the version a real job produced

At Neovim commit `fccbf6028b`, the [test workflow](https://github.com/neovim/neovim/blob/fccbf6028b2cb197d295a64d4f968dfe53d0590f/.github/workflows/test.yml#L178-L203) listed runtime files and then explicitly removed `.git` on Ubuntu. The [nightly workflow](https://github.com/neovim/neovim/blob/fccbf6028b2cb197d295a64d4f968dfe53d0590f/.github/workflows/release.yml#L61-L65) fetched all history. The [version generator](https://github.com/neovim/neovim/blob/fccbf6028b2cb197d295a64d4f968dfe53d0590f/cmake/GenerateVersion.cmake#L1-L26) uses Git when available.

| Selected successful job | Checkout seconds | Job seconds | Version in log |
| --- | ---: | ---: | --- |
| [Ubuntu 24.04 oldtest](https://github.com/neovim/neovim/actions/runs/51876816855/job/160386576417) | 3 | 239 | `v0.14.0-dev` |
| [Ubuntu 24.04 unittest](https://github.com/neovim/neovim/actions/runs/51876816855/job/160386576438) | 2 | 171 | `v0.14.0-dev` |
| [Ubuntu 24.04 functionaltest](https://github.com/neovim/neovim/actions/runs/51876816855/job/160386576476) | 4 | 333 | `v0.14.0-dev` |
| [Ubuntu 22.04 nightly](https://github.com/neovim/neovim/actions/runs/51901136170/job/160464687485) | 24 | 323 | `v0.14.0-dev-119+gfccbf6028b` |

The [snapshot](jobs.json) contains selected GitHub job, step and log fields. The [test run](https://github.com/neovim/neovim/actions/runs/51876816855) failed on a Windows job. The Linux jobs differ in workload and the nightly uses another OS version. These times cannot isolate a full-history penalty or predict a provider speedup.

Those three test jobs took 743 job-seconds including checkout. At the [Floo four-vCPU, 16 GiB rate](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) and unchanged durations, `743 / 60 × 0.007 / 3` gives 0.028894 credits per selected passing test job. This excludes nightly packaging, other jobs, plan fees and time outside GitHub job windows. The [standard public jobs](https://docs.github.com/en/billing/concepts/product-billing/github-actions) ran free.

## Move one trusted test

1. Run the test on the current provider in a fresh directory. Record `git rev-parse HEAD`, `git rev-parse --is-shallow-repository`, the test results and any required version string. If it only works in a reused directory, identify the missing input first.
2. [Connect one private repository](https://getfloo.com/docs/guides/github-actions-runners#first-linux-job). For a compatible Ubuntu 24.04 x64 test that fits 16 GiB of disk, try `floo-4vcpu-ubuntu-2404`. Keep the checkout settings, revision, test selection and permissions fixed. Compare [job charges](https://getfloo.com/docs/guides/github-actions-runners#job-receipt) and outputs.
3. If the build derives a version from earlier tags, set `fetch-depth: 0` on [actions/checkout](https://github.com/actions/checkout) and keep `.git` through version generation. Check the resulting version against the expected tag and revision before moving packaging. Restore the prior runner label if outputs differ.
