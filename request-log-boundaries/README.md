# Which logs keep an identifier?

Run `python3 -B request-log-boundaries/check.py` from the repo root with Python 3.11+. Three temporary loopback listeners run a proxy, a WSGI app and a log receiver. No credentials or data files are needed. Use synthetic inputs only.

Check the five tests against the [request logging guide](https://getfloo.com/docs/guides/test-request-logs-with-synthetic-data).

- The middleware builds an event from an operation name and a status before writing a file and posting to the receiver. The file and receiver must each have exactly the expected rows for success, denial and a handled failure.
- An unsafe URL leaves a path in proxy history and a query in the server access log. A request denied at the proxy never reaches the app.
- Removing a forwarded row or adding a field must fail validation.

This local proxy models one logging boundary. It cannot establish what a host or tracing service stores. The example handles one synchronous lookup error. Test uncaught exceptions, streaming handlers and delivery failures in your own stack.

## Can I recover an interval after request history expires?

Run `python3 -B request-log-boundaries/archive.py` from the repo root with Python 3.11+. The five tests use synthetic request pages and a temporary directory. No calls go to Floo or a storage account.

- Replay a full interval after losing the receipt. Preserve identical rows, reuse the same snapshot for identical content and read back the file after clearing the source.
- Insert a late error ahead of a cursor. A second complete pass can see it. Compare versions of the interval without adding their counts together.
- Remove the cursor anchor. The partial pass publishes no file. Starting again cannot recover a row already lost.
- Detect a missing denial against an independent expected count, even if two exports agree. Reject a changed file against the saved digest.

This small example holds one interval in memory and assumes a single writer. The digest checks content against a trusted receipt. It cannot establish completeness, origin or tamper-proof retention. See [the request history contract](https://getfloo.com/docs/guides/logs).
