# Can one Linux runner replace a Windows, Mac and Linux test matrix?

Keep GitHub-hosted runners for native Windows and macOS tests. Try Floo for one private Linux job first. If a single provider must run all three operating systems, [GitHub hosts all three](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

## What stays on GitHub?

In [ripgrep CI attempt 1](https://github.com/BurntSushi/ripgrep/actions/runs/51401418263/attempts/1), eight [matrix entries](https://github.com/BurntSushi/ripgrep/blob/496a9db8afade4e21334133af92fabff15f7cf4e/.github/workflows/ci.yml#L49-L117) omit the cross target and run the [PCRE2 tests](https://github.com/BurntSushi/ripgrep/blob/496a9db8afade4e21334133af92fabff15f7cf4e/.github/workflows/ci.yml#L184-L194). All eight passed. The [job records](jobs.csv) count whole jobs, including setup. Other jobs are outside this comparison. This public project ran on GitHub. Its [standard runner compute was free](https://docs.github.com/en/billing/concepts/product-billing/github-actions).

| Host and example | Jobs | Observed seconds | Minutes rounded per job | Private USD |
| --- | ---: | ---: | ---: | ---: |
| [Ubuntu x64](https://github.com/BurntSushi/ripgrep/actions/runs/51401418263/job/158821454959) | 4 | 254 | 7 | 0.042 |
| [Windows x64](https://github.com/BurntSushi/ripgrep/actions/runs/51401418263/job/158821454166), GNU and MSVC | 2 | 182 | 4 | 0.040 |
| [Windows Arm64](https://github.com/BurntSushi/ripgrep/actions/runs/51401418263/job/158821454232) | 1 | 108 | 2 | 0.020 |
| [macOS](https://github.com/BurntSushi/ripgrep/actions/runs/51401418263/job/158821454472) | 1 | 83 | 2 | 0.124 |

For a private copy at equal times after included compute runs out, [GitHub rates](https://docs.github.com/en/billing/reference/actions-runner-pricing) give USD 0.226 per passing set. Windows and macOS retain USD 0.184 even if Linux runs free. The four Linux jobs at equal times on `floo-2vcpu-ubuntu-2404` use an estimated 0.014817 [credits](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) at 0.0035 per minute. Add [Pro](https://getfloo.com/pricing) if needed. Public Ubuntu jobs here have four CPUs and 16 GB of memory. Check the two-vCPU trial for time, memory and disk fit. No Floo timing was measured.

## Move one variant without losing setup

[Ubuntu setup](https://github.com/BurntSushi/ripgrep/blob/496a9db8afade4e21334133af92fabff15f7cf4e/.github/workflows/ci.yml#L122-L125) checks `matrix.os == 'ubuntu-latest'`. Replacing that value with a provider label would skip setup. In a matrix shaped like this one, keep `matrix.os` intact and select the runner separately for the stable build.

```yaml
runs-on: ${{ matrix.build == 'stable' && 'floo-2vcpu-ubuntu-2404' || matrix.os }}
```

Check the same revision for package installation and test results on the trial job. Confirm both Windows toolchains, Windows Arm64 and macOS still ran. Restore `runs-on: ${{ matrix.os }}` to roll back. A [Windows cross-build on Linux](https://github.com/getfloo/floo-cli/actions/runs/51727004475/job/159906906335) produces an executable. To check its behavior on Windows, run it on Windows.

Replay offline from the repository root with Python 3.10+. The script checks the saved attempt and prices selected jobs. It rejects a missing platform, a skipped test or a request to move a Windows or macOS job to Floo.

```bash
python3 -B runner-jobs/platforms/matrix.py --move stable
python3 -B runner-jobs/platforms/matrix.py
python3 -B runner-jobs/platforms/test_matrix.py
```
