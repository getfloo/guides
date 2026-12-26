# Can I move the database and keep every upload readable?

From the repository root with Docker, Bash, tar and shasum, run:

```bash
bash railway-db-file-migration/check.sh
```

Two rows survive a dump and restore into a second database in a disposable
Postgres 17 container. The script matches the bytes at each restored key to
the digest recorded on that row.

1. Block a previous ticket version with the same name and byte count.
2. Block a missing label, even with both database rows present.
3. Extract the matching archive. Both reads pass.

The example uses fixed synthetic filenames in temporary directories.
It tests a quiet snapshot. It does not synchronize live writes or test
permissions on a hosted volume or object store.
