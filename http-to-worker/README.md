# Send an HTTP job to a separate worker

Run `python3 http-to-worker/check.py` from the repo root. The loopback-only HTTP service accepts a synthetic request, then a separate worker process writes the result. The HTTP service reads back 42. Local state is removed, and no hosted service is run.
