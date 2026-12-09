# Check a container's listening port from another container

With Docker running, run from the repo root:

```bash
bash container-port/check.sh
```

Expected: the hard-coded port and loopback bind are unreachable; binding to all
interfaces on the injected port returns HTTP 200. The script creates an internal
Docker network, publishes no host ports, and removes its containers, network, and
tagged image on exit. It does not deploy to Floo.
