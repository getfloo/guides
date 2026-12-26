# Keep the form available when model calls stop

From the repository root, run `python3 -B form-allowance/check.py` with Python 3.11+.
Five tests use a temporary SQLite file, independent connections and no model.

Each of two callers can spend 80 units. Both want 60 of the same 100 units.
Only one gets permission to send. A lost response holds all 60. A final charge
of 35 leaves 65 shared and 45 for that caller. The second caller can proceed.

The example models one period. The server supplies the actor and token counts.
For anonymous traffic, keep the shared limit even if a visitor starts a new session.
Enforce the maximum input, output and rates before calling. Include every billable
component. Disable automatic retries or reserve for each possible dispatch.
Bind the submission ID to the full effective input, including model and settings
if they vary. Keep the receipt and session IDs out of public logs.

A missing result can leave a reservation open indefinitely. Reconcile against a
trusted receipt or investigate manually. A browser timeout or aggregate spend
report cannot settle one call. A cost above the assumed maximum invalidates
the model. Stop dispatching and review the bounds. This example has no provider
adapter or automatic circuit breaker.

See [Floo billing controls](https://getfloo.com/docs/guides/budget-controls#does-the-cap-stop-model-calls-from-a-public-form)
and the [Postgres month-end test](https://getfloo.com/docs/guides/test-concurrent-reservations-in-postgres#run-three-races-on-local-postgres).
