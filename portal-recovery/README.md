# Can the recovery site serve the right invoice?

Keep a receipt for a synthetic upload outside the restore. Check the approved
destinations and current access list before directing traffic to the recovery site.

From the repository root with Python 3.11+:

```bash
python3 -B portal-recovery/copies.py
python3 -B portal-recovery/first_read.py
```

The six inventory tests cover a fictional contract allowing two named regions.
A local app backup can pass while a log export, file replica or restore target
fails. The expected routes come from a separate checklist. The test cannot
discover an omitted system, authenticate an evidence reference, or certify
residency. Include previews, support copies and downstream processors when
building your own inventory.

The six recovery tests use SQLite and in-memory files. An old database and
its matching file agree with each other but miss the last acknowledged revision.
A passing read returns revision 2 to the client and no bytes to a former reader
or a different project. The fixture assumes trusted identity, current grants
and an independent receipt. It models one read, without measuring failover time.

## What does the deployment config prove?

With Git and the [Floo CLI](https://getfloo.com/docs/cli/overview) on PATH:

```bash
python3 -B portal-recovery/preflight.py
```

The signed-out preflight checks the connection settings for Postgres and
Storage and rejects a copy of the plan missing a service. It uses a temporary
repository, a parsing-only Dockerfile and a loopback API URL. No deploy runs.
The plan cannot prove placement. Check the [EU hosting decision](https://getfloo.com/docs/guides/networking#can-i-keep-all-app-data-in-the-eu)
before choosing a host.
