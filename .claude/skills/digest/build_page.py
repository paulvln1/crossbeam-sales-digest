"""Build the digest page with one action under each customer.

    .venv/bin/python .claude/skills/digest/build_page.py output/2026-11-16

Claude writes the words in digest_page.json. This script adds the numbers and
recipients from the digest CSV files, adds the required checks, and refuses
unsafe drafts. It does not create a draft: that only happens after a click.
"""
import csv
import json
import re
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent / "page_template.html"

CHECKS = {
    "en": {
        "account": "RevOps confirmed that this is the right CRM account for this customer.",
        "org_link": "RevOps confirmed that this is the right org for this customer.",
        "quote": "I checked the quote against billing.",
        "crm": "RevOps corrected the CRM values.",
        "date": "RevOps confirmed the renewal date.",
        "bd": "BD confirmed that its emails to this customer have stopped.",
        "org": "RevOps checked, and this customer has no org yet.",
        "lead": "I understand that {name} is only a lead, and I want to ask who the right contact is.",
    },
    "fr": {
        "account": "RevOps a confirmé que c'est le bon compte CRM pour ce client.",
        "org_link": "RevOps a confirmé que c'est le bon espace pour ce client.",
        "quote": "J'ai comparé le devis à la facturation.",
        "crm": "RevOps a corrigé les valeurs dans le CRM.",
        "date": "RevOps a confirmé la date de renouvellement.",
        "bd": "BD a confirmé l'arrêt de ses emails à ce client.",
        "org": "RevOps a vérifié : ce client n'a pas encore d'espace.",
        "lead": "Je sais que {name} est seulement une piste, et je veux demander qui est le bon contact.",
    },
}

# These reasons use org data, so a wrong org could make the email wrong.
ORG_REASONS = ["reason_never_started", "reason_declining", "reason_stopped",
               "reason_seats", "reason_no_data_source"]

# Never put these in an email to a customer.
INTERNAL = re.compile(r"\b(?:ACT|ORG|BIL|CON|ACC)-\d+|[$€£]\s?\d|\bARR\b|\bMAU\b|\bCRM values?\b", re.I)
PRICE = re.compile(r"\b(?:price|pricing|quote|discount|prix|tarif|devis|remise)\b", re.I)
PLACEHOLDER = re.compile(r"\[[^\]]*\]|\{[^}]*\}|<[^>]*>")

NUMBERS = [
    "accepted_people", "people_never_logged_in", "active_people_30d",
    "mau_first", "mau_middle", "mau_last", "last_login_date",
    "partners_connected", "partners_with_overlaps", "data_source_connected",
]


class PageError(Exception):
    """The page is not safe or complete enough to build."""


def read_csv(path):
    if not path.is_file():
        raise PageError(f"missing file: {path.name}")
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def required_checks(row, contact, handoffs, lang):
    """Checks that come from the data. Claude cannot remove them."""
    words, checks = CHECKS[lang], []
    # Contacts come from the CRM account. Leads come from the org.
    if row["account_link_status"] == "provisional" or row["is_shared_account"] == "1":
        checks.append(words["account"])
    if ((row["org_link_status"] == "provisional" or row["is_shared_org"] == "1")
            and (contact["use_status"] == "lead_to_check"
                 or any(row[reason] == "1" for reason in ORG_REASONS))):
        checks.append(words["org_link"])
    if row["reason_crm_values"] == "1":
        if row["reason_renewal"] == "1":
            checks.append(words["quote"])
        checks.append(words["crm"])
    if row["reason_renewal_date"] == "1":
        checks.append(words["date"])
    if any(h["billing_customer_id"] == row["billing_customer_id"]
           and h["issue"] == "outreach_to_customer" for h in handoffs):
        checks.append(words["bd"])
    if row["reason_no_org"] == "1":
        checks.append(words["org"])
    if contact["use_status"] == "lead_to_check":
        checks.append(words["lead"].format(name=contact["full_name"]))
    return checks


def check_draft(row, draft, contacts, handoffs, lang):
    name = row["billing_customer_name"]
    if not row["owner"]:
        raise PageError(f"{name}: no known owner, so RevOps must check the account first")
    email = draft.get("to")
    contact = next((c for c in contacts
                    if c["billing_customer_id"] == row["billing_customer_id"]
                    and c["email"] and c["email"] == email
                    and c["use_status"] in ("ok", "lead_to_check")), None)
    if contact is None:
        raise PageError(f"{name}: this recipient is not an allowed contact: {email}")
    subject = str(draft.get("subject") or "").strip()
    body = str(draft.get("body") or "").strip()
    if not subject or not body:
        raise PageError(f"{name}: the draft needs a subject and a body")
    text = f"{subject}\n{body}"
    for pattern, problem in ((INTERNAL, "internal information"), (PLACEHOLDER, "a placeholder")):
        found = pattern.search(text)
        if found:
            raise PageError(f"{name}: the draft contains {problem}: {found.group()}")
    if row["reason_seats"] == "1" and PRICE.search(text):
        raise PageError(f"{name}: a seat draft cannot mention a price or a quote")
    extra = draft.get("extra_checks", [])
    if not isinstance(extra, list) or not all(isinstance(c, str) and c.strip() for c in extra):
        raise PageError(f"{name}: extra_checks must be a list of texts")
    return {
        "to": contact["email"],
        "to_name": contact["full_name"],
        "subject": subject,
        "body": body,
        "checks": required_checks(row, contact, handoffs, lang) + extra,
    }


