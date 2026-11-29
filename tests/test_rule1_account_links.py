"""Tests for rule 1. REAL = the case files as supplied. Others = edited copies."""
from datetime import date, timedelta

from helpers import SNAPSHOT, build, check, find, load, rows


def run(d):
    s = rows(build(d), 'link_subscription_to_account')
    return ({r['billing_customer_id']: r for r in s}, len(s))


d = load()
out, n = run(d)
active = [b for b in d['billing_subscriptions'] if b['status'] == 'active']
check('each active subscription exactly once', n == len(active) and set(out) == {b['billing_customer_id'] for b in active}, n)
arr = round(sum((float(b['mrr_usd']) * 12 for b in active if b['billing_customer_id'] in out)))
check('ARR kept', arr == 492100, arr)
bil = lambda d, i: find(d, 'billing_subscriptions', 'billing_customer_id', i)
acc = lambda d, i: find(d, 'crm_accounts', 'account_id', i)

d = load()
bil(d, 'BIL-506')['crm_account_id'] = None
r = run(d)[0]['BIL-506']
check('empty id -> website, duplicate prospect ignored', (r['account_id'], r['link_method']) == ('ACC-006', 'website_domain'), r)

d = load()
bil(d, 'BIL-510')['crm_account_id'] = 'ACC-999'
r = run(d)[0]['BIL-510']
check('unknown id -> fallback (messy website)', (r['account_id'], r['link_status']) == ('ACC-010', 'provisional'), r)

d = load()
bil(d, 'BIL-506')['crm_account_id'] = 'ACC-008'
r = run(d)[0]['BIL-506']
check('id to Prospect -> conflict, no fallback', r['account_id'] is None and 'non-Customer' in r['revops_check'], r)

d = load()
bil(d, 'BIL-518')['crm_account_id'] = 'ACC-024'
r = run(d)[0]['BIL-518']
check('id to deleted -> conflict, no fallback', r['account_id'] is None and 'deleted' in r['revops_check'], r)

d = load()
d['crm_accounts'].append({**acc(d, 'ACC-005'), 'account_id': 'ACC-905', 'website': 'tessel.example'})
r = run(d)[0]['BIL-505']
check('two candidates -> unlinked', r['account_id'] is None and r['candidate_count'] == 2, r)

d = load()
d['crm_contacts'] = [c for c in d['crm_contacts'] if c['contact_id'] != 'CON-0502']
r = run(d)[0]['BIL-505']
check('no candidate -> kept, unlinked', r['link_status'] == 'unlinked' and r['revops_check'] == 'No matching account', r)

d = load()
bil(d, 'BIL-505')['billing_domain'] = 'gmail.com'
find(d, 'crm_contacts', 'contact_id', 'CON-0502')['email'] = 'ama@gmail.com'
r = run(d)[0]['BIL-505']
check('public domain -> unlinked', r['account_id'] is None, r)

d = load()
bil(d, 'BIL-505')['billing_domain'] = 'corvidretail.example'
r = run(d)[0]['BIL-505']
check('account already linked by id -> not reused', r['account_id'] is None, r)

d = load()
bil(d, 'BIL-502')['crm_account_id'] = 'ACC-001'
o, n = run(d)
check('shared account flagged, no fan-out', n == 17 and o['BIL-501']['is_shared_account'] == 1 and (o['BIL-502']['is_shared_account'] == 1) and (o['BIL-502']['revops_check'] == 'Billing and CRM domains differ'), n)

d = load()
d['billing_subscriptions'].append({**bil(d, 'BIL-505'), 'billing_customer_id': 'BIL-905'})
o, n = run(d)
check('two fallback links on same account flagged', n == 18 and o['BIL-505']['is_shared_account'] == 1 == o['BIL-905']['is_shared_account'], n)
