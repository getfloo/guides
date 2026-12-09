# Retry offline field-service evidence

Run `python3 field-service-signoff/check.py` from the repo root. A synthetic signer reference and evidence digest are recorded once. An identical offline retry is skipped; changed evidence on the same visit ID is rejected. This does not create a legal or cryptographic signature.
