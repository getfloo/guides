# Which customer owns this dashboard?

From the repository root, run `python3 customer-hostname/check.py`. The test uses an in-memory SQLite database. Two customers use the same hostname in succession, with the same simulated active TLS status. A retired customer's proof cannot activate the new dashboard. A revoked member loses access on the next read.

The optional status check reads JSON on stdin. For an app that declares the hostname with `service = "web"`, substitute the real app and host in both commands.

```bash
floo domains show reports.example.com --app my-app --json |
  python3 customer-hostname/check.py --status reports.example.com web
```

Exit 0 requires a successful CLI response for that exact host and service, verification and both statuses active. Missing or malformed input exits 1. Neither mode changes an app or DNS.

The app owns the customer assignment. In a real enrollment, require an authorized admin, generate a new unpredictable value for each assignment and check it from the server against a separate DNS TXT record. Tie it to the host, customer and expiry. The sample uses fixed tokens, a simulated clock and synthetic DNS observations. It does not issue certificates, resolve DNS, implement sign-in or invalidate cached responses.

See [Custom domains](https://getfloo.com/docs/guides/custom-domains#can-each-customer-use-their-own-hostname) for the two Floo DNS records and the traffic cutover.
