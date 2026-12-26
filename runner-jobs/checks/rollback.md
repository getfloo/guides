# How can I tell if a runner change is reversible?

From the repository root, use Python 3.10+ and Docker.

```bash
python3 -B runner-jobs/checks/handback.py
docker run --rm -i --network none python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b python - < runner-jobs/checks/toolchain.py
```

The three unit tests compare synthetic receipts for a baseline, one moved test job and a revert. They reject a rerun of the trial commit, a changed sibling job, a different result and wider workflow permissions. The example assumes a selected-repository installation. Removing the trial repository must preserve the other repository. No GitHub settings change.

For a real comparison record the expected commit first. Keep the workflow run ID, attempt, runner assignment from the job log, effective token permissions, test output and every required conclusion. Check installed repositories separately. [Rerunning a job](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs) keeps the original commit.

The second command checks Linux and CPython 3.12.16, sums stock movements to A=17 and B=8, then rejects a simulated patch change and a one-unit output change. Docker pins this local control only. The check says nothing about the hosted VM's patch level, CPU speed or package availability.

## The trial failed after a second workflow edit

Keep the failed run. Its result can stay red while the rollback passes. Run this rehearsal from the example repository root with Python 3.10+ and Git.

```bash
python3 -B runner-jobs/checks/failed_trial.py
```

The two tests create temporary Git repositories. The first changes only the test label from `ubuntu-latest` to `floo-2vcpu-ubuntu-2404`. A later commit extends the lint timeout. Reverting the trial restores the original label and preserves the new timeout. In the second test, someone changed the same label again. Git reports a conflict and the rehearsal stops there.

The commits are local. The job records are synthetic. The check rejects a rerun of the failed commit, a different Ubuntu label, skipped tests, missing output and wider token permissions. It cannot verify a hosted run.

For one private repository, keep the label change in a separate commit. If it fails, open a [revert PR](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/reverting-a-pull-request) of that commit against the current branch. For a mixed change or conflict, review a narrow patch that restores only the intended label. Replacing the whole file can discard a teammate's edits.

Check a new run on the reviewed revision. Compare the runner assignment, required conclusions, output and effective token permissions with the baseline. [Rerunning the trial](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs) uses its original revision. [Ubuntu latest](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) is a moving label. Compare the logged image and tool versions if the result differs.
