# Can a fresh checkout test both Maven modules offline?

Start Docker. Run from the repository root with Bash and tar.

```bash
bash runner-jobs/maven/check.sh
```

Docker fetches the pinned Maven 3.9.9 and Temurin 21 image if needed. The first container resolves build plugins and JUnit from Maven Central. The second starts with the same sources, no `target` directories and no network. Only the disposable Maven repository carries over. [Offline mode](https://maven.apache.org/ref/3.9.9/maven-embedder/cli.html) must pass both suites.

- `PriceTest` checks the quantity break at ten units.
- `CartTest` imports the first module and checks that four plus seven units cost 990 cents.
- The last container moves the cached JUnit jar aside and requires an offline dependency error. The script removes its own volume on exit.

## Which cache should I measure?

Pin the JDK distribution, version and [setup-java](https://github.com/actions/setup-java#caching) action revision. Use `cache: maven` with `cache-dependency-path` covering the parent and module POMs. Verify restore and save logs separately from JDK installation. Direct the Maven build to the restored repository. Keep private settings and credentials out of the cache.

A cache hit on the JDK says nothing about dependencies. Use the same checkout, profiles, selected modules and test names. A plugin used only by `verify` may still be missing after `test`. Run the actual lifecycle offline before trusting the cache. For Gradle, try [offline dependency resolution](https://docs.gradle.org/current/userguide/dependency_caching.html#sec:controlling-dependency-caching-command-line) with the same wrapper and tasks. This example tests Maven only.

## Count the failed attempt

With Python 3.10+ run the [paired job comparison](../node-cache) against [synthetic charges](jobs.csv).

```bash
python3 -B runner-jobs/node-cache/compare.py runner-jobs/maven/jobs.csv
```

Two private Linux jobs pass in 210 and 90 billed seconds and one fails after 60. Durations are invented and identical on both arms. Both plans are already in place with included usage exhausted.

| Runner | Total | Cost per passing job |
| --- | ---: | ---: |
| [GitHub standard two-core Linux](https://docs.github.com/en/billing/reference/actions-runner-pricing) | 4 + 2 + 1 started minutes at $0.006 = $0.042 | $0.021 |
| [Floo two shared vCPUs with 8 GiB](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) | 360 seconds at 0.0035 credits/minute = 0.021 credits | $0.0105 at $1 per extra credit |

Include setup, cache transfer and failed jobs in your own totals. Check peak disk usage, [monthly plan charges](https://getfloo.com/docs/guides/github-actions-runners#monthly-linux-bill) and remaining credits before moving a monorepo.
