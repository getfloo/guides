# Can a manager safely reimport an old spreadsheet?

Run `python3 regional-csv/check.py` from the repository root with Python 3.10+. It uses an in-memory SQLite database and synthetic identities.

Jo exports East offices 1 and 2. A colleague edits office 2. When Jo imports both rows, the second row fails its revision check. Office 1 rolls back too. Jo refreshes, reviews the new value and retries. The next upload of those same bytes returns the existing receipt without changing either row.

The server looks up the manager's current region inside the transaction. The file can only supply an office ID, revision and seat count. Try adding a West office to the file. A missing, stale or out-of-region record aborts the file with the same error. Removing Jo's grant also blocks the receipt lookup.

This policy accepts small files of edits to existing offices. Revisions increase on every accepted row. Keep IDs stable and never reuse a retired ID. Different bytes get a new digest but still need current revisions. A receipt identifies a past commit and says nothing about current values.

SQLite serializes writers here. In Postgres lock the current grant before applying edits and serialize retries for that grant. See [regional access](https://getfloo.com/docs/guides/scope-customer-record-reads-by-tenant#can-regional-managers-edit-a-csv-after-changing-teams) and [CSV staging](https://getfloo.com/docs/guides/import-large-csv-with-postgres-staging). Supply the identity from a verified session. This script tests neither a live session nor concurrent Postgres transactions.
