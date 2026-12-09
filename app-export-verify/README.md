# Verify a portable app archive

With Docker, Bash, tar, and shasum, run `bash app-export-verify/check.sh`. It builds the code restored from a synthetic archive and compares ordered PostgreSQL row checksums between source and target. Containers, the built fixture image, and temporary files are removed. No provider accounts are used.
