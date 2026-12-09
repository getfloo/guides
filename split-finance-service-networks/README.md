# Split finance service networks

With Docker and Bash installed, run `bash split-finance-service-networks/check.sh` from the repo root. A local detailed-route probe succeeds from the private network and fails from the summary network; the summary itself stays readable. Uses local synthetic data only; no hosted service is contacted.
