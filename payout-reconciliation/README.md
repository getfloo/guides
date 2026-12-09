# Reconcile ecommerce payouts by order

With Python 3, run from the cloned repository root:

```bash
python3 payout-reconciliation/report.py
python3 payout-reconciliation/check.py
```

The synthetic report allocates captures, fees, and refunds to each order within
its payout, then compares the calculated payout with a separate deposit file.
Expect zero differences for PAY-01 (12,005 cents) and PAY-02 (3,350 cents). A
refund for ORDER-02 reduces PAY-02 even though the capture settled in PAY-01.
The checks inject a one-cent mismatch, unmatched payouts, and a duplicate event.

The input is synthetic CSV, one currency, and already allocated to payout and
order IDs. Provider-specific exports, adjustments, foreign exchange, and live
payments are outside this example. The test removes its temporary inputs.
