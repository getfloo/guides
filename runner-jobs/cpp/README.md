# Will a C++ build cost less with four compile slots?

Run from the repository root with Python 3.10+ and a C++17 compiler. Set `CXX` to a single compiler executable if `c++` is unavailable.

```bash
python3 -B runner-jobs/cpp/check.py
python3 -B runner-jobs/cpp/check.py --billed-seconds 300 188
```

Each invocation generates 12 catalogs, compiles them and a report in two clean output directories, links each executable and checks all 3,072 prices against a Python calculation. The first build allows two compiler processes and the second allows four. Both use the local machine. The elapsed time includes compilation, linking and executing the report. Filesystem and compiler caches can carry over.

## What would make the larger runner cheaper?

Check [current labels and rates](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) with `floo runners list --json`. For one passing job at each size, use billed seconds including setup and tests. The calculator uses these sample rates and durations separately from the local timings.

| Label | Credits/minute | Seconds | Credits |
| --- | ---: | ---: | ---: |
| `floo-2vcpu-4gib-ubuntu-2404` | 0.0025 | 300 | 0.0125000 |
| `floo-4vcpu-4gib-ubuntu-2404` | 0.004 | 187 | 0.0124667 |
| `floo-4vcpu-4gib-ubuntu-2404` | 0.004 | 188 | 0.0125333 |

At those rates the four-vCPU job must finish in less than 62.5% of the two-vCPU job's billed time. Both have 4 GiB of memory and shared CPUs. Four compilers can exhaust memory before the linker runs. Measure peak memory across the job and reduce parallelism if needed.

For a real project compare [CMake parallel builds](https://cmake.org/cmake/help/latest/manual/cmake.1.html#build-a-project) of the same commit. Fix compiler, flags, architecture, build type, test list and cache state. Alternate the order of the sizes, record queue delay separately and include billed failures in [cost per passing revision](../receipts.md). Check remaining credits and plan charges before converting consumption to dollars.
