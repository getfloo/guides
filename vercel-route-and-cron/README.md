# Move a server route and its nightly job together

Run `python3 vercel-route-and-cron/check.py` from the repo root with Python 3.11+. A synthetic Vercel cron declaration maps to a command with the same schedule. The task writes state that the local route's entry point reads. No linked provider, live HTTP, or scheduler is involved.
