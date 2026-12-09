# Rotate a scoped key with overlap

Run `python3 rotate-scoped-key/check.py` from the repo root. Two fake read keys overlap briefly. Both can read, neither can write, and the new key stays valid after retiring the old one. No key is issued to a real service.
