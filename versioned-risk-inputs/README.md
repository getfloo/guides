# Replay a versioned toy risk calculation

Run `python3 versioned-risk-inputs/check.py` from the repo root. A deliberately invented ruleset produces 14 points. A changed weight has a new run ID and returns 16; the original still replays at 14. No real risk model or financial data is involved.
