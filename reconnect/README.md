# What does an offline client send after the server discards history?

Run from the repository root with Python 3.10+ and Docker. Each replay creates a disposable Postgres 17 container with networking disabled and removes it on exit. Docker can pull the pinned image on first use.

## Replace an expired phone cache

```bash
python3 -B reconnect/phone.py
```

The phone's cursor is 4. The server retains changes only after 6. Its current project snapshot at 8 no longer includes a deleted visit. A second device writes 9 before the phone applies the snapshot.

The script interrupts a SQLite transaction, closes the database and reopens it. Cache and cursor stay at 4. Retrying replaces only project 7, preserves its unsent draft for review and advances to 8. A fresh read still finds 9. A delayed copy of snapshot 8 cannot rewind the phone. The server refuses an update to the deleted visit.

This tests an app protocol with one local sync writer and an interrupted transaction. It does not emulate a device power loss. Scope every cache, cursor and draft by verified user as well as project. A revoked user must lose access to cached records.

## Compact an editor log while a writer is offline

Use Node.js 22+ and npm as well.

```bash
npm ci --prefix reconnect --ignore-scripts --no-audit --no-fund
python3 -B reconnect/editor.py
```

The phone edits a Yjs document while offline. The server captures a binary snapshot at operation 1. Another edit lands before compaction commits. A rollback must preserve both log entries. On commit the server deletes only operation 1, keeping the later update and both operation receipts. Changed bytes under an old ID fail. Replaying an identical update creates no second entry.

The phone receives the [missing updates](https://docs.yjs.dev/api/document-updates) using its state vector. Both writers and a fresh client converge with all three letters, one snapshot and two later updates. Letter order can vary.

The fixture uses a single document, one compactor, synthetic IDs and fixed SQL with hex-encoded data. Use parameterized queries, verify document access before every sync and store receipts through the supported retry window. Competing compactors need a conditional snapshot update. These tests cover persistence and replay. They do not run browser storage, presence or live network fan-out.
