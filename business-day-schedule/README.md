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

## Which rows belong to a monthly statement?

Use Python 3.11+ with IANA timezone data, from the repository root.

```bash
python3 -B business-day-schedule/close.py periods
```

Build each monthly interval from two local midnights, then convert both to UTC. In New York, March 2026 spans 743 hours and November spans 721. The first eligible weekday at 09:00 after November is December 2 in the example because the office marks December 1 closed. July's August 1 weekend moves the run to August 3. These are synthetic calendar rules.

## Can a late manual retry consume the next period?

```bash
python3 -B business-day-schedule/close.py retry
```

The local SQLite ledger reopens after a simulated lost response. March stays at two rows and 1,000 cents when the operator requests March in May. The scheduled path still finds April's 90 cents at the exact March cutoff. A backdated line outside the saved intake sequence stays out. Corrections require a separate revision.

One statement stream, one writer at a time and three committed input rows at the cutoff. The intake sequence is an explicit closed batch in this example. A generated row ID alone cannot establish commit order across concurrent writers. The manual period comes from the application. This fixture never starts a hosted job.
