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

Suppose unit passed and web failed on attempt 1. If only web ran on attempt 2, a policy requiring both in one attempt still needs a full rerun. GitHub supports [partial reruns](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs). This stricter policy is optional. Keep every billed attempt in the [cost calculation](../receipts.md).

The result covers only the supplied export and required names. Independently verify the event, branch, latest attempt, actual checkout and artifact provenance. A passing report cannot authorize deployment. [Retest the reviewed commit](../peak) before releasing.
