# Resume an interrupted cursor-based import

Run `python3 paginated-import/check.py` from the repo root. The synthetic source returns opaque cursors. The second page fails before its checkpoint, then a fresh connection resumes the same page and leaves three unique rows. Local state is removed.
