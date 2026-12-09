# Run a business-day job at the same local time across DST

With Python 3.9+ and an installed IANA timezone database, run from the repo root:

```bash
python3 business-day-schedule/check.py
```

The fixture evaluates hourly UTC wakes for the March and November 2026
transitions in New York. It accepts 09:00 local on Monday through Friday,
ignores weekends, and accepts one duplicated wake per date only once.
Expect the UTC hour to move 14 → 13 in spring and 13 → 14 in fall.

The in-memory set is a local model, not a persistent job ledger. No hosted
schedule runs. Use a database uniqueness constraint on the local date and job
ID in a real importer.
