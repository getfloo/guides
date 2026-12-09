# Invoice identity per vendor

With Python 3 installed, run `python3 invoice-identity-per-vendor/check.py` from the repo root. Two vendors reuse one number; an identical retry is skipped and a conflicting row held. Uses local synthetic data only; no hosted service is contacted. Temporary files and containers are removed.
