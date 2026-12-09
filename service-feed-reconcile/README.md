# Compare principal and interest across servicing feeds

Run `python3 service-feed-reconcile/check.py` from the repo root. The two synthetic formats normalize to cents and report a 30-cent interest delta, plus one unmatched loan on each feed. No actual borrower or loan data is used.
