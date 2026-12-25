# How can I tell if a runner change is reversible?

From the repository root, use Python 3.10+ and Docker.

```bash
python3 -B runner-jobs/checks/handback.py
docker run --rm -i --network none python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b python - < runner-jobs/checks/toolchain.py
```

The three unit tests compare synthetic receipts for a baseline, one moved test job and a revert. They reject a rerun of the trial commit, a changed sibling job, a different result and wider workflow permissions. The example assumes a selected-repository installation. Removing the trial repository must preserve the other repository. No GitHub settings change.

For a real comparison record the expected commit first. Keep the workflow run ID, attempt, runner assignment from the job log, effective token permissions, test output and every required conclusion. Check installed repositories separately. [Rerunning a job](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs) keeps the original commit.

The second command checks Linux and CPython 3.12.16, sums stock movements to A=17 and B=8, then rejects a simulated patch change and a one-unit output change. Docker pins this local control only. The check says nothing about the hosted VM's patch level, CPU speed or package availability.
