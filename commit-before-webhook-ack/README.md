# Retry a webhook safely after its reply is lost

Run `python3 commit-before-webhook-ack/check.py` from the repo root. The handler commits a synthetic event, drops the first response and acknowledges the retry. Exactly one ledger row remains. Local files and listeners are cleaned up. No payment API is called.

## Can support replay just one failed delivery?

Run from the repository root with Python 3.10+.

```bash
python3 -B commit-before-webhook-ack/support.py
```

Six tests use separate SQLite databases for the support app and receiver. Sam selects shop A’s first delivery twice. The receiver commits event 7 and loses its reply. Retrying the pending attempt leaves one receipt. Shop A’s next failure and shop B’s delivery with the same number stay untouched.

The worker checks the operator, original destination and retention window again at handoff. A conflicting receipt needs manual review. The example models one worker and a receiver that deduplicates by shop, destination and event. It uses synthetic data and no network, provider signature or hosted service.
