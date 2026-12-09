# Check admin screen and write permissions together

Run `python3 admin-route-and-api/check.py` from the repo root. An admin passes both checks. A member and unknown caller cannot view the admin screen or write. The fixture models app decisions and uses no identity provider.
