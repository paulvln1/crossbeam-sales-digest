"""Tests for rule 6. REAL = the case files as supplied. Others = edited copies."""
from datetime import date, timedelta

from helpers import SNAPSHOT, build, check, find, load, rows


def run(d):
    c = build(d)
    cl = rows(c, 'classify_contacts')
    cv = rows(c, 'contact_coverage')
    return ({(r['billing_customer_id'], r['contact_id']): r for r in cl}, {r['billing_customer_id']: r for r in cv}, rows(c, 'contact_leads'), (len(cl), len(cv)))


con_ = lambda d, i: find(d, 'crm_contacts', 'contact_id', i)
L = lambda le, b: {x['lead_email'] for x in le if x['billing_customer_id'] == b}

d = load()
cl, cv, le, n = run(d)
check('REAL 17 subscriptions once; each contact row once', n == (len(cl), 17) and len(cv) == 17, n)
check('REAL below minimum = Sable 0, Arbor 1, Juniper 1', {k: r['active_people'] for k, r in cv.items() if r['coverage_status'] == 'below_minimum'} == {'BIL-513': 0, 'BIL-514': 1, 'BIL-522': 1} and all((r['active_people'] == 2 for k, r in cv.items() if k not in ('BIL-513', 'BIL-514', 'BIL-522'))))
a = [r for (b, _), r in cl.items() if b == 'BIL-514']
check('REAL Arbor: 1 person, both emails kept, RevOps', len(a) == 2 and len({r['email'] for r in a}) == 2 and (len({r['person_key'] for r in a}) == 1) and (cv['BIL-514']['confirmed_duplicate_rows'] == 2) and (cv['BIL-514']['contacts_revops_check'] == 1), a)
check('REAL only Victor has address to confirm, still active', [k for k, r in cl.items() if r['address_to_confirm']] == [('BIL-505', 'CON-0501')] and cl['BIL-505', 'CON-0501']['contact_status'] == 'active')
check('REAL Dana bounced, not active', cl['BIL-513', 'CON-1301']['contact_status'] == 'bounced')
check('REAL leads = Femi, Noor, Blake (Blake never logged in)', {(x['billing_customer_id'], x['lead_name'], x['login_status']) for x in le} == {('BIL-513', 'Femi Adeyemi', 'has_logged_in'), ('BIL-514', 'Noor Garza', 'has_logged_in'), ('BIL-522', 'Blake Ueda', 'never_logged_in')} and len(le) == 3, le)
check('REAL Carmen and Ian on another account; deleted account ignored', {k[1] for k, r in cl.items() if r['is_on_other_account']} == {'CON-0601', 'CON-0602'})
check('REAL RevOps checks = Tessel, Corvid, Sable, Arbor', {k for k, r in cv.items() if r['contacts_revops_check']} == {'BIL-505', 'BIL-506', 'BIL-513', 'BIL-514'}, {k for k, r in cv.items() if r['contacts_revops_check']})
ARB = 'BIL-514'

d = load()
find(d, 'crossbeam_users', 'user_id', 'U-0207')['full_name'] = 'Pavel Nair'
cl, cv, le, n = run(d)
check('product does not confirm -> 2 people + possible duplicate + RevOps', cv[ARB]['active_people'] == 2 and cv[ARB]['possible_duplicate_rows'] == 2 and (cv[ARB]['contacts_revops_check'] == 1), cv[ARB])

d = load()
d['crossbeam_users'].append({**find(d, 'crossbeam_users', 'user_id', 'U-0207'), 'user_id': 'U-9', 'email': 'priya.nair@arborcivic.example'})
cl, cv, le, n = run(d)
check('two product users with same name -> not merged', cv[ARB]['active_people'] == 2 and cv[ARB]['possible_duplicate_rows'] == 2, cv[ARB])

d = load()
con_(d, 'CON-1402')['last_name'] = 'Singh'
cv = run(d)[1]
check('different last name -> not merged', cv[ARB]['active_people'] == 2 and cv[ARB]['possible_duplicate_rows'] == 0, cv[ARB])

d = load()
con_(d, 'CON-1402')['left_company'] = 1
cl, cv, le, n = run(d)
check('same person marked left once -> no row active', cv[ARB]['active_people'] == 0 and all((r['contact_status'] == 'left' for k, r in cl.items() if k[0] == ARB)), cv[ARB])
check('   left person is not a lead', L(le, ARB) == {'noor.garza@arborcivic.example'}, le)

