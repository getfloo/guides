# Continue a browser task from a checkpoint

With Docker running, execute `bash browser-task-checkpoint/check.sh` from the repo root. The first build downloads the Playwright image and matching package. Then the replay runs with networking disabled. It opens local HTML, starts a fresh Chromium process, and verifies the saved output and next page. No remote page is visited. The container is removed; the local fixture image is cached for repeat runs.
