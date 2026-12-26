# Probe rollback after a failed release

Run `python3 rollback-after-failing-release/check.py` from the repo root. A local synthetic revision returns 500. Switching back recovers the previously written record and accepts a new one in the same temporary database. No real release or rollback happens.

## What does a 5% checkout trial hide?

Run `python3 -B rollback-after-failing-release/checkout.py` with Python 3.11+. The five tests assign every twentieth synthetic request to the changed code. Two failures after the SQLite commit produce a 2% overall error rate and a 40% trial error rate. The example stops new trial assignments above 10% after five trial responses. Those thresholds illustrate the arithmetic only.

A previously assigned request can finish. The stable code returns the original receipt for a retry and rejects a changed item under the same key. The fixture uses one synthetic customer and sequential requests. Scope keys to the authenticated customer and compare the full operation in a real app. This tests application behavior locally, without a payment processor or live routing. See [Floo rollbacks](https://getfloo.com/docs/guides/rollbacks).