d = load()
d['activity'].append({**find(d, 'activity', 'activity_id', 'ACT-0015'), 'activity_id': 'X', 'account_id': 'ACC-014', 'contact_email': ' PNAIR@arborcivic.example'})
cl, cv, le, n = run(d)
check('one email bounces (case, spaces) -> other email still usable', cl[ARB, 'CON-1402']['contact_status'] == 'bounced' and cl[ARB, 'CON-1401']['contact_status'] == 'active' and (cv[ARB]['active_people'] == 1))

d = load()
x = dict(con_(d, 'CON-0102'))
x.update(contact_id='CON-9', email='MATS.ekdahl@halvorsenfreight.example ')
d['crm_contacts'].append(x)
cl, cv, le, n = run(d)
check('same email twice -> 1 person, both rows kept', cv['BIL-501']['active_people'] == 2 and cv['BIL-501']['contact_rows'] == 3 and (cv['BIL-501']['confirmed_duplicate_rows'] == 2), cv['BIL-501'])

d = load()
con_(d, 'CON-0801')['left_company'] = 1
cl, cv, le, n = run(d)
check('left on another CRM record -> not contacted', cl['BIL-506', 'CON-0601']['contact_status'] == 'left' and cv['BIL-506']['active_people'] == 1, cv['BIL-506'])

d = load()
con_(d, 'CON-0102')['left_company'] = 1
cl, cv, le, n = run(d)
check('left -> 1 contact; admin suggested; no double rows', cv['BIL-501']['active_people'] == 1 and L(le, 'BIL-501') == {'sasha.hale@halvorsenfreight.example'}, le)

d = load()
con_(d, 'CON-0102')['email'] = None
cl, cv, le, n = run(d)
check('no email -> unknown, not counted, RevOps', cl['BIL-501', 'CON-0102']['contact_status'] == 'unknown' and cv['BIL-501']['active_people'] == 1 and (cv['BIL-501']['contacts_revops_check'] == 1))

d = load()
con_(d, 'CON-0102')['left_company'] = None
cl, cv, le, n = run(d)
check('left status missing -> unknown, not counted', cl['BIL-501', 'CON-0102']['contact_status'] == 'unknown')

d = load()
d['crm_contacts'] = [c for c in d['crm_contacts'] if c['account_id'] != 'ACC-025']
cl, cv, le, n = run(d)
check('linked account, no contact -> 0, no org -> no lead', cv['BIL-525']['active_people'] == 0 and cv['BIL-525']['missing_people'] == 2 and (not L(le, 'BIL-525')), cv['BIL-525'])

d = load()
find(d, 'billing_subscriptions', 'billing_customer_id', 'BIL-513')['crm_account_id'] = 'ACC-008'
cl, cv, le, n = run(d)
r = cv['BIL-513']
check('no account -> unknown, row kept, RevOps', n[1] == 17 and r['active_people'] is None and (r['coverage_status'] == 'unknown') and (r['missing_people'] is None) and (r['contacts_revops_check'] == 1), r)

d = load()
d['activity'].append({**find(d, 'activity', 'activity_id', 'ACT-0015'), 'activity_id': 'X', 'contact_email': 'femi.adeyemi@sableinsurance.example'})
le = run(d)[2]
check('bounced admin is not a lead', not L(le, 'BIL-513'), le)

d = load()
find(d, 'crossbeam_users', 'user_id', next((u['user_id'] for u in d['crossbeam_users'] if u['full_name'] == 'Femi Adeyemi')))['full_name'] = 'Dana Okafor'
le = run(d)[2]
check('admin with a contact name -> flagged as maybe same person', [x['same_name_as_contact'] for x in le if x['billing_customer_id'] == 'BIL-513'] == [1], le)

d = load()
con_(d, 'CON-1301')['left_company'] = 1
find(d, 'crossbeam_users', 'user_id', next((u['user_id'] for u in d['crossbeam_users'] if u['full_name'] == 'Femi Adeyemi')))['full_name'] = 'Dana Okafor'
le = run(d)[2]
check('admin with name of someone who left -> not suggested', not L(le, 'BIL-513'), le)

d = load()
find(d, 'billing_subscriptions', 'billing_customer_id', 'BIL-502')['crm_account_id'] = 'ACC-001'
cl, cv, le, n = run(d)
check('shared account -> flagged, 17 rows, no false duplicate', n[1] == 17 and cv['BIL-501']['is_shared_account'] == 1 and (cv['BIL-501']['active_people'] == 2) and (cv['BIL-501']['confirmed_duplicate_rows'] == 0), cv['BIL-501'])

d = load()
find(d, 'billing_subscriptions', 'billing_customer_id', 'BIL-501')['billing_domain'] = None
cl, cv, le, n = run(d)
check('missing billing domain -> no false address alert', cv['BIL-501']['addresses_to_confirm'] == 0, cv['BIL-501'])
