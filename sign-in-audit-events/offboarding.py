"""Evaluate synthetic removal evidence. No API, membership changes or credentials."""
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta


@dataclass(frozen=True)
class Observations:
    org: str
    builder: str
    disabled_at: datetime
    synced_at: datetime
    checked_at: datetime
    enforcement: str = 'enforced'
    directory_issue: str | None = None
    role_after: str | None = None
    control_admin_present: bool = True
    old_session: str = 'denied'
    new_sign_in: str = 'denied'
    cli_read: str = 'denied'
    app_action: str = 'denied'
    control_read: str = 'allowed'


def verdict(observed):
    # These criteria are a team's acceptance policy, not an API response schema.
    if (observed.org, observed.builder) != ('office', 'builder-7'):
        return 'wrong subject'
    if observed.enforcement != 'enforced':
        return 'require enforcement'
    if observed.directory_issue or observed.synced_at <= observed.disabled_at:
        return 'check sync'
    if not observed.control_admin_present:
        return 'check control admin'
    if observed.role_after is not None:
        return 'still a member'
    if observed.checked_at <= observed.synced_at:
        return 'repeat checks after sync'
    if observed.control_read != 'allowed':
        return 'check availability'
    checks = (observed.old_session, observed.new_sign_in, observed.cli_read, observed.app_action)
    if any(result == 'allowed' for result in checks):
        return 'access remains'
    if not all(result == 'denied' for result in checks):
        return 'incomplete evidence'
    return 'checks passed'


def replay():
    start = datetime(2026, 3, 6, 15, 1, tzinfo=UTC)
    sample = Observations('office', 'builder-7', start, start + timedelta(minutes=4),
                          start + timedelta(minutes=6))
    cases = [
        (dict(org='other'), 'wrong subject'),
        (dict(builder='other'), 'wrong subject'),
        (dict(enforcement='optional'), 'require enforcement'),
        (dict(directory_issue='provider_unavailable'), 'check sync'),
        (dict(directory_issue='last_admin_kept'), 'check sync'),
        (dict(synced_at=start), 'check sync'),
        (dict(control_admin_present=False), 'check control admin'),
        (dict(role_after='member'), 'still a member'),
        (dict(role_after='viewer'), 'still a member'),
        (dict(checked_at=start), 'repeat checks after sync'),
        (dict(control_read='timeout'), 'check availability'),
        (dict(old_session='allowed'), 'access remains'),
        (dict(new_sign_in='allowed'), 'access remains'),
        (dict(cli_read='allowed'), 'access remains'),
        (dict(app_action='allowed'), 'access remains'),
        (dict(old_session='timeout'), 'incomplete evidence'),
        (dict(cli_read='unobserved'), 'incomplete evidence'),
        ({}, 'checks passed'),
    ]
    for changes, expected in cases:
        actual = verdict(replace(sample, **changes))
        if actual != expected:
            raise RuntimeError((changes, expected, actual))
    print('17 incomplete or failing cases held. Only the complete synthetic record passed.')


if __name__ == '__main__':
    replay()
