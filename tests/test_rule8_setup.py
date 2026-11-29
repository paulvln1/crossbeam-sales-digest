"""Tests for rule 8. REAL = the case files as supplied. Others = edited copies."""
from datetime import date, timedelta

from helpers import SNAPSHOT, build, check, find, load, rows


def run(d, snap=SNAPSHOT):
    c = build(d, snap)
    s = rows(c, 'setup_alerts')
    p = rows(c, 'weekly_priorities')
    return ({r['billing_customer_id']: r for r in s}, {r['billing_customer_id']: r for r in p}, len(s))


day = lambda n: (date(2026, 11, 16) - timedelta(n)).isoformat()
s, p, n = run(load())
al = {k: (r['no_data_source_alert'], r['no_org_alert']) for k, r in s.items()}
check('REAL 17 rows once', n == 17 == len(s))
check('REAL alerts = Gantry, Pinecrest (no source), Fenwick (no org)', {k: v for k, v in al.items() if s[k]['setup_status'] == 'alert'} == {'BIL-515': (1, 0), 'BIL-518': (1, 0), 'BIL-525': (None, 1)}, al)
check('REAL other 14: no alert, none unknown', sum((r['setup_status'] == 'no_alert' for r in s.values())) == 14)
check('REAL Brisk (26 days) and Juniper (0 partners): no setup alert', al['BIL-521'] == al['BIL-522'] == (0, 0) and s['BIL-521']['org_age_days'] == 26 and (s['BIL-522']['partners_connected'] == 0))
check('REAL Fenwick contract age 46', s['BIL-525']['contract_age_days'] == 46)
check('REAL part 1 unchanged, setup customers in part 2', {k for k, r in p.items() if r['priority_part'] == 1} == {'BIL-520', 'BIL-506', 'BIL-502', 'BIL-513', 'BIL-522'} and all((p[k]['priority_part'] == 2 for k in ('BIL-515', 'BIL-518', 'BIL-525'))))
def ws(**k):
    d = load()
    find(d, 'crossbeam_workspaces', 'org_id', 'ORG-1015').update(k)
    s, p, n = run(d)
    assert n == 17
    return (s['BIL-515'], p['BIL-515'])
check('org 59 days: no alert', ws(created_at=day(59))[0]['no_data_source_alert'] == 0)
check('org 60 days: alert', ws(created_at=day(60))[0]['no_data_source_alert'] == 1)
check('1 partner: alert', ws(partners_connected=1)[0]['no_data_source_alert'] == 1)
check('source connected: no alert', ws(data_source_connected=1)[0]['no_data_source_alert'] == 0)
r, q = ws(data_source_connected=None)
check('source unknown -> unknown + flagged, not 0', r['no_data_source_alert'] is None and r['setup_status'] == 'unknown' and (q['has_unknown_data'] == 1) and (q['priority_part'] == 0), r)
check('source unknown but 0 partners -> no alert', ws(data_source_connected=None, partners_connected=0)[0]['no_data_source_alert'] == 0)
check('partners unknown -> unknown', ws(partners_connected=None)[0]['no_data_source_alert'] is None)
def fen(x):
    d = load()
    find(d, 'crm_accounts', 'account_id', 'ACC-025')['contract_start'] = x
    s, p, n = run(d)
    assert n == 17
    return (s['BIL-525'], p['BIL-525'])
check('contract 29 days: no alert', fen(day(29))[0]['no_org_alert'] == 0)
check('contract 30 days: alert', fen(day(30))[0]['no_org_alert'] == 1)
check('contract not started: no alert', fen(day(-10))[0]['no_org_alert'] == 0)
r, q = fen(None)
check('contract date missing -> unknown + flagged', r['no_org_alert'] is None and r['setup_status'] == 'unknown' and (q['has_unknown_data'] == 1), r)

d = load()
find(d, 'billing_subscriptions', 'billing_customer_id', 'BIL-525')['crm_account_id'] = 'ACC-008'
s, p, n = run(d)
check('no account, no org -> unknown, row kept', n == 17 and s['BIL-525']['no_org_alert'] is None)

d = load()
find(d, 'billing_subscriptions', 'billing_customer_id', 'BIL-521')['crm_account_id'] = 'ACC-025'
s, p, n = run(d)
check('shared account -> contract date not used, 17 rows', n == 17 and s['BIL-525']['contract_start'] is None and (s['BIL-525']['no_org_alert'] in (None, 0)), s['BIL-525'])

d = load()
find(d, 'billing_subscriptions', 'billing_customer_id', 'BIL-515')['current_period_end'] = day(-60)
find(d, 'crm_accounts', 'account_id', 'ACC-015')['renewal_date'] = day(-60)
s, p, n = run(d)
check('setup problem + renewal, no other risk -> still part 2', p['BIL-515']['priority_part'] == 2 and p['BIL-515']['reason_renewal'] == 1, p['BIL-515'])
