# What survives a worker shutdown?

From the repository root on macOS or Linux with Python 3.11+, run
`python3 -B invoice-drain/check.py`. The parent signals only the test process
it starts. No external queue or invoice service is used.

| Interruption | Saved invoices | What the replacement does |
| --- | --- | --- |
| SIGTERM during invoice 2 | 1 and 2 | Starts at 3 |
| SIGKILL during invoice 2 | 1 | Starts at 2 |
| Changed input | 1 and 2 | Refuses the batch |
| Damaged saved result | 1 and 2 | Stops before 3 |
| Lost acknowledgement | All three | Marks done without another result |

The test stores synthetic result digests and the cursor in one SQLite
transaction per invoice. A replacement starts only after the first process
exits. For overlapping workers add a lease and fence writes by attempt.
For a remote send, reconcile the recipient's receipt before replay. A local
commit cannot settle an external delivery.

These are controlled process exits, with no hosted shutdown timing.
See [invoice exports on Floo](https://getfloo.com/docs/guides/send-http-tasks-to-a-python-worker#can-an-invoice-export-take-90-seconds-to-finish-during-a-release).
