# Probe rollback after a failed release

Run `python3 rollback-after-failing-release/check.py` from the repo root. A local synthetic revision returns 500. Switching back recovers the previously written record and accepts a new one in the same temporary database. No real release or rollback happens.

## What does a 5% checkout trial hide?

Run `python3 -B rollback-after-failing-release/checkout.py` with Python 3.11+. The five tests assign every twentieth synthetic request to the changed code. Two failures after the SQLite commit produce a 2% overall error rate and a 40% trial error rate. The example stops new trial assignments above 10% after five trial responses. Those thresholds illustrate the arithmetic only.

A previously assigned request can finish. The stable code returns the original receipt for a retry and rejects a changed item under the same key. The fixture uses one synthetic customer and sequential requests. Scope keys to the authenticated customer and compare the full operation in a real app. This tests application behavior locally, without a payment processor or live routing. See [Floo rollbacks](https://getfloo.com/docs/guides/rollbacks).

## Can an older API update a row without erasing a newer field?

Run `python3 -B rollback-after-failing-release/shared.py` from the repo root with Python 3.11+ and Docker running. Docker may pull the pinned Postgres 17 Alpine image. The database has no published port. The two HTTP servers listen on loopback.

API A reads an order. A migration adds a nullable bin and the attempt to require it fails. API B sets the bin to B7, which advances the row revision. A rejects its stale edit with HTTP 409. Stop B and retry the quantity edit through A with the current revision. Restart B and check that quantity 3 and bin B7 coexist at revision 3.

The single test uses fixed synthetic operations and a disposable database. It does not move hosted traffic or test sign-in. See [the preview rehearsal](https://getfloo.com/docs/guides/verify-rollback-after-an-http-500).
