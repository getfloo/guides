# Check callback URLs for an app custom domain

Run `python3 custom-domain-callback/check.py` from the repository root. It checks exact HTTPS callback destinations for two synthetic environments and rejects an unregistered origin. No identity-provider requests, credentials, or DNS changes.

## Can a user start sign-in before a preview update and finish afterward?

Run `python3 -B custom-domain-callback/preview.py` from the repository root
with Python 3.11+. Three simulated revisions open independent connections
to a temporary SQLite database. Each uses the same exact redirect URI.

Expect three passing tests. The next revision can consume a pending state
once. A different browser, provider, callback or preview lifetime cannot.
Expired state fails. Two deliveries racing on separate connections yield
one accepted result.

The app owns this example. The five-minute lifetime is a test choice.
Real handlers need a shared store and a trusted browser session. Configure
your OAuth library to bind each transaction to its provider and redirect
URI and retain PKCE verification material across revisions. Use a separate
test client. Never expose real credentials to untrusted preview code.

No browser, identity provider, token exchange or hosted preview runs here.
See [preview callbacks](https://getfloo.com/docs/guides/check-custom-domain-sign-in-callbacks#can-i-register-one-callback-across-preview-builds).
