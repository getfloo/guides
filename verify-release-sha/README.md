# Verify the deployed commit

Run `python3 verify-release-sha/check.py` from the repo root. One loopback endpoint returns HTTP 200 for both checks. Verification rejects the wrong synthetic commit SHA and accepts the expected SHA. No real release is made.
