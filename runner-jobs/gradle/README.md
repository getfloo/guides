# Did Gradle execute the tests on the new runner?

A dependency cache supplies libraries. Gradle's build cache can supply an entire test task's outputs. Keep separate timings for normal CI and for runs where the tests must execute again.

## Replay four public Linux builds

Run from this repository with Python 3.10+. Neither command starts Gradle or contacts a provider.

```bash
python3 -B runner-jobs/gradle/audit.py
python3 -B runner-jobs/gradle/test_audit.py
```

The [snapshot](linux.json) contains GitHub job metadata and the [Gradle task outcomes](https://docs.gradle.org/current/userguide/more_about_tasks.html) for paths ending in `:test` from four JUnit Framework [Linux builds](https://github.com/junit-team/junit-framework/blob/d33f47993d543c6e7c40e1e87fcc49a5e34d2fe2/.github/workflows/_build.yml#L12-L30). Each job succeeded on `ubuntu-latest`.

| Job | Whole job seconds | FROM-CACHE | NO-SOURCE |
| --- | ---: | ---: | ---: |
| [8b419419](https://github.com/junit-team/junit-framework/actions/runs/50423026961/job/155577710954) | 125 | 5 | 18 |
| [f94bf3e8](https://github.com/junit-team/junit-framework/actions/runs/50423130167/job/155578061067) | 115 | 5 | 18 |
| [01f63284](https://github.com/junit-team/junit-framework/actions/runs/50603659563/job/156144025482) | 95 | 5 | 18 |
| [d33f4799](https://github.com/junit-team/junit-framework/actions/runs/51453511512/job/159000676578) | 119 | 5 | 18 |

For example, `:jupiter-tests:test` restored outputs and `:junit-jupiter:test` had no source files. These counts cover 92 task rows across different commits. They say nothing about other tasks, individual test counts or dependency downloads.

The [standard public jobs were free](https://docs.github.com/en/billing/concepts/product-billing/github-actions). Applying the [Floo four-vCPU, 16 GiB rate](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) to unchanged whole-job durations gives `454 / 60 × 0.007 = 0.052967` credits, or 0.013242 per successful job. This excludes plan fees and time outside GitHub's job windows. No fresh pass of these tasks was observed, so there is no cost per fresh pass.

## Compare one trusted private job

[Connect one repository](https://getfloo.com/docs/guides/github-actions-runners#first-linux-job). Compare your current label and `floo-4vcpu-ubuntu-2404` on the same revision. Keep the JDK, wrapper, task paths, test filters and dependency cache policy fixed. Check disk use fits 16 GiB. Keep the original required check until results match.

1. Capture normal CI first. Save the exit status and plain console output for one Gradle invocation. Compare actual job charges and time to green, including retries.
2. For a fresh execution comparison, use the same [Gradle flags](https://docs.gradle.org/current/userguide/command_line_interface.html) on both providers. In a checkout with a root `:test` task, run `./gradlew --console=plain --no-build-cache --rerun-tasks test`. This repeats prerequisite tasks too. [Offline mode](https://docs.gradle.org/current/userguide/dependency_caching.html#sec:controlling-dependency-caching-command-line) controls dependency resolution separately.
3. Check each required task. From the example repository, run `python3 -B runner-jobs/gradle/audit.py --log gradle.log --task :test` with the saved plain text file. For a multi-project build, replace `:test` with the exact path for each module, repeating `--task`. Strip CI timestamps and prefixes first.
4. Require the Gradle command to succeed and compare fresh test reports with the expected test names, failures and skips. If coverage differs, restore the original runner label.

The log check returns 1 for cached, up-to-date, skipped, empty, failed, missing, repeated or unrecognized task rows. Exit 0 means each selected task has one unmarked line (`CHECK-REPORT`). A log line alone cannot prove a passing suite. Use simple colon-separated task paths containing letters, digits, underscores, dots or hyphens.
