# Dry-run expired exports

Run `python3 export-retention-plan/check.py` from the repo root. A synthetic dry run selects only one old unreferenced file. The exact-cutoff and actively referenced files remain after the temporary deletion check. No remote storage is used.
