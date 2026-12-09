# Build a service that imports a sibling package

With Docker running, run from the repo root:

```bash
bash monorepo-context/check.sh
```

Expected: the service-only build context fails at COPY; the repo-root context
builds the image and prints `Shared package loaded` on execution. This is a local
Docker test. It removes its tagged image and temporary log on exit.
