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
