# Retry a webhook safely after its reply is lost

Run `python3 commit-before-webhook-ack/check.py` from the repo root. The handler commits a synthetic event, drops the first response and acknowledges the retry. Exactly one ledger row remains. Local files and listeners are cleaned up. No payment API is called.
