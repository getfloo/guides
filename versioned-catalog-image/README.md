# Replace a product image without invalidating immutable URLs

Run `python3 versioned-catalog-image/check.py` from the repo root. Two synthetic PNGs get different content-derived paths. A simulated client keeps the old response while a new catalog pointer resolves to new bytes. No CDN or storage service is contacted.