def build_data(folder, words):
    """Combine Claude's words with the numbers and contacts from the results."""
    folder = Path(folder)
    lang = words.get("lang")
    if lang not in CHECKS:
        raise PageError("lang must be en or fr")
    rows = read_csv(folder / "digest_customers.csv")
    contacts = read_csv(folder / "digest_contacts.csv")
    handoffs = read_csv(folder / "digest_handoffs.csv")

    owners = {r["owner"] for r in rows if r["owner"]}
    if len(owners) != 1:
        raise PageError("the results must be for one account owner: run run.py with --owner")
    shown = sorted((r for r in rows if r["priority_part"] in ("1", "2")),
                   key=lambda r: (int(r["priority_part"]), not r["owner"], int(r["priority_rank"])))
    texts = {}
    for text in words.get("customers", []):
        if text.get("id") in texts:
            raise PageError(f"customer listed twice: {text.get('id')}")
        texts[text.get("id")] = text
    expected = {r["billing_customer_id"] for r in shown}
    if set(texts) != expected:
        raise PageError("customers do not match parts 1 and 2. "
                        f"Missing: {sorted(expected - set(texts))}. "
                        f"Not expected: {sorted(str(i) for i in set(texts) - expected)}")

    customers, usage = [], []
    for row in shown:
        text = texts[row["billing_customer_id"]]
        name = row["billing_customer_name"]
        for field in ("why", "first_action"):
            if not text.get(field):
                raise PageError(f"{name}: {field} is missing")
        if row["priority_part"] == "1" and not text.get("evidence"):
            raise PageError(f"{name}: evidence is missing")
        draft, message = text.get("draft"), text.get("team_message")
        if not draft and not message:
            raise PageError(f"{name}: add a draft or a team message")
        if message and not (message.get("team") and message.get("text")):
            raise PageError(f"{name}: the team message needs a team and a text")
        customers.append({
            "id": row["billing_customer_id"],
            "name": name,
            "part": int(row["priority_part"]),
            "arr": float(row["arr_usd"]) if row["arr_usd"] else None,
            "renewal_date": row["renewal_date"],
            "days_to_renewal": int(row["days_to_renewal"]) if row["days_to_renewal"] else None,
            "why": text["why"],
            "evidence": text.get("evidence"),
            "first_action": text["first_action"],
            "not_sure": text.get("not_sure"),
            "team_message": message,
            "draft": check_draft(row, draft, contacts, handoffs, lang) if draft else None,
        })
        if row["renewal_alert"] == "1":
            note = words.get("usage_notes", {}).get(row["billing_customer_id"])
            if not note:
                raise PageError(f"{name}: the app usage note is missing")
            usage.append({"name": name, "note": note, **{k: row[k] for k in NUMBERS}})

    counts = {p: sum(r["priority_part"] == p for r in rows) for p in ("1", "2", "0")}
    return {
        "lang": lang,
        "owner": owners.pop(),
        "date": folder.resolve().name,
        "data_folder": words.get("data_folder"),
        "counts": counts,
        "warnings": words.get("warnings", []),
        "do_first": words.get("do_first"),
        "customers": customers,
        "usage": usage,
        "pass_on": words.get("pass_on", []),
        "also": words.get("also", []),
    }


def build_html(data):
    for field in ("do_first", "data_folder"):
        if not data.get(field):
            raise PageError(f"{field} is missing")
    # "<" is escaped so that no text can close the script tag.
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    title = f"{data['owner']} Monday Digest".replace("&", "&amp;").replace("<", "&lt;")
    page = TEMPLATE.read_text(encoding="utf-8")
    return page.replace("__TITLE__", title, 1).replace("__DIGEST_DATA__", payload, 1)


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: build_page.py output/<date>")
    folder = Path(sys.argv[1])
    try:
        source = folder / "digest_page.json"
        if not source.is_file():
            raise PageError(f"missing file: {source}")
        try:
            words = json.loads(source.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise PageError(f"digest_page.json is not valid JSON: {error}") from error
        data = build_data(folder, words)
        html = build_html(data)
    except PageError as error:
        sys.exit(f"Page error: {error}")
    target = folder / "digest_page.html"
    target.write_text(html, encoding="utf-8")
    drafts = sum(c["draft"] is not None for c in data["customers"])
    print(f"{len(data['customers'])} customers, {drafts} Gmail buttons")
    print(f"Page: {target}")


if __name__ == "__main__":
    main()
