# Separate a startup task from request readiness

Run `python3 startup-job/check.py` from the repo root. A loopback probe shows the legacy readiness path returning 503 while the independent web path is 200; the dependent report waits for the job, then returns 200. No Floo deploy is made.
