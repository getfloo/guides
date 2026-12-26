# Check a container's listening port from another container

With Docker running, run from the repo root:

```bash
bash container-port/check.sh
```

Expected: the hard-coded port and loopback bind are unreachable; binding to all
interfaces on the injected port returns HTTP 200. The script creates an internal
Docker network, publishes no host ports, and removes its containers, network, and
tagged image on exit. It does not deploy to Floo.

## Which ARM64 library did the process load?

Run from the repository root with Docker and a Linux ARM64 runtime or emulation.

```bash
bash container-port/arm64.sh
```

Docker may pull the pinned Python build image. The container runs without
network access. It compiles two copies of a synthetic ARM64-only library
with the same name. Both match the process architecture. Changing the
loader search order selects the stale copy and gives 63 instead of 42.
The command fails unless the check rejects that copy and accepts the
intended file. The process checks its own ELF header and the file listed
in its Linux memory map.

This local test does not identify physical hardware or run a hosted service.
Floo app services require Linux amd64. Use an ARM runtime if the vendor
does not supply an amd64 build.
