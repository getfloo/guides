# Preview commit correlation

Run `python3 preview-commit-correlation/check.py` from the repo root with Python 3. Old ready and failed updates do not replace the active commit’s queued and ready statuses. No hosted service, live pricing or provider benchmark is exercised.

## Did I open the build I meant to review?

Run `python3 -B preview-commit-correlation/review.py` from the repository
root with Python 3.10+. The test reads synthetic
[preview response fields](https://getfloo.com/docs/api-reference/previews/get-preview)
before and after a real HTTP request to a loopback server. It rejects an
old build that returns 200 at the right SHA and a new deploy of that SHA
during the check. Only a stable match proceeds to functional testing.

The sample app owns `/version`. Give each build a unique, nonsecret marker
and record the expected marker independently. A retry can reuse a build.
Without a distinct marker, two builds of the same commit can look identical.
This tests a review policy on one route, without a hosted preview or credentials.
[Match a preview to its commit](https://getfloo.com/docs/guides/match-preview-status-to-the-current-commit).
