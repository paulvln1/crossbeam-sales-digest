"""Tests for rule 7. REAL = the case files as supplied. Others = edited copies."""
from datetime import date, timedelta

from helpers import SNAPSHOT, build, check, find, load, rows


def run(d, snap=SNAPSHOT):
    c = build(d, snap)
    return (rows(c, 'customer_overview'), rows(c, 'weekly_priorities'), rows(c, 'renewal_usage'))


part = lambda p, n: [r['billing_customer_id'] for r in sorted((x for x in p if x['priority_part'] == n), key=lambda x: x['priority_rank'])]
one = lambda p, b: next((r for r in p if r['billing_customer_id'] == b))
day = lambda n: (date(2026, 11, 16) + timedelta(n)).isoformat()
def setd(d, bid, acc, b, c):
    find(d, 'billing_subscriptions', 'billing_customer_id', bid)['current_period_end'] = day(b)
    find(d, 'crm_accounts', 'account_id', acc)['renewal_date'] = day(c)
o, p, u = run(load())
check('REAL 17 unique rows in both tables', len(o) == len(p) == 17 == len({r['billing_customer_id'] for r in o}) == len({r['billing_customer_id'] for r in p}))
check('REAL ARR 492100', sum((r['arr_usd'] for r in o)) == 492100)
P1 = ['BIL-520', 'BIL-506', 'BIL-502', 'BIL-513', 'BIL-522']
P2 = ['BIL-501', 'BIL-511', 'BIL-515', 'BIL-514', 'BIL-525', 'BIL-507', 'BIL-518']
check('REAL part 1 order: Halcyon, Corvid, Brightpath, Sable, Juniper', part(p, 1) == P1, part(p, 1))
check('REAL part 2 order: Halvorsen, Kestrel, Gantry, Arbor, Fenwick, Outdoor, Pinecrest', part(p, 2) == P2, part(p, 2))
check('REAL only Halcyon has conflicting CRM values', [r['billing_customer_id'] for r in o if r['crm_values_check'] == 'differ'] == ['BIL-520'])
check('REAL only Fenwick has unknown data, listed in part 2', [r['billing_customer_id'] for r in p if r['has_unknown_data']] == ['BIL-525'] and one(p, 'BIL-525')['priority_part'] == 2)
check('REAL usage details = 4 renewals, incl. Outdoor (part 2)', [r['billing_customer_id'] for r in u] == ['BIL-520', 'BIL-502', 'BIL-522', 'BIL-507'])
b = one(u, 'BIL-502')
check('REAL Brightpath usage', (b['accepted_people'], b['people_never_logged_in'], b['active_people_30d'], b['active_people_90d'], b['days_since_login'], b['mau_first'], b['mau_middle'], b['mau_last']) == (28, 6, 4, 8, 15, 11, 7, 4), b)
_, p2, u2 = run(load(), '2026-11-23')
check('SNAPSHOT 23 Nov: Brightpath (27 d) before Corvid; Quillon, Tessel in part 2', part(p2, 1) == ['BIL-520', 'BIL-502', 'BIL-506', 'BIL-513', 'BIL-522'] and part(p2, 2) == ['BIL-503', 'BIL-501', 'BIL-511', 'BIL-505', 'BIL-515', 'BIL-514', 'BIL-525', 'BIL-507', 'BIL-518'] and (len(u2) == 6), (part(p2, 1), part(p2, 2)))
for n, pos in ((30, True), (31, False)):
    d = load()
    setd(d, 'BIL-502', 'ACC-002', n, n)
    p = run(d)[1]
    check(f'Brightpath at {n} days: {('before' if pos else 'after')} Corvid', (part(p, 1).index('BIL-502') < part(p, 1).index('BIL-506')) == pos, part(p, 1))

d = load()
setd(d, 'BIL-507', 'ACC-007', 20, 20)
p = run(d)[1]
check('healthy renewal at 20 days: first in part 2, not part 1', part(p, 2)[0] == 'BIL-507' and 'BIL-507' not in part(p, 1), part(p, 2))

d = load()
setd(d, 'BIL-511', 'ACC-011', 200, 10)
p, u = run(d)[1:]
r = one(p, 'BIL-511')
check('date conflict, CRM at 10 days: first, shown date unchanged, usage shown', part(p, 1)[0] == 'BIL-511' and r['ranking_days'] == 10 and (r['days_to_renewal'] == 200) and (one(u, 'BIL-511')['date_to_confirm'] == 1), r)

d = load()
setd(d, 'BIL-511', 'ACC-011', -5, -5)
p = run(d)[1]
check('overdue active subscription: first in part 1', part(p, 1)[0] == 'BIL-511')

d = load()
setd(d, 'BIL-511', 'ACC-011', 60, -20)
p = run(d)[1]
check('old CRM date does not make it urgent', one(p, 'BIL-511')['ranking_days'] == 60 and one(p, 'BIL-511')['is_urgent_renewal'] == 0, one(p, 'BIL-511'))

d = load()
find(d, 'crm_accounts', 'account_id', 'ACC-003')['seats_purchased'] = 99
p = run(d)[1]
check('CRM value conflict, no renewal -> part 2', one(p, 'BIL-503')['priority_part'] == 2)

d = load()
find(d, 'crm_accounts', 'account_id', 'ACC-003')['arr_usd'] = None
o, p, _ = run(d)
check('missing CRM value -> unknown, no false conflict, flagged', one(o, 'BIL-503')['crm_values_check'] == 'unknown' and one(p, 'BIL-503')['priority_part'] == 0 and (one(p, 'BIL-503')['has_unknown_data'] == 1))

d = load()
[c.update(left_company=1) for c in d['crm_contacts'] if c['account_id'] == 'ACC-015']
p = run(d)[1]
check('0 active contact -> part 1', one(p, 'BIL-515')['priority_part'] == 1)

d = load()
find(d, 'crossbeam_users', 'user_id', 'U-0001')['org_id'] = find(d, 'crossbeam_users', 'user_id', 'U-0001')['org_id']
find(d, 'crm_accounts', 'account_id', 'ACC-007')['product_org_id'] = None
[w.update(verification_status='pending') for w in d['crossbeam_workspaces'] if w['org_id'] == 'ORG-1007']
o, p, u = run(d)
check('renewal without org: usage unknown (not 0), still listed', one(u, 'BIL-507')['accepted_people'] is None and one(u, 'BIL-507')['people_never_logged_in'] is None and (one(p, 'BIL-507')['priority_part'] == 2) and (one(p, 'BIL-507')['has_unknown_data'] == 1), one(u, 'BIL-507'))

d = load()
find(d, 'billing_subscriptions', 'billing_customer_id', 'BIL-502')['crm_account_id'] = 'ACC-001'
o, p, u = run(d)
check('shared account: 17 rows, no false CRM conflict', len(o) == len(p) == 17 and one(o, 'BIL-501')['crm_values_check'] == 'unknown' and (len({r['billing_customer_id'] for r in u}) == len(u)))

d = load()
find(d, 'billing_subscriptions', 'billing_customer_id', 'BIL-506')['mrr_usd'] = find(d, 'billing_subscriptions', 'billing_customer_id', 'BIL-502')['mrr_usd']
p = run(d)[1]
check('same ARR: same order every time (id order)', part(p, 1).index('BIL-502') < part(p, 1).index('BIL-506') and all((part(run(d)[1], 1) == part(p, 1) for _ in range(3))), part(p, 1))
