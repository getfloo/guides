# Alert when a scheduled job misses its output deadline

Run with Python 3 from the cloned repo root:

```bash
python3 job-freshness-alert/check.py
```

The synthetic job has a 15-minute grace period. The fixture checks a stale
output before the deadline, missing telemetry, a stale output at the deadline,
a completed output, and a repeated check after reopening the SQLite file.
Expect one alert row in the outbox and no early or misclassified alert.

The check removes its temporary database. It does not start a hosted cron job
or deliver a notification. An external sender must use an idempotency key of
its own if its delivery can be retried.
