# Check a vendor certificate before asking for another copy

Run from the repository root with Docker and Python 3.10+.

```bash
python3 -B vendor-checklist/check.py
```

The command checks Postgres 19.0 in a disposable container with networking
disabled. The first run can download the pinned image. The example has one
certificate requirement per vendor. All people, dates and uploads are synthetic.

| Race or retry | Expected outcome |
| --- | --- |
| Ada finishes uploading while her membership is removed | Publication waits for removal to commit and fails. Ada and a supplier from vendor B cannot read the current file. |
| Max approves revision 1 while Lee replaces it | The old approval fails. The wrong digest and the supplier's own decision also fail. Only Max's rejection of revision 2 remains. |
| Two scheduled jobs queue the same reminder | One initial notice and one replacement notice. Only the current contact can receive the current request. Moving the deadline suppresses it. |

[portal.sql](portal.sql) uses fixed metadata in place of a private object store.
The server must verify the caller's session, allocate an immutable object key
and check the stored bytes before marking an upload complete. The SQL runs as
a local administrator. The actor arguments stand in for verified identities.
Keep these operations behind your API and restrict database access.

The queue counts requests. A sender still needs to recheck eligibility at
dispatch and reconcile an unknown response before retrying. No provider
authentication, object download or email delivery is tested.

[Build the vendor portal](https://getfloo.com/docs/guides/review-vendor-documents-and-remind-missing-files)
