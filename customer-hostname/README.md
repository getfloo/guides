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

## Must every terminal present a customer-issued certificate?

Run from the repo root with Python 3.11+ and OpenSSL 3+ on macOS or Linux.

```bash
python3 -B customer-hostname/terminals.py
```

Five tests use local socket pairs and temporary certificate authorities.
A missing certificate and a certificate from an unrelated authority
never reach HTTP. A trusted but unassigned terminal and a registered
terminal asking for another store both reach HTTP and get 403. Only the
registered terminal reading its own report gets 200. The example checks
the exact enrolled leaf certificate after TLS verification. It does not
handle renewal or revocation, or configure a hosted gateway.

## Did every client switch origins?

Run from the repo root with Python 3.11+.

```bash
python3 -B customer-hostname/traffic.py
```

Two loopback HTTP servers label their responses A and B. After a local
route change, three new connections see B while an existing connection
still sees A. Closing that connection forces B on the next request.
The last A timestamp varies. This test changes an in-memory destination.
It does not measure DNS caching or regional failover.
