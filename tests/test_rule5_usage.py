"""Tests for rule 5. REAL = the case files as supplied. Others = edited copies."""
from datetime import date, timedelta

from helpers import SNAPSHOT, build, check, find, load, rows


def run(d, snap=SNAPSHOT):
    s = rows(build(d, snap), 'usage_signals')
    return ({r['billing_customer_id']: r for r in s}, len(s))


org = lambda d, o: find(d, 'crossbeam_workspaces', 'org_id', o)
al = lambda r: (r['never_started_alert'], r['declining_alert'], r['stopped_alert'])

d = load()
s, n = run(d)
check('REAL 17 once', n == 17 == len(s))
check('REAL only 3 customers with alerts', {k: al(r) for k, r in s.items() if r['usage_status'] == 'alert'} == {'BIL-522': (1, 0, 0), 'BIL-502': (0, 1, 1), 'BIL-506': (0, 0, 1)})
check('REAL Fenwick unknown', al(s['BIL-525']) == (None, None, None) and s['BIL-525']['usage_status'] == 'unknown' and (s['BIL-525']['usage_check'] == 'No linked org') and (s['BIL-525']['accepted_people'] is None))
check('REAL other 13 no alert and no check', sum((r['usage_status'] == 'no_alert' for r in s.values())) == 13 and all((r['usage_check'] is None for k, r in s.items() if k != 'BIL-525')))
check('REAL counts', (s['BIL-502']['active_people_30d'], s['BIL-502']['accepted_people'], s['BIL-502']['mau_drop_percent'], s['BIL-502']['days_since_login'], s['BIL-506']['days_since_login'], s['BIL-511']['active_people_30d'], s['BIL-522']['org_age_days']) == (4, 28, 64, 15, 23, 19, 314))
def mau(o, a, b, c, bid):
    d = load()
    w = org(d, o)
    w['active_users_2026_08'], w['active_users_2026_09'], w['active_users_2026_10'] = (a, b, c)
    return run(d)[0][bid]
G = ('ORG-1015', 'BIL-515')
m = lambda a, b, c: mau(G[0], a, b, c, G[1])
check('10->5 (50%) alert', m(10, 8, 5)['declining_alert'] == 1)
check('100->51 (49%) none', m(100, 80, 51)['declining_alert'] == 0)
check('2->1 none (1 person)', m(2, 2, 1)['declining_alert'] == 0)
check('4->2 alert (2 people)', m(4, 3, 2)['declining_alert'] == 1)
check('start at 0: no drop, no divide error', m(0, 0, 3)['declining_alert'] == 0 and m(0, 0, 3)['mau_drop_percent'] is None)
r = m(10, 8, None)
check('missing month -> unknown, not 0', r['declining_alert'] is None and r['usage_status'] == 'unknown' and (r['usage_check'] == 'Missing monthly data'), r)
def stop(last, bid='BIL-515', o='ORG-1015'):
    d = load()
    for u in d['crossbeam_users']:
        if u['org_id'] == o and u['status'] == 'accepted':
            u['last_login_date'] = last
    return run(d)[0][bid]
check('13 days none', stop('2026-11-03')['stopped_alert'] == 0)
check('14 days alert', stop('2026-11-02')['stopped_alert'] == 1)
r = stop('2026-11-20')
check('login after snapshot -> unknown + check', r['stopped_alert'] is None and r['usage_check'] == 'Login after the snapshot date', r)
r = stop(None)
check('login days but no date -> started, stop unknown', al(r)[0] == 0 and al(r)[2] is None and (r['usage_check'] == 'Login days without a login date'), r)
def jun(created):
    d = load()
    org(d, 'ORG-1022')['created_at'] = created
    return run(d)[0]['BIL-522']
check('never started: 59 days none', jun('2026-09-18')['never_started_alert'] == 0, jun('2026-09-18'))
check('never started: 60 days alert', jun('2026-09-17')['never_started_alert'] == 1)
check('never started: creation date missing -> unknown', jun(None)['never_started_alert'] is None)
r = mau('ORG-1022', 2, 2, 2, 'BIL-522')
check('no login but MAU > 0 -> check, no never-started', r['never_started_alert'] == 0 and r['stopped_alert'] is None and (r['usage_check'] == 'Monthly active users but no user login'), r)

d = load()
[u.update(last_login_date='2026-10-01') for u in d['crossbeam_users'] if u['org_id'] == 'ORG-1011' and u['user_id'] not in ('U-0267', 'U-0268') and (u['status'] == 'accepted')]
r = run(d)[0]['BIL-511']
check('automated account cannot hide a stop', r['stopped_alert'] == 1, r)

d = load()
d['crossbeam_users'] = [u for u in d['crossbeam_users'] if u['org_id'] != 'ORG-1015']
a, n = run(d)
check('no user rows -> unknown, row kept', n == 17 and a['BIL-515']['stopped_alert'] is None and (a['BIL-515']['usage_status'] == 'unknown'))

d = load()
for w in d['crossbeam_workspaces']:
    w['active_users_2026_11'] = 1
check('month in progress ignored', {k: r['mau_last'] for k, r in run(d, '2026-11-23')[0].items()} == {k: r['mau_last'] for k, r in s.items()})
a = run(d, '2026-12-07')[0]['BIL-502']
check('new month used once complete (Sep-Nov)', (a['mau_first'], a['mau_middle'], a['mau_last']) == (7, 4, 1), a)

d = load()
for w in d['crossbeam_workspaces']:
    del w['active_users_2026_08']
a = run(d)[0]['BIL-502']
check('only 2 months -> decline unknown, stop alert kept', a['declining_alert'] is None and a['stopped_alert'] == 1 and (a['usage_status'] == 'alert'), a)
a, n = run(load(), '2026-11-23')
