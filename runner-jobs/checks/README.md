# Will this runner match, and did every required job pass together?

Run from the repository root with Python 3.10 or later. The first command reads a synthetic label snapshot. The tests include a partial rerun.

```bash
echo '{"data":{"labels":["floo-2vcpu-4gib-ubuntu-2404"]}}' |
  python3 -B runner-jobs/checks/check.py labels self-hosted Linux x64 floo-2vcpu-4gib-ubuntu-2404
python3 -B runner-jobs/checks/test_check_inputs.py
```

[Diagnose a skipped or queued comparison](dispatch.md) before changing runner access.

## Check one matrix entry before dispatch

For a connected org, read the [current labels](https://getfloo.com/docs/cli/runners) without starting a job.

```bash
floo runners list --json |
  python3 -B runner-jobs/checks/check.py labels floo-2vcpu-4gib-ubuntu-2404
```

Pass the resolved labels for one job as separate arguments. Repeat for each matrix entry. GitHub requires [one runner matching every label](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/use-in-a-workflow). Keep one distinct Floo label and optional self-hosted, Linux and x64 labels. Putting ubuntu-latest alongside the Floo label prevents a match. Assign different providers to separate matrix entries.

The checker reads labels only. Check groups, repository access, credits, available vCPUs and queue capacity separately. A match does not guarantee a start. The checker ignores workflow YAML and never evaluates expressions. Supply trusted literal arguments.

## Check one complete attempt

For a policy that requires all tests to pass together, get the expected repository, workflow, run ID, latest attempt and full head SHA from a trusted source. Take required display names from the reviewed test plan. Include each expanded matrix name. Do not derive the list from the jobs returned.

This read uses GitHub CLI with Actions read access on an [existing public push](https://github.com/getfloo/guides/actions/runs/51847786475). It checks the single required job named replay. No workflow is dispatched.

```bash
gh api --paginate --slurp 'repos/getfloo/guides/actions/runs/51847786475/attempts/1/jobs?per_page=100' |
  python3 -B runner-jobs/checks/check.py attempt 51847786475 1 8de7d4a12bd1972480366cc51f82226aea8eae01 replay
```

Expect job ID 160293267077. Supply a fresh [attempt export](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt) if the public record expires. Arguments after the SHA are the exact required job names. A missing, repeated, skipped or failed required job returns a nonzero status. Keep private exports private.

For attempt 2 or later, append `--attempt-started-at "$start"`. Set `start` to `run_started_at` from the [specific attempt](https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run-attempt), as in the [comparison command](dispatch.md#read-an-existing-attempt). Each required job must start on or after both the attempt start and its own creation. A missing timestamp or reversed interval leaves the check unresolved. This is a conservative freshness check for teams requiring a full rerun.

The result covers only the supplied export and required names. Independently verify the event, branch, latest attempt, actual checkout and artifact provenance. A passing report cannot authorize deployment. [Retest the reviewed commit](../peak) before releasing.

## Replay three retries

A new job ID can carry an earlier result. GitHub keeps [outputs from jobs outside a partial rerun](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs).

```bash
python3 -B runner-jobs/checks/test_reruns.py
```

[Six public attempts](reruns.json) from `getfloo/floo-cli` retain the run and job fields used here. Each pair has the same head SHA.

| Retry | What changed | Decision |
| --- | --- | --- |
| [Summary](https://github.com/getfloo/floo-cli/actions/runs/48886038397/attempts/2) | `test` changed from 150339980527 to 150440471996. Both show the same 146 seconds on December 11. The retry began December 12 UTC. | Count the new `pr-check` separately. Exclude the old test from fresh migration samples. |
| [Publication](https://github.com/getfloo/floo-cli/actions/runs/47058188466/attempts/2) | `publish` ran again on `ubuntu-latest`. The build ended at 07:28:39 UTC, before the retry at 07:31:56. | For a rebuild policy, hold. For reuse, verify the artifact digest and provenance against the approved revision. |
| [Full retry](https://github.com/getfloo/floo-cli/actions/runs/48943108762/attempts/2) | Both `test` and `pr-check` failed, then both ran again and passed. | Include all four intervals for one passing pair. Coverage was skipped on both attempts. |

The full retry requested `floo-4vcpu-8gib-ubuntu-2404` for tests and `floo-2vcpu-4gib-ubuntu-2404` for the summary. At [0.005 and 0.0025 credits per minute](https://getfloo.com/docs/guides/github-actions-runners#runner-rates), respectively, the two windows cost an estimated `(661 × 0.005 + 4 × 0.0025) / 60 = 0.055250` credits on failure and `(135 × 0.005 + 3 × 0.0025) / 60 = 0.011375` on success. That totals **0.066625 modeled credits per passing pair**.

This example prices only GitHub start-to-finish intervals, excluding setup outside them and plan fees. Never infer charges from a repeated ID, name or interval. Use [settled receipts](../receipts.md) for spend, including any billable work on cancelled attempts.
