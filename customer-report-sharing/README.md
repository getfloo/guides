# Share one report with a customer

Run `python3 customer-report-sharing/check.py` from the repo root. A synthetic invited viewer can read its report, cannot read another report, and cannot enter the operator console. The fixture tests app rules, not a sign-in service.

## Can an old export job send a corrected balance?

From the repository root, use Docker and Python 3.10+.

```bash
python3 -B customer-report-sharing/release.py correction
```

A correction moves 50 cents between two wires. The total stays at 1,000 cents. The old worker waits for the correction to commit, then queues nothing. The new CSV needs approval of its own digest. A retry after approval creates no duplicate. The assigned reader gets the corrected rows and a different reader gets nothing.

## What if a receipt arrives after revocation?

```bash
python3 -B customer-report-sharing/release.py receipt
```

The notification refers to a report behind sign-in. Revoking the grant blocks the original link. Reinviting the same person with a new grant leaves that link blocked. The late acceptance closes only the original notification. The new revision stays pending. A wrong digest, wrong recipient or duplicate receipt cannot close it.

Both tests use one report, synthetic identities and disposable local Postgres 19.0. The script acts as the trusted publisher and treats each batch as immutable. In a multi-report service, include the report ID in revision and delivery keys. Verify provider receipts before recording them. The example simulates acceptance and checks database decisions, without sending a message or contacting an identity provider. Revocation cannot recall downloaded data.
