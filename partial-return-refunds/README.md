# Track refunds across partial returns

Run `python3 partial-return-refunds/check.py` from the repo root with Python 3. It checks an example policy of refunding outbound shipping only after all items are returned. Two partial returns refund 3000 item cents and 500 shipping cents total. A repeated event and a second claim for the same item do not add a charge. No payment API is called.
