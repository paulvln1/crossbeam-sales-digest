"""Tests for the digest page. No test opens the page or calls Gmail."""
import copy
import json
import runpy
import shutil
import tempfile
from pathlib import Path

from helpers import ROOT, check

# runpy leaves no cache file in the skill folder, so none ends up in the zip.
page = runpy.run_path(str(ROOT / ".claude/skills/digest/build_page.py"))
build_data, build_html, PageError = page["build_data"], page["build_html"], page["PageError"]
RESULTS = ROOT / "output" / "2026-11-16"
WORDS = json.loads((RESULTS / "digest_page.json").read_text(encoding="utf-8"))


def text_for(words, customer):
    return next(c for c in words["customers"] if c["id"] == customer)


def refused(change, expected):
    words = copy.deepcopy(WORDS)
    change(words)
    try:
        build_data(RESULTS, words)
    except PageError as error:
        return expected in str(error)
    return False


def set_draft(customer, **changes):
    return lambda words: text_for(words, customer)["draft"].update(changes)


data = build_data(RESULTS, WORDS)
by_id = {c["id"]: c for c in data["customers"]}
checks = {k: len(c["draft"]["checks"]) for k, c in by_id.items() if c["draft"]}
check("REAL 12 customers in the right order", [c["id"] for c in data["customers"]] == [
    "BIL-520", "BIL-506", "BIL-502", "BIL-513", "BIL-522", "BIL-501",
    "BIL-511", "BIL-515", "BIL-514", "BIL-525", "BIL-507", "BIL-518"])
check("REAL every customer has an action, 11 have a Gmail button",
      len(checks) == 11 and by_id["BIL-518"]["draft"] is None
      and by_id["BIL-518"]["team_message"]["team"] == "Support")
check("REAL Halcyon needs 2 checks; Corvid, Sable and Fenwick need 1; the others need 0",
      {k: n for k, n in checks.items() if n} == {"BIL-520": 2, "BIL-506": 1, "BIL-513": 1, "BIL-525": 1},
      checks)
check("REAL ARR and dates come from the results",
      (by_id["BIL-520"]["arr"], by_id["BIL-520"]["days_to_renewal"]) == (24000, 14))
check("REAL usage table has the 4 renewals",
      [u["name"] for u in data["usage"]] == ["Halcyon Travel", "Brightpath Learning Inc", "Juniper Row", "Corvid Outdoor LLC"])

check("unknown recipient -> refused", refused(set_draft("BIL-507", to="someone@else.example"), "not an allowed contact"))
check("another customer's contact -> refused",
      refused(set_draft("BIL-507", to="ilse.brouwer@halcyontravel.example"), "not an allowed contact"))
check("bounced address -> refused",
      refused(set_draft("BIL-513", to="dana.okafor@sableinsurance.example"), "not an allowed contact"))
check("no recipient -> refused", refused(set_draft("BIL-507", to=""), "not an allowed contact"))
for label, body in (("id", "See ACT-0021."), ("amount", "It costs $24,000."), ("ARR", "Your ARR is lower.")):
    check(f"internal {label} in an email -> refused",
          refused(set_draft("BIL-507", body=body), "internal information"))
check("placeholder in an email -> refused", refused(set_draft("BIL-507", body="Hi [name],"), "a placeholder"))
check("quote in a seat email -> refused", refused(set_draft("BIL-511", body="Here is your quote."), "price or a quote"))
check("empty email -> refused", refused(set_draft("BIL-507", body=" "), "subject and a body"))
check("missing customer -> refused", refused(lambda w: w["customers"].pop(), "do not match"))
check("customer listed twice -> refused",
      refused(lambda w: w["customers"].append(w["customers"][0]), "listed twice"))
check("no action -> refused",
      refused(lambda w: text_for(w, "BIL-518").pop("team_message"), "add a draft or a team message"))
check("missing usage note -> refused", refused(lambda w: w["usage_notes"].pop("BIL-520"), "usage note is missing"))
check("unknown language -> refused", refused(lambda w: w.update(lang="de"), "lang must be"))

words = copy.deepcopy(WORDS)
text_for(words, "BIL-520")["draft"]["checks"] = []
text_for(words, "BIL-520")["draft"]["extra_checks"] = ["One more check."]
kept = build_data(RESULTS, words)["customers"][0]["draft"]["checks"]
check("required checks cannot be removed, only added to", len(kept) == 3 and kept[-1] == "One more check.", kept)

words = copy.deepcopy(WORDS)
words["lang"] = "fr"
check("French checks", "devis" in build_data(RESULTS, words)["customers"][0]["draft"]["checks"][0])

words = copy.deepcopy(WORDS)
words["do_first"] = "</script><script>alert(1)</script>"
html = build_html(build_data(RESULTS, words))
check("text cannot add code to the page", "<script>alert(1)" not in html and "\\u003c/script>" in html)

with tempfile.TemporaryDirectory() as folder:
    for name in ("customers", "contacts", "handoffs"):
        shutil.copy(RESULTS / f"digest_{name}.csv", folder)
    path = Path(folder) / "digest_contacts.csv"
    path.write_text(path.read_text(encoding="utf-8").replace(
        "petra.lind@corvidoutdoor.example,active,ok", "petra.lind@corvidoutdoor.example,active,confirm_address"),
        encoding="utf-8")
    try:
        build_data(folder, WORDS)
        stopped = False
    except PageError as error:
        stopped = "Corvid Outdoor" in str(error) and "not an allowed contact" in str(error)
check("address to confirm -> refused", stopped)

# Links to confirm: none of this week's 12 customers has one, but next week's could.
required_checks = page["required_checks"]
row = {"billing_customer_id": "BIL-X", "account_link_status": "linked", "org_link_status": "linked",
       "is_shared_account": "0", "is_shared_org": "0"}
row.update({r: "0" for r in page["ORG_REASONS"] + [
    "reason_renewal", "reason_renewal_date", "reason_crm_values", "reason_no_org"]})
contact = {"use_status": "ok", "full_name": "Ana"}
lead = {"use_status": "lead_to_check", "full_name": "Ana"}


def link_checks(person=contact, **changes):
    found = required_checks({**row, **changes}, person, [], "en")
    return [k for k in ("account", "org_link") if page["CHECKS"]["en"][k] in found]


check("confirmed links -> no link check", link_checks() == [])
check("account link to confirm -> checked before an email",
      link_checks(account_link_status="provisional", org_link_status="provisional") == ["account"])
check("shared account -> checked before an email", link_checks(is_shared_account="1") == ["account"])
check("org link to confirm, renewal only -> no link check",
      link_checks(org_link_status="provisional", reason_renewal="1") == [])
check("org link to confirm, alert from org data -> checked before an email",
      all(link_checks(org_link_status="provisional", **{r: "1"}) == ["org_link"] for r in page["ORG_REASONS"]))
check("shared org, alert from org data -> checked before an email",
      link_checks(is_shared_org="1", reason_seats="1") == ["org_link"])
check("org link to confirm, lead -> checked before an email",
      link_checks(lead, org_link_status="provisional") == ["org_link"])

template = (ROOT / ".claude/skills/digest/page_template.html").read_text(encoding="utf-8")
check("the page calls only Gmail's create_draft, in one place",
      template.count("callTool(") == 1 and 'callTool("Gmail", "create_draft"' in template)
