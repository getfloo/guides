# Expire an invitation without removing membership

Run `python3 invitation-expiration/check.py` from the repo root. An unused invite fails exactly at its deadline; a second invite succeeds before expiration and cannot be reused. Its member remains after the deadline. The fixture stores no real email addresses or credentials.
