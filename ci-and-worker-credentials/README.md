# Which credential does a CI job or worker use?

Run from the repo root with Python 3.11+ and the [Floo CLI](https://getfloo.com/docs/guides/install) on your path. Tested on macOS with [CLI v2026.12.25](https://github.com/getfloo/floo-cli/releases/tag/v2026.12.25). No sign-in, GitHub workflow or container required.

```bash
python3 -B ci-and-worker-credentials/check.py Identity
python3 -B ci-and-worker-credentials/check.py Rotation
```

The script runs the installed CLI with a temporary home and config, synthetic values and a loopback API. It checks the requests made by the client. The server simulates permissions, service lookup and restart results. No identity issuer, payout provider or live app participates.

## CI identity

Three checks for [deploying from CI](https://getfloo.com/docs/guides/environments).

- GitHub job and OIDC environment variables alone leave `floo auth whoami` signed out. The fixture receives no exchange request.
- Login with a supplied key calls `whoami` and stores the key. A second CLI process uses it.
- When the fixture denies restart preflight for insufficient scope, the CLI sends no write. Successful login alone cannot establish deployment authority.

## Worker rotation

Four checks for [rotating a worker secret](https://getfloo.com/docs/guides/environment-variables).

- A dev preflight conflict stops the command before the secret write.
- A conflict after the save reports the completed write. The retry requests a restart of `payouts` alone. No second secret write or storefront restart is requested.
- A prod save targets the worker without requesting a restart.
- A prod save with `--restart` fails before the command calls the API.

The tests observe client requests. They cannot verify which hosted processes restarted or whether a provider accepted a new credential.
