# Send an HTTP job to a separate worker

Run `python3 http-to-worker/check.py` from the repo root. The loopback-only HTTP service accepts a synthetic request, then a separate worker process writes the result. The HTTP service reads back 42. Local state is removed, and no hosted service is run.

## Which service imported the statement?

From the repository root with Python 3.11+, Git and the [Floo CLI](https://getfloo.com/docs/cli/overview):

```bash
python3 -B http-to-worker/layout.py
python3 -B http-to-worker/replay.py
```

The [manifest](connector.toml) is a parsing fixture. The signed-out CLI
uses a temporary Git repo, stub Dockerfiles and a loopback API URL. It checks
a public web service. Only the internal API and worker receive Postgres settings.
The worker shares the API's build directory and has its own command.
A nightly command queues work in this design. Its image and command names
are illustrative. These tests build no images and run no scheduler.

The four layout tests separate CLI validation from local policy. A missing
worker command fails preflight. An API with public ingress is valid syntax.
Our policy rejects that layout and any explicit route to the API or worker.
See [service routing](https://getfloo.com/docs/guides/multi-service-routing).

The five replays need only Python. Loopback HTTP servers return HTML at
`/api/statement` on the web port and JSON on the API port. The web handler
returns only a synthetic count. Worker v1 stops after committing two rows
in SQLite. Worker v2 acknowledges the job without adding the rows again.
Use shared Postgres for a deployed queue. Key real imports by source,
account and statement ID and handle corrected versions separately.

The receiver records use documentation addresses and fictional identities.
The test compares both sides of a replacement against a fixed expectation.
It cannot show the IP a real recipient observed. Verify the
[shared IP](https://getfloo.com/docs/guides/networking#stable-outbound-ip)
and authenticated identity at the recipient. No bank, credential, hosted
route or external model is involved. Add authorization before returning
private data from any public handler.
