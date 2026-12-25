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
