# How slow can a four-core Rust build get before the cheaper runner costs more?

Run from the repository root with Bash, Python 3 and Rust 1.95.0 or newer.

```bash
bash runner-jobs/rust/check.sh
```

The script uses a temporary Cargo home and target directory. A clean release build reports `fresh = False`, then a second build of the same source reports `fresh = True`. The [Cargo artifact flag](https://doc.rust-lang.org/cargo/reference/external-tools.html#compiler-messages) records whether the target needed recompilation. The script compares program output and runs four tests offline. This small crate checks the accounting and the build procedure. It does not measure hosted hardware.

## Compare recurring monthly costs

Assume private Linux x64 builds on the same PR revisions with one green build per PR. Use four vCPUs with 16 GB or 16 GiB of RAM as advertised. Keep the workload small enough for all three disks.

| Passing builds | Failed attempts | Floo seconds per pass | GitHub Team overage | WarpBuild | Floo Pro |
|---:|---:|---:|---:|---:|---:|
| 500 | 0 | 300 | $12 | $20 | $25 |
| 1,000 | 0 | 300 | $42 | $40 | $35 |
| 1,000 | 0 | 360 | $42 | $40 | $42 |
| 1,000 | 50 | 300 | $43.20 | $40.80 | $35.70 |

The two reference runners bill exactly five minutes per pass. Each failed attempt adds two whole minutes on each provider. Divide each total by the number of passing revisions. The final Floo row costs $0.0357 per passing revision.

- [GitHub larger Linux x64](https://docs.github.com/en/billing/reference/actions-runner-pricing) costs $0.012 per started minute. Use an existing Team account with the full [$18 monthly allowance](https://docs.github.com/en/billing/reference/product-usage-included) available. The [four-core configuration](https://docs.github.com/en/actions/reference/runners/larger-runners) lists 150 GB disk. A standard private Ubuntu runner has two cores.
- [WarpBuild](https://www.warpbuild.com/docs/ci/cloud-runners) lists `warp-ubuntu-2404-x64-4x` at $0.008 per minute with 150 GB disk. Assume the [signup credit](https://www.warpbuild.com/answers/what-happens-when-my-free-credits-run-out) is exhausted.
- [Floo](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) lists `floo-4vcpu-ubuntu-2404` at 0.007 credits per minute with 16 GiB disk. CPU is shared. [Pro](https://getfloo.com/pricing) costs $25 with 25 credits. Charge extra usage at $1 per credit, measured by the second. No other workloads consume the allowance. Credit purchases can differ from consumption.

Exclude storage fees and taxes. The program uses integer units of 1/60,000 USD. At 1,000 passing builds, 342 seconds per Floo build beats the $40 alternative. At 343 it costs more. Both numbers are modeled.

## Check an actual workspace

1. Fix the SHA, lockfile, Rust version, target triple, features, linker and profile. Check `rustc -vV` and `df -h .`. Leave room for dependencies, test binaries and the linker.
2. Compare one empty target directory and one reused directory per runner. Keep dependency downloads, remote caches and compiler wrappers consistent. In your own workspace use `cargo build --workspace --locked --release --jobs 4 --timings`, then `cargo test --workspace --locked --release --jobs 4`. Record the critical crates, peak memory and disk. A warm target in this example does not prove cache restoration between VMs.
3. Use the same tests on both arms. Include setup, failed and cancelled attempts in settled charges. Compare cost per passing revision and queue-to-green time. Use [workflow billing reconciliation](https://getfloo.com/docs/guides/github-actions-runners#billing-by-workflow) to check GitHub’s total.
