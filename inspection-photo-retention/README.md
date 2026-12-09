# Check photo-review access and expiration

Run `python3 inspection-photo-retention/check.py` from the repo root. An assigned reviewer can read synthetic evidence before expiration, another reviewer cannot, and the in-memory object is removed at expiry. No real image is used.
