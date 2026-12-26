# Did my first Linux test run on Floo, and which charge belongs to it?

Open the job in GitHub Actions. Check the runner assignment and the required test step. Follow the matching job link in [Floo Runners](https://app.getfloo.com/runners). For a retry, compare numeric job IDs.

In one public CLI run the same `test` job on the same revision [failed on attempt 1](https://github.com/getfloo/floo-cli/actions/runs/48943108762/job/150532538945) and [passed on attempt 2](https://github.com/getfloo/floo-cli/actions/runs/48943108762/job/150538462587). The job ID changed from `150532538945` to `150538462587`. Only the second ID matches the pass. Keep both attempts when measuring total spend. The public records establish the job results and requested labels. They contain no Floo charges.

## Try the match offline

From the repository root with Python 3.10+, run

```bash
python3 -B runner-jobs/one_job.py --sample
python3 -B runner-jobs/test_one_job.py
```

The [synthetic GitHub response](sample_github_job.json) matches job 102 in the [sample Floo export](sample.json). Expect `Queue 5 s, run 35 s. Reported USD 0.012.` The amount comes from that job, even when the period total or another job with the same name shows a different amount.

## Match your own job

Use one completed GitHub.com test job with a single Floo label. Save the [Floo jobs response](https://getfloo.com/docs/cli/runners#what-did-each-repository-spend) privately outside your repository. Use the billed org. Only its latest 50 jobs are available, so save the export promptly. Keep both responses out of source control.

Run this in Bash from the example repository root with GitHub CLI signed in. Enter the number after `/job/` in the GitHub URL, the expected run head SHA and the exact step name. The [GitHub request](https://docs.github.com/en/rest/actions/workflow-jobs#get-a-job-for-a-workflow-run) reads job metadata. The script reads local files and prints the matched amount and timing.

```bash
(
  set -eu
  umask 077
  work=$(mktemp -d)
  trap 'rm -f "$work/job.json"; rmdir "$work"' EXIT
  printf 'GitHub repository (owner/name) '; read -r repo
  printf 'Job ID '; read -r job
  printf 'Expected full run head SHA '; read -r sha
  printf 'Required test step '; read -r step
  printf 'Absolute path to Floo jobs JSON '; read -r export_file
  gh api "repos/$repo/actions/jobs/$job" >"$work/job.json"
  python3 -B runner-jobs/one_job.py --github "$work/job.json" --floo "$export_file" \
    --job-id "$job" --sha "$sha" --step "$step"
)
```

A missing row can mean the job left the recent window. A blank amount is unknown. A numeric zero is a reported value. Recheck the latest export after metering catches up. This match cannot establish that billing has settled.

Verify the checked-out SHA, test output and any allowed failures in the logs. A successful step can mask a command failure. Check the [same work on both runners](https://getfloo.com/docs/guides/github-actions-runners#compare-one-github-actions-job-on-floo-and-ubuntu) before moving additional jobs.
