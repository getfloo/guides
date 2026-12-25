# What happens when a moderator or editor loses access mid-request?

Run from the repository root with Python 3.10+ and Docker. Each command starts a disposable Postgres 17 container without network access and removes it on exit. The first run can pull the pinned image.

```bash
python3 -B community-publishing/check.py votes
python3 -B community-publishing/check.py publish
```

## Votes during a merge

A merge waits on a moderator grant. Revoking it leaves all three starting votes alone. After reauthorization, a voter locks idea 2 before the merge starts. The merge waits, then reads votes in a fresh statement at READ COMMITTED. Voters 7, 8 and 9 each survive once on idea 1. Reverse the order and the waiting vote sees a closed idea. Return its new destination to the client.

## Revoking publication

A publisher waits for the editor grant or the approval of revision 2. Withdrawing either keeps revision 1 public. A deliberate check violation in the audit table rolls back the pointer and outbox too. Retry twice and only revision 2 is queued once. Revision 3 stays private. A separate delivery worker still needs an idempotency key.

The script verifies blocking with pg_blocking_pids before releasing each lock. The roles are synthetic application records. The test uses local database administrator privileges to inject a fault. Never give that access to a publication worker. No real sign-in, hosted database or email delivery is involved.
