# Move a Bolt report without publishing the same day twice

The old stock export starts before the switch. The new scheduled job starts after it. Both finish with the same rows. Which one can publish?

Run from the repo root with Python 3.11 or newer. No packages, accounts or network calls are needed after checkout.

```bash
python3 -B bolt-scheduled-export/check.py
```

Expect five tests and `OK`. The harness reads [the cron fragment](cron.example.toml), checks its service, schedule and command, then starts [export.py](export.py) in a separate process with the current Python interpreter. It creates and removes a local SQLite database with synthetic rows. Yesterday's CSV contains A with 7 units. Today's contains A with 5 and B with 2. Both total 7, so a total alone misses the change.

| Local check | Required result |
| --- | --- |
| An old writer finishes after cutover | The old grant fails. The new writer publishes the two-row CSV. |
| The file is short, has a changed quantity or the wrong header | Yesterday remains available. |
| A commit succeeds but the caller ignores its receipt | A new process reports `already published`. A late retry cannot replace the latest day. |
| A corrected snapshot arrives after publication | A changed digest cannot replace an existing day silently. Publish corrections under a separate version. |
| The old process takes over again | Only the fresh grant works. Both earlier generations fail. |

The application compares the owner and generation in the same transaction that stores the CSV. The generation increases on every switch, including handback. This assumes both writers use that check. If the old writer cannot participate, stop it and drain running jobs first.

## What to replace before deployment

The fixture supplies a closed day, a preapproved count and SHA-256 from known bytes, and synthetic grants. Choose a business cutoff, freeze the input independently, and authorize the writer on the server. The test variables are inputs anyone running the test can set. They do not authenticate a job.

For a hosted app, persist the report in a shared database or upload to a new private object and commit its reference in the database. A service's temporary directory cannot hand a file to a separate process on another instance. Configure real credentials and the job image separately. The test covers a single report and store with no email delivery, Bolt project, hosted scheduler or storage service.

[Move a Bolt prototype with a scheduled export job](https://getfloo.com/docs/migrate/from-bolt-with-scheduled-exports)
