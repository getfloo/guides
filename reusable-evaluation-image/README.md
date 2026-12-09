# Reuse an image without reusing task state

With Docker running, execute `bash reusable-evaluation-image/check.sh` from the repo root. Both local tasks use one pinned image. The second task does not see the first task's temporary marker and both outputs are checked. The test measures state isolation, not boot performance.
