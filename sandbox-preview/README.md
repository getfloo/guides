# Sandbox preview listener

[Read the Floo guide](https://getfloo.com/docs/guides/sandbox-preview-502).

Run from a clone of this repository with Python 3:

```bash
python3 sandbox-preview/check.py
```

The wrong local port fails the probe and the listening port returns HTTP 204. This tests the listener, not a hosted HTTPS tunnel.
