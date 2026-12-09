# Restore a queue without changing pending job IDs

With Docker running, run `bash heroku-pending-jobs/check.sh` from the repo root. A local Postgres dump restores one completed and one pending job. The pending ID completes at the destination while the source queue and prior result stay unchanged. No Heroku or Floo services are contacted.
