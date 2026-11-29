"""Tests for rule 4. REAL = the case files as supplied. Others = edited copies."""
from datetime import date, timedelta

from helpers import SNAPSHOT, build, check, find, load, rows


def run(d, snap=SNAPSHOT):
    s = rows(build(d, snap), 'renewal_dates')
    return ({r['billing_customer_id']: r for r in s}, len(s))


def arr(d, ids):
    return round(sum((float(b['mrr_usd']) * 12 for b in d['billing_subscriptions'] if b['billing_customer_id'] in ids)))

d = load()
s, n = run(d)
W = lambda s: {k for k, r in s.items() if r['renewal_status'] == 'in_window'}
check('REAL 17 subscriptions once, all dates match, nothing for RevOps', n == 17 == len(s) and all((r['date_check'] == 'match' and r['revops_check'] is None and (not r['date_to_confirm']) and (not r['is_provisional_date']) for r in s.values())))
check('REAL window 16 Nov: 4 customers, 76500, days', {k: s[k]['days_to_renewal'] for k in W(s)} == {'BIL-520': 14, 'BIL-502': 34, 'BIL-522': 50, 'BIL-507': 76} and arr(d, W(s)) == 76500, W(s))
check('REAL alerts = window', {k for k, r in s.items() if r['renewal_alert']} == W(s))
check('REAL entering soon = Quillon, Tessel (91 days)', {k: r['days_to_renewal'] for k, r in s.items() if r['enters_window_within_7_days']} == {'BIL-503': 91, 'BIL-505': 91})
s2, _ = run(d, '2026-11-23')
check('SNAPSHOT 23 Nov: 6 customers, 196500, Arbor entering soon', len(W(s2)) == 6 and arr(d, W(s2)) == 196500 and (s2['BIL-503']['days_to_renewal'] == 84) and ({k for k, r in s2.items() if r['enters_window_within_7_days']} == {'BIL-514'}), W(s2))
D0 = date(2026, 11, 16)
def one(bd, cd, bid='BIL-511', acc='ACC-011'):
    f = lambda x: None if x is None else (D0 + timedelta(x)).isoformat()
    d = load()
    find(d, 'billing_subscriptions', 'billing_customer_id', bid)['current_period_end'] = f(bd)
    find(d, 'crm_accounts', 'account_id', acc)['renewal_date'] = f(cd)
    a, n = run(d)
    assert n == 17
    return a[bid]
g = lambda r: (r['date_check'], r['renewal_status'], r['date_to_confirm'], r['renewal_alert'], r['enters_window_within_7_days'], r['is_provisional_date'])
for lab, b, c, e in [('day 0 is in', '0', '0', ('match', 'in_window', 0, 1, 0, 0)), ('day 90 is in', '90', '90', ('match', 'in_window', 0, 1, 0, 0)), ('day 91 outside, soon', '91', '91', ('match', 'outside', 0, 0, 1, 0)), ('day 97 outside, soon', '97', '97', ('match', 'outside', 0, 0, 1, 0)), ('day 98 outside, not soon', '98', '98', ('match', 'outside', 0, 0, 0, 0)), ('billing far, CRM in window -> confirm', '197', '29', ('differ', 'outside', 1, 1, 0, 0)), ('billing in window, CRM far -> confirm', '29', '197', ('differ', 'in_window', 1, 1, 0, 0)), ('both far, differ -> RevOps only', '197', '300', ('differ', 'outside', 0, 0, 0, 0)), ('billing far, CRM past -> RevOps only', '300', '-60', ('differ', 'outside', 0, 0, 0, 0)), ('past, same date -> overdue alert', '-1', '-1', ('match', 'overdue', 0, 1, 0, 0)), ('billing past, CRM in window -> overdue + confirm', '-1', '29', ('differ', 'overdue', 1, 1, 0, 0)), ('billing missing -> CRM provisional', 'N', '29', ('crm_only', 'in_window', 0, 1, 0, 1)), ('CRM missing -> billing used', '29', 'N', ('billing_only', 'in_window', 0, 1, 0, 0)), ('no date -> unknown, row kept', 'N', 'N', ('unknown', 'unknown', 0, 0, 0, 0))]:
    v = lambda x: None if x == 'N' else int(x)
    r = one(v(b), v(c))
    check(lab, g(r) == e, g(r))
    need = r['date_check'] in ('differ', 'crm_only', 'unknown') or r['renewal_status'] == 'overdue'
    check('   RevOps note as expected', (r['revops_check'] is not None) == need, r['revops_check'])

d = load()
d['crm_contacts'] = [c for c in d['crm_contacts'] if c['contact_id'] != 'CON-0502']
a, n = run(d)
check('no CRM account -> billing date still used', n == 17 and a['BIL-505']['account_id'] is None and (a['BIL-505']['date_check'] == 'billing_only') and (a['BIL-505']['days_to_renewal'] == 91), a['BIL-505'])

d = load()
find(d, 'billing_subscriptions', 'billing_customer_id', 'BIL-502')['crm_account_id'] = 'ACC-001'
a, n = run(d)
check('shared account -> flagged, no extra rows', n == 17 and a['BIL-502']['is_shared_account'] == 1 == a['BIL-501']['is_shared_account'], n)
