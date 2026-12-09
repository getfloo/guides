# Postgres dump import

[Read the Floo guide](https://getfloo.com/docs/guides/postgres-import-failed).

Run from a clone of this repository with Docker:

```bash
bash postgres-import/check.sh
```

The full dump fails and rolls back. The data-only import restores two rows; the next insert gets ID 3. The container has no network and is removed on exit.
