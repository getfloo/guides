# Check admin screen and write permissions together

Run `python3 admin-route-and-api/check.py` from the repo root. An admin passes both checks. A member and unknown caller cannot view the admin screen or write. The fixture models app decisions and uses no identity provider.

## Private panel over an existing API

Run from the repository root with Python 3.10+.

```bash
python3 -B admin-route-and-api/panel.py tickets
```

A direct POST needs both the admin app role and the ticket's account grant. A member with that grant, an unknown user, an admin for another account and an admin after removal cannot reach the vendor. The single successful call returns only the state.

## Finance dashboard for app users

```bash
python3 -B admin-route-and-api/panel.py finance
```

Lee can read and download the East balance of 4,250 cents. The West balance and writes stay private. Neither the builder nor the app admin has a report grant. When Lee loses the grant both East routes deny the existing session.

Both checks call a WSGI app in memory. Identity headers, org membership, balances and the upstream API are synthetic. The example tests application policy. It does not authenticate requests, call a deploy API or establish a private network path. A real app must receive verified identity from [App sign-in](https://getfloo.com/docs/guides/app-auth). Check the [org roster](https://getfloo.com/docs/guides/team-access) independently.
