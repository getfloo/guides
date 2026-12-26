# Where did the middle release go?

A is running. B starts waiting. C arrives. With GitHub’s default concurrency queue, C replaces B even if `cancel-in-progress` is false. A keeps running. A faster runner cannot recover B.

Run from the repository root with Python 3.10 or later. All inputs are synthetic. The examples make no network requests.

```bash
python3 -B runner-jobs/release-queue/replay.py
python3 -B runner-jobs/release-queue/receipts.py
python3 -B runner-jobs/release-queue/test_release.py
```

## Which requests should wait?

| Work | Group in one repository | Policy |
| --- | --- | --- |
| Replaceable PR checks | Separate group per workflow and PR | Cancel obsolete checks on a new push |
| Only the latest pending request matters | One group per release target | Default queue, leave the running job alone |
| Each release needs a turn | One group shared by workflows writing the same target | `queue: max`, keep a separate record of each request |

[GitHub’s concurrency rules](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) limit a group to one running job or workflow. Group names ignore case. With `queue: max`, 100 more can wait. In the replay, R101 is cancelled. Combining that setting with `cancel-in-progress: true` fails workflow validation. The replay takes arrivals in the order they began waiting. If C reaches the group before B, the waiting list is C, B even when B was dispatched first. Do not derive deployment order from dispatch times.

## Did each requested revision reach the target?

The SQLite example uses one repository and one target. A trusted caller records intent before dispatch. If order matters, allow only the earliest unresolved request to proceed before any side effect. Writers in other repositories need the same external coordination. Checking a receipt after the fact cannot prevent an out-of-order deploy.

1. Assign each request a stable ID, reviewed commit SHA and tested source deploy ID. Retain that record outside the runner. Preserve the ID across retries.
2. Reconcile missing results with the GitHub run, its attempt and the target’s deploy history. A cancellation can arrive after deployment. An empty receipt alone never authorizes another deploy.
3. Check the [release and running revision](https://getfloo.com/docs/guides/verify-the-commit-running-after-release). Compare the source deploy and commit to the request, the target deploy ID to the release and the served build SHA to the expected revision. Capture evidence while that revision is live.
4. Keep a separate receipt per request. B and C use the same SHA but different builds. After reopening the file, B and C remain unresolved. The example supplies reconciled results for both. Replaying C leaves three receipts total.

The fixture assumes one run attempt per request confirmation. It rejects a reused deployment ID, an unreviewed build and conflicting results. The protected build flag represents evidence from a trusted caller. It cannot authenticate an artifact. Never read authorization from a PR’s payload. For an image identity requirement, verify a digest independently.

This is a local consistency check. It uses a temporary file and deletes it after the demonstration. It neither executes deployments nor guarantees exactly-once delivery. A real coordinator also needs persistent storage, access controls and coordination across workers.
