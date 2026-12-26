# Verify recovered and published research records

Run each command from the repository root with Docker and Python 3.10+.
Each starts and removes a network-isolated Postgres 19.0 container.
Each check prints the server version and stops if it differs from 19.0.
All records and file contents are synthetic. No cloud credentials are used.

## Check two restore receipts

```bash
python3 -B research-records/check.py receipts
```

Restore two local logical dumps into separate databases. Read revision 4
of batch 81 from the first and revision 5 from the second. Match each
read to the expected request, snapshot, destination and key IDs.

The check rejects a missing read, a stale revision, a wrong target key,
a missing snapshot key and a request pointing at the wrong target.
The request and key records are synthetic. This models changing key IDs.
It cannot prove encryption, rotation of key material under one ID or
[provider recovery](https://getfloo.com/docs/guides/backups#restore-key-evidence).

## Finish an interrupted dataset

```bash
python3 -B research-records/check.py dataset
```

The trace arrives before the instrument ID. A calibration upload stops
after seven bytes. Attempt 2 replaces it. A late completion from attempt
1 has the right bytes but the wrong attempt. Attempt 2 first sends
`offset=3`, the right length but the wrong content. Only `offset=2` passes.

The [fixed manifest](dataset.sql) requires both files and the instrument.
The test disconnects before commit and checks that no job appeared.
Two publishers then contend for the same row. Both finish, a retry runs
and the catalog contains one published revision and one job. Temporary
files model private uploads. A real service must authorize the project,
freeze the manifest and bind each attempt to a separate object version.
[Uploading and publishing](https://getfloo.com/docs/guides/publish-a-completed-upload-once#dataset-manifest)
are separate operations.

## Find reports affected by a withdrawal

```bash
python3 -B research-records/check.py recall
```

Two runs use the same [calibration revision](https://getfloo.com/docs/guides/flag-calibration-csv-readings-outside-tolerance).
They feed report A. B depends on A. C uses a different calibration.
A rolled-back withdrawal affects none. Replaying the committed notice
lists A and B once each. Adding D as a later derivative of A puts D
on the same list. C stays clear. All four reports remain in the database.

The [recursive view](recall.sql) follows stored dependencies in one
catalog. It cannot discover missing links, recall downloaded files or
block a download by itself. Check the view at the point of use.
