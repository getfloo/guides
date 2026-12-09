# Debug a preserved API path prefix

Run `python3 api-prefix/check.py` from the repo root. The local gateway forwards both API paths unchanged. Routes mounted at the service root return 404; mounting at /api returns 200. Local listeners close at exit. No hosted routing is tested.
