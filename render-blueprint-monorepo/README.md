# Map a Render monorepo's web and worker starts

Install the Floo CLI and use Python 3.11+. From the repo root run `python3 render-blueprint-monorepo/check.py`. The CLI gets an empty local config, so preflight runs without a signed-in audit. The local web route responds and the worker emits its fixture output; there is no deploy.
