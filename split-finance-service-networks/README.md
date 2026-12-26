# Split finance service networks

With Docker and Bash installed, run `bash split-finance-service-networks/check.sh` from the repo root. A local detailed-route probe succeeds from the private network and fails from the summary network; the summary itself stays readable. Uses local synthetic data only; no hosted service is contacted.

## Can a hosted app read private Postgres without moving the app?

Run from the repository root with Python 3.11+, Git and the [Floo CLI](https://getfloo.com/docs/guides/install). Tested with CLI 2026.12.25.

```bash
python3 -B split-finance-service-networks/preflight.py
```

The script copies [sample.toml](sample.toml) into a temporary Git repository with two parsing fixtures. It runs `floo deploy --preflight --env prod --json` with an empty CLI configuration and a loopback API address. The expected plan says `NOT_AUTHENTICATED`. No credentials are read from your Floo configuration. Nothing is built or deployed.

The CLI reports public ingress for the web service and internal ingress for the ledger API. A separate sample policy checks those values, App sign-in, the key reference and the Postgres forward. It rejects four changed inputs. The sample reads no database password and makes no network connection to Postgres.

[Private connectivity](https://getfloo.com/docs/guides/tailscale) does not move a hosted app into your VPC. For customer-cloud placement, review the [Enterprise pilot](https://getfloo.com/self-hosted). Neither local check runs an installation or verifies its network.
