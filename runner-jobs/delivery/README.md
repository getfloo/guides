# Did the commit that passed CI reach dev?

Move one read-only test job to a [Floo runner](https://getfloo.com/docs/guides/github-actions-runners#first-linux-job). Keep the existing merge rules and release permissions. In a GitHub-connected app, a [default-branch push starts dev](https://getfloo.com/docs/cli/deploys). The test job and the build can run at the same time.

Two public Floo CLI jobs illustrate the separation. The [test](https://github.com/getfloo/floo-cli/actions/runs/51695778182/job/159804962225) and [publication](https://github.com/getfloo/floo-cli/actions/runs/51727004475/job/159908759161) both succeeded at `e2416d86b427f6eeb7d03030453340642975f8b3` on different runner sizes. They cover a binary release. Checking a running app takes an additional observation.

## Replay the decision

From the repository root with Python 3.10+, run the following in a fresh directory for receipts.

```bash
out=$(mktemp -d)
python3 -B runner-jobs/delivery/check.py healthy "$out/pass.json"
python3 -B runner-jobs/delivery/check.py new-push "$out/hold.json"
```

The second command exits 1. Compare `before.branch_head` and `after.branch_head` in `hold.json`. The quote passed, but another commit arrived. The check keeps both observations and refuses to overwrite a receipt.

```bash
python3 -B -m unittest discover -s runner-jobs/delivery
```

The tests use synthetic job and deploy records. A loopback HTTP server returns a quote, a stale build, a wrong price, a redirect, a denial, a server error and invalid JSON. The example never calls GitHub or Floo.

## Adapt the check to a trusted observer

`decide` takes normalized observations, not raw API responses. The sample CLI always uses fixtures. In a trusted workflow outside PR code, supply these inputs.

1. Pin the repository, workflow, job, run ID, attempt, exact default-branch commit, app and candidate dev deploy ID independently. Use the post-merge test for that SHA. Keep read credentials out of PR jobs.
2. In `read_state`, refresh the branch tip, latest test attempt and required test step, then the current dev deploy ID, state and full commit. Reject missing, ambiguous or stale records. [Commit status](https://getfloo.com/docs/cli/status) can include a commit in a later build. Check the [deploy history](https://getfloo.com/docs/cli/deploys) too.
3. In `smoke`, request a fresh, read-only response from the expected app over HTTPS with a timeout and redirects disabled. Here two units at 350 cents must return `{"sha":"<build SHA>","cents":700}`. The app reports its own build SHA. Keep credentials, headers and customer data out of observations.
4. Recheck the identities after the request. Save each receipt in trusted storage outside the runner before acting. Hold on a failed check, an exception or a missing receipt. The two reads cover a point in time. They cannot lock the branch or prove image identity.

For prod, [match the release to the tested dev deploy](https://getfloo.com/docs/guides/verify-the-commit-running-after-release) and check the prod route separately. A failed check here leaves traffic unchanged. If a live version breaks a request, [choose a compatible earlier deploy and verify recovery](https://getfloo.com/docs/guides/rollbacks#verify-rollback).
