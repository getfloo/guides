"""Local policy replay. Synthetic gateway sessions and a fake ticket API."""
import json
import sys
from wsgiref.util import setup_testing_defaults

# Test inputs only. The app never authenticates users from these dictionaries.
sessions = {'staff': ('ada', 'admin'), 'reader': ('lee', 'member'),
            'builder': ('pat', 'member')}
org_roles = {'pat': 'member', 'kim': 'viewer'}
ticket_accounts = {'7': 'A', '8': 'B'}
close_grants = {('ada', 'A')}
reports = {'east': 4250, 'west': 3000}
report_grants = {('lee', 'east')}
vendor_calls = []
fake_key = 'local-test-value'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def close_ticket(ticket, key):
    require(key == fake_key, 'missing upstream credential')
    vendor_calls.append(ticket)
    return {'state': 'closed', 'private_note': 'internal'}


def app(env, start_response):
    def reply(status, body=None):
        start_response(status, [('Content-Type', 'application/json'),
                                ('Cache-Control', 'private, no-store')])
        return [json.dumps(body or {}).encode()]

    user = env.get('HTTP_X_FLOO_USER_ID')
    role = env.get('HTTP_X_FLOO_USER_ROLE')
    if not user or role not in ('admin', 'member'):
        return reply('401 Unauthorized')
    action, _, resource = env['PATH_INFO'].removeprefix('/').partition('/')
    method = env['REQUEST_METHOD']
    if action == 'close' and method == 'POST':
        if role != 'admin' or (user, ticket_accounts.get(resource)) not in close_grants:
            return reply('403 Forbidden')
        result = close_ticket(resource, fake_key)
        return reply('200 OK', {'state': result['state']})
    if action in ('balances', 'download') and method == 'GET':
        if (user, resource) not in report_grants:
            return reply('403 Forbidden')
        return reply('200 OK', {'cents': reports[resource]})
    return reply('403 Forbidden')


def request(session, method, path, status, expected=None):
    env = {}
    setup_testing_defaults(env)
    env.update(REQUEST_METHOD=method, PATH_INFO=path)
    # The gateway is a stub. Only server-side session data reaches the app.
    if session in sessions:
        env['HTTP_X_FLOO_USER_ID'], env['HTTP_X_FLOO_USER_ROLE'] = sessions[session]
    response = []
    body = b''.join(app(env, lambda s, h: response.append((s, dict(h)))))
    code, headers = response[0]
    require(int(code[:3]) == status, (path, code))
    require(headers['Cache-Control'] == 'private, no-store', headers)
    require(json.loads(body) == (expected or {}), body)
    require(fake_key.encode() not in body and fake_key not in str(headers), 'key disclosed')


def tickets():
    request(None, 'POST', '/close/7', 401)
    # Exercise a direct request with an account grant but no admin role.
    close_grants.add(('lee', 'A'))
    request('reader', 'POST', '/close/7', 403)
    request('staff', 'POST', '/close/8', 403)
    request('staff', 'POST', '/close/7', 200, {'state': 'closed'})
    close_grants.remove(('ada', 'A'))
    request('staff', 'POST', '/close/7', 403)
    require(vendor_calls == ['7'], vendor_calls)
    print('One ticket closed. Four denied requests. Only the state returned.')


def finance():
    # Compare two independent rosters. No request to a deployment API.
    deployers = {user for user, role in org_roles.items() if role in ('member', 'admin')}
    readers = {user for user, report in report_grants}
    require(readers.isdisjoint(org_roles) and deployers == {'pat'}, 'unexpected builder')
    # A new org invitation would violate the app-only sharing policy.
    require(readers.intersection({**org_roles, 'lee': 'viewer'}) == {'lee'}, 'missed seat')
    for route in ('/balances/', '/download/'):
        request('reader', 'GET', route + 'east', 200, {'cents': 4250})
        request('reader', 'GET', route + 'west', 403)
        request('builder', 'GET', route + 'east', 403)
        request('staff', 'GET', route + 'east', 403)
    request('reader', 'POST', '/balances/east', 403)
    report_grants.clear()
    for route in ('/balances/east', '/download/east'):
        request('reader', 'GET', route, 403)
    print('East balance 4250 cents. No builder seat. Both routes denied after grant removal.')


if __name__ == '__main__':
    if sys.argv[1:] == ['tickets']:
        tickets()
    elif sys.argv[1:] == ['finance']:
        finance()
    else:
        raise SystemExit('Choose tickets or finance')
