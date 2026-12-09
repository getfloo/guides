# Reconcile warehouse acknowledgments

Run `python3 warehouse-ack/check.py` from the repo root. The synthetic receipt stream has one duplicate and one late event. The order stays packed at sequence 3 with three unique receipts. No warehouse connection or shipment is made.
