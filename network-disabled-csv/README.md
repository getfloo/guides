# Run a CSV check with no outbound network

With Docker installed, run `bash network-disabled-csv/check.sh` from the repo root. With the private local Docker network attached, the fixture can reach its own benign canary. With networking off, it cannot, while the calculation stays 7. Containers and the test network are removed; no external endpoint or hosted sandbox is used.
