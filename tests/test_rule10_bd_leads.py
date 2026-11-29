"""Tests for rule 10. REAL = the case files as supplied. Others = edited copies."""
from helpers import build, check, find, load, rows


def leads(d, snapshot="2026-11-16"):
    return {r["org_id"]: r for r in rows(build(d, snapshot), "bd_leads")}


def edit(table, key, value, **changes):
    d = load()
    find(d, table, key, value).update(changes)
    return leads(d)


def vantor(**changes):
    return "ORG-1030" in edit("crossbeam_workspaces", "org_id", "ORG-1030", **changes)


real = leads(load())
v = real.get("ORG-1030", {})
check("REAL only Vantor is a lead", list(real) == ["ORG-1030"], list(real))
check("REAL Vantor numbers", (v.get("mau_first"), v.get("mau_middle"), v.get("mau_last"),
      v.get("partners_connected"), v.get("partners_with_overlaps")) == (4, 7, 9, 6, 5), v)
check("not verified -> left out", not vantor(verification_status="pending"))
check("dormant -> left out", not vantor(is_dormant=1))
check("dormant unknown -> left out", not vantor(is_dormant=None))
check("no recent usage -> left out", not vantor(active_users_2026_10=0))
check("latest month unknown -> left out", not vantor(active_users_2026_10=None))
check("public domain -> left out", not vantor(domain="gmail.com"))
check("internal domain -> left out", not vantor(domain="crossbeam.example"))
check("no domain -> left out", not vantor(domain=None))
check("domain already in billing (any status) -> left out", "ORG-1030" not in edit(
    "billing_subscriptions", "billing_customer_id", "BIL-525",
    billing_domain="https://www.Vantor.example/", status="canceled"))
check("website on a live CRM account -> left out", "ORG-1030" not in edit(
    "crm_accounts", "account_id", "ACC-008", website="https://www.vantor.example/en"))
check("website only on a deleted account -> still a lead", "ORG-1030" in edit(
    "crm_accounts", "account_id", "ACC-024", website="vantor.example"))
check("org id on a live CRM account -> left out", "ORG-1030" not in edit(
    "crm_accounts", "account_id", "ACC-008", product_org_id="ORG-1030"))
check("email domain on a live CRM contact -> left out", "ORG-1030" not in edit(
    "crm_contacts", "contact_id", "CON-0101", email="someone@vantor.example"))
