# Check both limits before a ticket sale

Run `python3 -B ticket-sale-capacity/check.py` from the repository root
with Python 3.11+, Git and the Floo CLI on macOS or Linux. Tested with
CLI 2026.12.25. No sign-in required. The script copies the manifest to
temporary Git repositories and directs the CLI to loopback.

The four tests check a prod floor and ceiling of ten, dev and preview
defaults, a missing ceiling, the return to a floor of one, and idle cost.
With the ceiling missing, the signed-out CLI can report a minimum of ten
and a maximum of three. The check rejects that pair. A local plan does
not report the applied limits or count ready instances.

For nine extra idle instances, 15 minutes costs about 0.051 credits at
the example rates. Starting five minutes early and finishing five minutes
late raises the estimate to 0.085. Check [current rates](https://getfloo.com/pricing)
before budgeting. The estimate excludes serving activity and other services.

No reservation, timer, deployment or load test runs. The Dockerfile is
a parsing fixture. See [Floo scaling](https://getfloo.com/docs/guides/scaling#can-i-reserve-ten-instances-for-a-15-minute-ticket-sale).

## Can a staff planner follow London office hours?

Run `python3 -B ticket-sale-capacity/office.py` from the repo root with
Python 3.11+, Git, the Floo CLI and system time zone data. The four tests
compare an example weekday policy with two static, signed-out prod
preflights using the helper in `check.py`.

The policy requests one warm instance at 07:50 London time for an 08:00
opening and allows scale-down at 18:00. It checks the Fridays and Mondays
around both UK clock changes in 2026, a stale scale-down decision and a
weekend. A fixed 07:50 UTC trigger would arrive at 08:50 in summer.

This example only calculates the desired minimum. It schedules nothing,
ignores holidays and cannot establish readiness or zero weekend usage.
See [weekday reservations](https://getfloo.com/docs/guides/cold-starts#can-i-reserve-weekdays-only-for-a-london-office).
