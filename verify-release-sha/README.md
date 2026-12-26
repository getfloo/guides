# Verify the deployed commit

Run `python3 verify-release-sha/check.py` from the repo root. One loopback endpoint returns HTTP 200 for both checks. Verification rejects the wrong synthetic commit SHA and accepts the expected SHA. No real release is made.

## Did prod reuse the tested images?

Run `python3 -B verify-release-sha/images.py` from the repo root with Python 3.11+.
Six tests check a web service and worker. Even a second build with identical
manifest bytes fails the skipped-build requirement. A changed worker or a
different source deploy also fails.

The release and step fields are synthetic. The live ID, the ID used to fetch
steps and each service's platform manifest must come from trusted observations.
The check hashes local zero-layer OCI examples. It does not fetch running images,
authenticate receipts or build a container. See the [release evidence guide](https://getfloo.com/docs/guides/verify-the-commit-running-after-release).

## Can the scanner team hold a fix through the shift?

Run `python3 -B verify-release-sha/shift.py` with Git 2.28+ and Python 3.11+
on macOS or Linux. Three tests use temporary Git repositories. A fresh local tag
selects tested commit A even after main advances to B. A second deploy of A
needs a new sign-off. Early, expired and missing approvals block the release.

This is an example team policy. The window, sign-off and candidate deploy IDs
are synthetic. Recheck the source ID after release because a deploy can change
between approval and publication. No Git remote, scheduler or Floo account is
used. See [warehouse shift handover](https://getfloo.com/docs/guides/rollbacks#can-i-hold-a-release-until-the-warehouse-shift-ends).
