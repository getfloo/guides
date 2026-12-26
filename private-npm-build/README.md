# Restore a private npm dependency from a monorepo

Run `bash private-npm-build/check.sh` from the repository root with Docker
BuildKit and Python 3.11+ on macOS or Linux. Use a local Docker builder.
The pinned Node image may be downloaded once. Build steps and the final
container run with external networking disabled.

The script assembles a clean repository with a Dockerfile under `apps/web`,
a sibling package and a loopback npm registry. The client config and the
registry's expected value are separate synthetic inputs outside the build
context. Only this test registry needs the second mount.

1. Without the required npmrc mount the install must fail.
2. With a wrong token the registry must return 401.
3. With the right token the final app prints `private synthetic package`.
   The scanner checks the successful build log, image configuration and
   regular files in every exported layer for the literal token.

Each build uses `--no-cache` so a previous install cannot hide a rejected
credential. The script removes its temporary files and tagged image.
It does not purge Docker caches or inspect transformed secrets, remote
logs or a hosted builder. Use only the synthetic inputs supplied here.

See [the private package guide](https://getfloo.com/docs/guides/build-with-private-npm-packages-without-baking-keys).
