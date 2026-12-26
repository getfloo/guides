# Which logs keep an identifier?

Run `python3 -B request-log-boundaries/check.py` from the repo root with Python 3.11+. Three temporary loopback listeners run a proxy, a WSGI app and a log receiver. No credentials or data files are needed. Use synthetic inputs only.

Check the five tests against the [request logging guide](https://getfloo.com/docs/guides/test-request-logs-with-synthetic-data).

- The middleware builds an event from an operation name and a status before writing a file and posting to the receiver. The file and receiver must each have exactly the expected rows for success, denial and a handled failure.
- An unsafe URL leaves a path in proxy history and a query in the server access log. A request denied at the proxy never reaches the app.
- Removing a forwarded row or adding a field must fail validation.

This local proxy models one logging boundary. It cannot establish what a host or tracing service stores. The example handles one synchronous lookup error. Test uncaught exceptions, streaming handlers and delivery failures in your own stack.
