"""Tests for rule 3. REAL = the case files as supplied. Others = edited copies."""
from datetime import date, timedelta

from helpers import SNAPSHOT, build, check, find, load, rows


def run(d):
    c = build(d)
    s = rows(c, 'seat_demand')
    u = rows(c, 'classify_users')
    return ({r['billing_customer_id']: r for r in s}, len(s), {r['user_id']: r for r in u}, len(u))


usr = lambda d, i: find(d, 'crossbeam_users', 'user_id', i)

d = load()
s, n, u, nu = run(d)
k = s['BIL-511']
check('REAL 17 subscriptions once', n == 17 == len(s))
check('REAL every user row kept once', nu == 268 == len(u))
check('REAL Kestrel 34 raw, 32 used, +7, 10 waiting, 11760', (k['seat_demand_raw'], k['excluded_internal'], k['excluded_automated'], k['seat_demand'], k['seat_gap'], k['people_waiting'], k['seat_gap_without_inactive'], k['extra_arr_estimate_usd']) == (34, 1, 1, 32, 7, 10, 4, 11760), k)
exp = {'BIL-501': 25, 'BIL-502': 28, 'BIL-503': 22, 'BIL-504': 12, 'BIL-505': 10, 'BIL-506': 34, 'BIL-507': 4, 'BIL-510': 7, 'BIL-511': 32, 'BIL-513': 16, 'BIL-514': 4, 'BIL-515': 11, 'BIL-518': 5, 'BIL-520': 18, 'BIL-521': 7, 'BIL-522': 5, 'BIL-525': None}
check('REAL demand for all 17', {a: r['seat_demand'] for a, r in s.items()} == exp, {a: r['seat_demand'] for a, r in s.items()})
check('REAL only Halvorsen and Kestrel over, Fenwick unknown', [a for a, r in s.items() if r['seat_status'] == 'over'] == ['BIL-501', 'BIL-511'] and s['BIL-525']['seat_status'] == 'unknown' and (s['BIL-525']['seat_gap'] is None))
check('REAL only U-0267 and U-0268 excluded, none to review', {i: r['user_class'] for i, r in u.items() if r['user_class'] != 'person'} == {'U-0267': 'internal', 'U-0268': 'automated'} and (not any((r['review_reason'] for r in u.values()))))
check('REAL Priya and Jess are people', u['U-0207']['user_class'] == u['U-0266']['user_class'] == 'person')
def one(email, name, days=5):
    d = load()
    x = usr(d, 'U-0161')
    x.update(email=email, full_name=name, login_days_30d=days)
    a, _, b, _ = run(d)
    return (a['BIL-511'], b['U-0161'])
r, x = one('api@kestrelpay.example', 'Teo Varga')
check('email sign only -> kept + flagged', r['seat_demand'] == 32 and x['review_reason'] == 'Only one technical sign' and (r['users_to_review'] == 1), x)
r, x = one('teo.varga@kestrelpay.example', 'Teo Bot')
check('name sign only -> kept + flagged', r['seat_demand'] == 32 and x['review_reason'] == 'Only one technical sign', x)
r, x = one('bot@kestrelpay.example', 'Teo Abbott')
check('"Abbott" is not "bot"', x['user_class'] == 'person', x)
r, x = one('API@KestrelPay.example ', 'Data-API')
check('case, spaces, hyphen handled -> excluded', r['seat_demand'] == 31 and x['user_class'] == 'automated', x)
r, x = one('teo.varga@kestrelpay.example', 'Teo Varga', 30)
check('daily person -> kept + flagged', r['seat_demand'] == 32 and x['review_reason'] == 'Logs in every day', x)

d = load()
usr(d, 'U-0181')['email'] = 'new.person@crossbeam.example'
r = run(d)[0]['BIL-511']
check('internal pending invite excluded, raw unchanged', (r['seat_demand_raw'], r['seat_demand'], r['people_waiting']) == (34, 31, 9), r)

d = load()
usr(d, 'U-0161')['status'] = 'deactivated'
r = run(d)[0]['BIL-511']
check('unknown status -> not counted + flagged', (r['seat_demand_raw'], r['unknown_status_rows']) == (33, 1), r)

d = load()
usr(d, 'U-0181')['email'] = usr(d, 'U-0161')['email']
r = run(d)[0]['BIL-511']
check('duplicate email -> flagged, not removed', (r['seat_demand'], r['duplicate_email_rows']) == (32, 1), r)

d = load()
d['crossbeam_users'] = [q for q in d['crossbeam_users'] if q['org_id'] != 'ORG-1015']
a, n, _, _ = run(d)
check('linked org without user rows -> unknown, row kept', n == 17 and a['BIL-515']['seat_status'] == 'unknown' and (a['BIL-515']['seat_demand'] is None), a['BIL-515'])

d = load()
find(d, 'crm_accounts', 'account_id', 'ACC-002')['product_org_id'] = 'ORG-1001'
a, n, _, _ = run(d)
check('shared org -> no gap, no estimate', n == 17 and all((a[b]['seat_status'] == 'check_shared_org' and a[b]['seat_gap'] is None and (a[b]['extra_arr_estimate_usd'] is None) for b in ('BIL-501', 'BIL-502'))))

d = load()
usr(d, 'U-0178')['login_days_90d'] = None
r = run(d)[0]['BIL-511']
check('missing login count -> not inactive', r['inactive_90d'] == 2, r['inactive_90d'])

d = load()
b = find(d, 'billing_subscriptions', 'billing_customer_id', 'BIL-511')
b['seats'] = 32
r = run(d)[0]['BIL-511']
check('demand = seats -> within', (r['seat_status'], r['seat_gap'], r['extra_arr_estimate_usd']) == ('within', 0, None), r)
