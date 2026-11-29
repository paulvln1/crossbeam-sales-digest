"""Tests for rule 2. REAL = the case files as supplied. Others = edited copies."""
from datetime import date, timedelta

from helpers import SNAPSHOT, build, check, find, load, rows


def run(d):
    c = build(d)
    s = rows(c, 'link_subscription_to_org')
    return ({r['billing_customer_id']: r for r in s}, len(s), rows(c, 'list_other_orgs'))


acc = lambda d, i: find(d, 'crm_accounts', 'account_id', i)
bil = lambda d, i: find(d, 'billing_subscriptions', 'billing_customer_id', i)
org = lambda d, i: find(d, 'crossbeam_workspaces', 'org_id', i)

d = load()
o, n, x = run(d)
check('REAL 17 once', n == 17 and len(o) == 17)
check('REAL mapping', (o['BIL-504']['org_id'], o['BIL-505']['org_id'], o['BIL-510']['org_id'], o['BIL-525']['org_id'], o['BIL-503']['org_id']) == ('ORG-1041', 'ORG-1005', 'ORG-1010', None, 'ORG-1003') and sum((r['link_status'] == 'linked' for r in o.values())) == 13)
check('REAL other orgs', [(r['billing_customer_id'], r['other_org_id'], r['is_crm_org_id']) for r in x] == [('BIL-503', 'ORG-1031', 0), ('BIL-504', 'ORG-1004', 1)], x)
check('REAL Juniper zero usage keeps its org', o['BIL-522']['org_id'] == 'ORG-1022' and o['BIL-522']['link_status'] == 'linked')

d = load()
acc(d, 'ACC-001')['product_org_id'] = 'ORG-9999'
r = run(d)[0]['BIL-501']
check('unknown id -> domain', (r['org_id'], r['link_status'], r['crm_org_id']) == ('ORG-1001', 'provisional', 'ORG-9999'), r)

d = load()
acc(d, 'ACC-003')['product_org_id'] = 'ORG-1031'
r = run(d)[0]['BIL-503']
check('pending org -> verified org', (r['org_id'], r['link_status']) == ('ORG-1003', 'provisional'), r)

d = load()
org(d, 'ORG-1001')['is_dormant'] = 1
r = run(d)[0]['BIL-501']
check('verified dormant, no replacement -> kept + flagged', r['org_id'] == 'ORG-1001' and 'dormant' in (r['revops_check'] or ''), r)

d = load()
org(d, 'ORG-1001')['is_dormant'] = 1
d['crossbeam_workspaces'].append({**org(d, 'ORG-1001'), 'org_id': 'ORG-8001', 'is_dormant': 0})
r = run(d)[0]['BIL-501']
check('verified dormant, one replacement -> replaced provisionally', (r['org_id'], r['link_status']) == ('ORG-8001', 'provisional'), r)
d['crossbeam_workspaces'].append({**org(d, 'ORG-8001'), 'org_id': 'ORG-8002'})
r = run(d)[0]['BIL-501']
check('verified dormant, two replacements -> kept + flagged', r['org_id'] == 'ORG-1001' and r['candidate_count'] == 2 and ('Several' in r['revops_check']), r)

d = load()
d['crossbeam_workspaces'] = [w for w in d['crossbeam_workspaces'] if w['org_id'] != 'ORG-1041']
o, n, x = run(d)
r = o['BIL-504']
check('failed org, no replacement -> unknown, row kept', n == 17 and r['org_id'] is None and (r['link_status'] == 'unlinked'), r)

d = load()
d['crossbeam_workspaces'].append({**org(d, 'ORG-1010'), 'org_id': 'ORG-8010'})
r = run(d)[0]['BIL-510']
check('two candidates -> unlinked', r['org_id'] is None and r['revops_check'] == 'Several matching orgs', r)

d = load()
acc(d, 'ACC-025')['website'] = 'gmail.com'
bil(d, 'BIL-525')['billing_domain'] = 'gmail.com'
org(d, 'ORG-1032')['verification_status'] = 'verified'
o, n, x = run(d)
check('public domain ignored (link and other orgs)', o['BIL-525']['org_id'] is None and (not any((q['other_org_id'] == 'ORG-1032' for q in x))), o['BIL-525'])

d = load()
acc(d, 'ACC-025')['website'] = 'halvorsenfreight.example'
r = run(d)[0]['BIL-525']
check('org with a usable id elsewhere -> not reused', r['org_id'] is None, r)

d = load()
acc(d, 'ACC-001')['product_org_id'] = 'ORG-1030'
r = run(d)[0]['BIL-501']
check('usable org, other domain -> kept + flagged', r['org_id'] == 'ORG-1030' and 'differs' in (r['revops_check'] or ''), r)

d = load()
acc(d, 'ACC-002')['product_org_id'] = 'ORG-1001'
o, n, x = run(d)
check('two ids on one org -> flagged, no extra rows', n == 17 and o['BIL-501']['is_shared_org'] == o['BIL-502']['is_shared_org'] == 1)

d = load()
acc(d, 'ACC-025')['website'] = 'ostrava-robotics.example'
o, n, x = run(d)
check('two domain links on one org -> flagged', n == 17 and o['BIL-510']['org_id'] == o['BIL-525']['org_id'] == 'ORG-1010' and (o['BIL-510']['is_shared_org'] == o['BIL-525']['is_shared_org'] == 1), o['BIL-525'])

d = load()
d['crm_contacts'] = [c for c in d['crm_contacts'] if c['contact_id'] != 'CON-0502']
r = run(d)[0]['BIL-505']
check('no CRM account -> billing domain only', (r['account_id'], r['org_id'], r['link_method'], r['link_status']) == (None, 'ORG-1005', 'billing_domain', 'provisional'), r)

d = load()
bil(d, 'BIL-501')['crm_account_id'] = None
r = run(d)[0]['BIL-501']
check('provisional account + usable id -> provisional org', (r['org_id'], r['link_method'], r['link_status']) == ('ORG-1001', 'id', 'provisional'), r)
