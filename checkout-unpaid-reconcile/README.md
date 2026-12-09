# Reconcile a completed payment event once

Run `python3 checkout-unpaid-reconcile/check.py` from the repo root. The fixture rejects an invalid signature, records a synthetic paid event once, and makes no state change for a delayed unpaid event. Its fake HMAC is not a provider signature, and no payment is made.
