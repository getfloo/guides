# Does one CI job see files from the last job?

A file can travel through a reused home directory, a cache or an artifact. Test the first path with a harmless marker. Check the other two in workflow configuration. Never put a credential in a probe.

## Rehearse offline

From a reviewed copy of this repository, run with Python 3.10+, Bash and Git 2.28+.

```bash
python3 -IB runner-jobs/contributors/rehearse.py
```

Expect seven passing tests. The script runs the shell steps from the two adjacent templates in temporary directories. It creates its own Git commits. Never run it against templates supplied by a contributor.

- The second job passes with a separate home and fails with a shared home, a leftover symlink or a missing home.
- The whitespace check accepts a clean synthetic merge. It rejects a line with trailing space and a commit without two parents.

The rehearsal uses no runner, account or network. It does not evaluate GitHub settings or simulate checkout credentials.

## Check the home directory on a trusted private repository

The optional [manual workflow](carryover.yml) runs two billable [Floo jobs](https://getfloo.com/docs/guides/github-actions-runners). Each has a two-minute timeout. Both request the same label, with no checkout, cache, artifacts or repository token permissions.

1. [Verify repository access](https://getfloo.com/docs/cli/runners) and the label. Review the file and save it as `.github/workflows/carryover.yml` on the default branch of a trusted private repository.
2. Dispatch **Check for a file from a previous job** from that branch. Require two successful jobs in the same attempt. Look for `marker created`, then `marker absent`. For a new measurement, use a new dispatch.
3. If the marker persists, stop the trial. Keep the job IDs for investigation and withhold sensitive work. Remove the trial workflow after the check.

Absence shows only that the second job did not see that path. A scheduler can pick a different host. Two successful jobs cannot establish complete VM isolation, deletion of every file or a safe cache policy.

## Check a fork without running its build scripts

Review the [GitHub-hosted example](fork.yml) alongside [GitHub's fork settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository). Keep untrusted forks off self-hosted runners. Review workflow changes and the current revision before approving a run. Contributors can change workflow files in a PR.

The template checks a proposed merge for whitespace errors on `pull_request`. It requests read access to repository contents, disables persisted checkout credentials and fetches two levels of history. It runs no project scripts. It cancels superseded checks on the same PR and times out after three minutes. A timeout limits that job. Retries and additional workflows can still incur charges.

Do not add secrets, write permissions, deployment environments or a shared cache. A PR may read base-branch [cache entries](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching). Build release inputs again on the protected branch. Keep existing required tests in place.
