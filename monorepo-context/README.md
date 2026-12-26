# Build a service that imports a sibling package

With Docker running, run from the repo root:

```bash
bash monorepo-context/check.sh
```

Expected: the service-only build context fails at COPY; the repo-root context
builds the image and prints `Shared package loaded` on execution. This is a local
Docker test. It removes its tagged image and temporary log on exit.

## Which services change when one package changes?

Run `python3 -B monorepo-context/selection.py` from the repository root with
Python 3.11+, Git and Node.js 22+ on macOS or Linux. No install or Docker needed.

The test commits a temporary repository with 12 small programs. Invoice
and quote import the tax package. Catalog only shares their root context.
Nine programs have their own directories. The test runs Node, compares Git
trees at each configured build scope and removes the repository on exit.

| Committed edit | Changed program output | Changed input trees |
| --- | --- | --- |
| Shared tax value | invoice, quote | invoice, quote, catalog |
| local0 only | local0 | local0, invoice, quote, catalog |

An uncommitted edit leaves HEAD unchanged. A copy of invoice without its
sibling package fails to load. The Git comparison models source scope for
these ordinary files. It does not run a provider build, reproduce a cache
key or predict timing. See the [hosting decision](https://getfloo.com/docs/guides/fix-monorepo-build-context#will-a-shared-package-rebuild-only-its-importers).
