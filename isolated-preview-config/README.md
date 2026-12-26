# Refuse a production value in a preview fixture

Run `python3 isolated-preview-config/check.py` from the repo root. A synthetic preview value passes and a synthetic production-labeled value is refused. No real credentials, platform configuration or deployment is accessed.

## Can customers open the PR?

Run `python3 -B isolated-preview-config/review.py` with Python 3.11+, Git and
the Floo CLI. Four tests exercise one team's review policy. The signed-out CLI
checks the manifest for prod and preview. A second manifest adds an explicit
public route. Its syntax passes while the team policy stops for route review.

The fixture uses temporary files and a loopback API URL. It assumes default
routing, a complete synthetic list of active members and pending invitations,
and the same reviewers for every PR. A pending invite counts as future access.
The policy checks only those inputs. It cannot test hosted sessions or
retrieve live settings. Inspect every explicitly routed path separately.
[Check the page and API with real reviewer and customer profiles](https://getfloo.com/docs/guides/preview-environments#can-a-removed-reviewer-still-read-a-saved-link)
before sharing. Use synthetic data.
