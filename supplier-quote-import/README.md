# Stage supplier quote variations for review

Run `python3 supplier-quote-import/check.py` from the repo root. Four synthetic rows remain traceable; two incompatible prices for the same supplier/SKU/variant stay open for review instead of silently overwriting each other.
