# Project sign-in outcomes to a review dashboard

Run `python3 sign-in-audit-events/check.py` from the repo root. The fixture keeps one synthetic accepted sign-in and two denied ones without copying cookies or passwords. It uses no identity service.

## Did a directory-managed builder lose access?

Run from the repository root with Python 3.11+.

```bash
python3 -B sign-in-audit-events/offboarding.py
```

The example assumes an existing Enterprise SAML connection and linked SCIM directory. It tests a team's acceptance criteria against 18 invented observations. It does not parse live responses or send requests. Only one record passes.

- Match the org and builder. Check enforcement, a successful sync after deactivation, the missing membership and a second admin.
- Check an old session, fresh sign-in and CLI read for the target org, plus a protected app operation. An explicit denial counts. A timeout is inconclusive. A control read must still work.
- A lower role, a stale snapshot or an unavailable directory leaves the test open.

Read [Team access](https://getfloo.com/docs/guides/team-access) for the actual checks. [App sign-in](https://getfloo.com/docs/guides/app-auth) has its own session and membership rules. This example does not establish a revocation deadline.
