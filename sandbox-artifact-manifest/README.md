# Collect same-named sandbox artifacts

Run `python3 sandbox-artifact-manifest/check.py` from the repo root. Two local workers produce identical filenames under distinct task paths. Both manifest hashes match. Temporary files are removed and no hosted sandboxes are created.
