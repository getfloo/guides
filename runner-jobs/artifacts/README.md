# Can a GitHub-hosted job use the report from a Floo job?

Yes. In the same workflow run, upload one file to GitHub and pass the upload's artifact ID to the next job. The optional [manual workflow](trial.yml) uses a private repository, a Floo producer and a GitHub-hosted consumer. Each job has `contents: read` for checkout. The download uses GitHub's same-run access.

## Rehearse without a workflow run

From the repository root with Python 3.10+ run

```bash
python3 -B runner-jobs/artifacts/report.py rehearse
python3 -B runner-jobs/artifacts/test_report.py
```

Expect `Verified synthetic report (passed=3, failed=0)` and eight tests. The report counts are fixture data. The rehearsal copies a file between temporary directories. It tests the report format and identity checks without contacting GitHub or Floo.

## Isolate a missing report

1. **File selection.** [Upload v7.0.2](https://github.com/actions/upload-artifact/blob/cf430e030ddbb5b0abf93d22962f4752f3646cd9/action.yml) defaults to a warning on no matches. The example projects only passing and failing counts from a hidden directory into `out/report.json`, adds the run ID, attempt and SHA and sets `if-no-files-found: error`. It never uploads the whole checkout. Keep hidden files excluded.
2. **Upload identity.** Use a unique name per run and attempt. Include a matrix key if more than one job uploads. Two uploads to the same name can conflict. A cache key cannot identify a workflow artifact.
3. **Download selection.** Require one numeric ID before invoking [download v8.0.2](https://github.com/actions/download-artifact/blob/9000827ccba6bdab643e8b6fd33ac0654aef8333/src/download-artifact.ts). With neither a name nor an ID, the action can select all artifacts. A single ID extracts straight into `received`. The consumer reads `received/report.json` and treats it as data.
4. **Freshness.** Reject an older attempt even if the commit is unchanged. Run both jobs together again if the upload expired or only the consumer was retried. The metadata checks catch mix-ups, but cannot authenticate a dishonest producer.

## Adapt the workflow

Keep the files in a trusted, connected private repository. Replace the producer's synthetic `fixture` call with `stage` on your own count file and keep the test step required. Adapt the output directories if the checkout already contains them. The sample requires a fresh `out` directory. Split reports by matrix key using the [shard example](../shards).

The template is inactive. To try it after reviewing the jobs, copy it to `.github/workflows/report.yml` on the default branch and dispatch **Check a report across runners** there. Both jobs can incur charges. It requests one day of artifact retention. Remove the trial workflow after checking the upload ID and verifier result. Keep release and publishing permissions out of the trial.

For an artifact from [another run or repository](https://github.com/actions/download-artifact/blob/9000827ccba6bdab643e8b6fd33ac0654aef8333/README.md#download-artifacts-from-other-workflow-runs-or-repositories), confirm the source repository, run, attempt and trust boundary first. The action requires a token with Actions read access to that source. A runner installation does not grant the consumer access to a second repository. Never execute downloaded reports.

## Can a fresh VM retry a test without rebuilding its package?

Yes, when the earlier package is still available and the retry expects the same build input. Keep the artifact in GitHub so a new worker can fetch it. Record its ID and digest at upload. Check the exact checkout and the file the test selects from the archive.

Run the [public pytest snapshot](retry.json) offline with Python 3.10+.

```bash
python3 -B runner-jobs/artifacts/retry.py
python3 -B runner-jobs/artifacts/test_retry.py
```

| Job | Attempt | Observed result |
| --- | ---: | --- |
| [Package](https://github.com/pytest-dev/pytest/actions/runs/51803666680/job/160152634943) | 1 | Uploaded `Packages` as artifact `17855476735` at 15:01:29 UTC on December 25, 2026 |
| [Linux test](https://github.com/pytest-dev/pytest/actions/runs/51803666680/job/160152824494) | 1 | Download succeeded, test failed |
| [Same test](https://github.com/pytest-dev/pytest/actions/runs/51803666680/job/160162231733) | 2 | Download succeeded at 15:25:35 UTC, test passed |

The upload and both downloads logged the same ID and SHA-256 digest. The [workflow](https://github.com/pytest-dev/pytest/blob/f951e6e04bf76e85d35b97ed8bbf4664025b5f24/.github/workflows/test.yml#L285-L308) requests `Packages` by name. Both test logs identify the same `.tar.gz` source distribution for tox. GitHub reported PR head `1fb1f5d9`. All three checkouts used [merge commit `f951e6e0`](https://github.com/pytest-dev/pytest/commit/f951e6e04bf76e85d35b97ed8bbf4664025b5f24), which includes that head. [Pull request workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request) test the merge by default.

The snapshot contains selected API and log fields, plus a separately computed source file digest. It checks the recorded download windows against GitHub's listed expiry of March 25, 2027 at 15:00:42 UTC. Logs and artifacts can disappear earlier. This replay establishes historical consistency. It cannot establish current availability, a trusted producer or the cause of the failure.

### Verify the original archive while retained

With GitHub CLI signed in and read access, stream the [artifact](https://docs.github.com/en/rest/actions/artifacts#download-an-artifact) to the checker. It verifies the 2,290,902-byte ZIP before reading the source distribution in memory. It writes and executes no package files.

```bash
gh api repos/pytest-dev/pytest/actions/artifacts/17855476735/zip | python3 -B runner-jobs/artifacts/retry.py --zip-stdin
```

For your own workflow, compare against digests from a trusted build. Rebuild if the input changed or is unavailable. If every test report must carry the current attempt number, [run every shard](../shards#try-the-matrix-on-one-private-repository) even when the package matches.

The public package job lasted 22 seconds on a standard GitHub runner. Repeating that job alone at the same duration on `floo-4vcpu-ubuntu-2404` would use 0.002567 credits at [0.007 credits per minute](https://getfloo.com/docs/guides/github-actions-runners#runner-rates). This model excludes plan fees, test jobs and time outside the job window. The original public job was free.
