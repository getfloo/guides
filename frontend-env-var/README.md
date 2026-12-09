# Missing frontend environment variable

[Read the Floo guide](https://getfloo.com/docs/guides/frontend-env-var-missing-after-deploy).

Run from a clone of this repository with Docker:

```bash
bash frontend-env-var/check.sh
```

The first build has no value. The fixed build writes `https://example.test/api` into a JavaScript asset. This uses a minimal asset generator, not the Vite compiler.
