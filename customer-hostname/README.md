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

## Can I verify TLS while the old host still serves traffic?

Run `python3 -B customer-hostname/cutover.py` from the repository root on
macOS or Linux with Python 3.11+ and OpenSSL 3+ on PATH.

Expect three passing tests. A synthetic domain response reports an active
certificate while traffic is pending. A local TLS handshake sends the
customer hostname as SNI and checks that hostname against the certificate.
Another hostname and an unrelated trust anchor both fail. Only an active,
verified domain moves on to application checks in the simulated handoff.

The fixture creates temporary self-signed certificates, trusts one inside
the test client and removes the files on exit. A socket pair replaces the
network. No system trust settings, DNS records or hosted certificates change.
A successful handshake proves neither application routing nor sign-in.

See [certificate checks before cutover](https://getfloo.com/docs/guides/custom-domains#can-i-issue-the-certificate-before-switching-traffic).
