"""Tests for the skill queries: what they return, and whether the read-only
queries give the same results as the normal run."""
import re

from build_skill import QUERIES, build_query, read_steps
from helpers import SNAPSHOT, build, check, find, load, pipeline, rows

OWNER = "Sam Ortega"
# The same names as pipeline tables would be confusing inside a WITH block.
steps = read_steps("duckdb")


def read_only_rows(data, target, snapshot=SNAPSHOT, owner=OWNER):
    """Run a generated query on the six source tables only."""
    con = build(data, snapshot)
    for name in steps:
        con.execute(f"DROP TABLE {name}")
    query = build_query(target, "duckdb")
    query = query.replace("{{SNAPSHOT_DATE}}", snapshot).replace("{{ACCOUNT_OWNER}}", owner)
    return rows(con, f"({query})")


def same(left, right):
    key = lambda row: sorted((k, str(v)) for k, v in row.items())
    return sorted(left, key=key) == sorted(right, key=key)


for day in (SNAPSHOT, "2026-11-23"):
    con = build(load(), day)
    for target in QUERIES:
        check(f"read-only {target} = normal run ({day})",
              same(read_only_rows(load(), target, day), rows(con, target)))

names = set(steps) | set(pipeline.SOURCES)
inner = {n for sql in steps.values() for n in re.findall(r"(?:WITH|,)\s+([a-z_]+) AS \(", sql)}
check("no WITH block hides a table of the same name", not names & inner, names & inner)
for target in QUERIES:
    query = build_query(target)
    check(f"{target} for Snowflake is one SELECT with both inputs",
          ";" not in query.split("\n", 2)[2]
          and "{{SNAPSHOT_DATE}}" in query and "{{ACCOUNT_OWNER}}" in query
          and not re.search(r"\b(CREATE|INSERT|UPDATE|DELETE|DROP|MERGE)\b", query))
    saved = pipeline.SQL_DIR.parent / ".claude/skills/digest/queries" / f"{target}.sql"
    check(f"{target}.sql in the skill is up to date",
          saved.read_text(encoding="utf-8") == query, "run build_skill.py")

# What the assistant can see
con = build(load())
contacts = rows(con, "digest_contacts")
check("REAL emails of people who left or bounced are hidden",
      all(r["email"] is None for r in contacts if r["use_status"] == "do_not_contact")
      and any(r["full_name"] == "Dana Okafor" and r["email"] is None for r in contacts))
check("REAL Victor: confirm address. Femi, Noor, Blake: leads to check",
      {r["full_name"] for r in contacts if r["use_status"] == "confirm_address"}
      == {"Victor Albescu"}
      and {r["full_name"] for r in contacts if r["use_status"] == "lead_to_check"}
      == {"Femi Adeyemi", "Noor Garza", "Blake Ueda"})
activity = {r["activity_id"]: r for r in rows(con, "digest_activity")}
check("REAL Tessel call without account is found, customer stays in part 0",
      (activity["ACT-0008"]["billing_customer_name"], activity["ACT-0008"]["priority_part"])
      == ("Tessel Inc.", 0))
check("REAL BD sequence is linked to Corvid Retail Group once per email",
      [activity[a]["billing_customer_id"] for a in ("ACT-0010", "ACT-0011", "ACT-0012")]
      == ["BIL-506"] * 3 and len(rows(con, "digest_activity")) == len(activity))
handoffs = rows(con, "digest_handoffs")
check("REAL BD handoff = the 2 outbound emails, not the reply",
      [h["detail"][:8] for h in handoffs if h["team"] == "BD"] == ["ACT-0010", "ACT-0011"])

data = load()
find(data, "activity", "activity_id", "ACT-0008")["activity_date"] = "2026-09-16"
check("no alert: activity from 61 days ago is hidden",
      "ACT-0008" not in {r["activity_id"] for r in rows(build(data), "digest_activity")})
data = load()
find(data, "activity", "activity_id", "ACT-0008")["activity_date"] = "2026-11-20"
check("activity after the snapshot is hidden",
      "ACT-0008" not in {r["activity_id"] for r in rows(build(data), "digest_activity")})
data = load()
data["activity"] += [{**find(data, "activity", "activity_id", "ACT-0014"),
                      "activity_id": f"NEW-{i}", "activity_date": f"2026-11-{i + 7:02}"}
                     for i in range(7)]
found = [r["activity_id"] for r in rows(build(data), "digest_activity")
         if r["billing_customer_id"] == "BIL-511"]
check("only the 5 latest activities per customer",
      found == ["NEW-6", "NEW-5", "NEW-4", "NEW-3", "NEW-2"], found)
data = load()
data["crm_contacts"].append({**find(data, "crm_contacts", "contact_id", "CON-0502"),
                             "contact_id": "CON-9", "account_id": "ACC-001"})
check("email shared by 2 customers: the call is not guessed",
      "ACT-0008" not in {r["activity_id"] for r in rows(build(data), "digest_activity")})

# Account owners
data = load()
for account in ("ACC-002", "ACC-006"):
    find(data, "crm_accounts", "account_id", account)["owner"] = "Alex Other"
other = read_only_rows(data, "digest_customers", owner="Alex Other")
check("another owner sees only their customers, ranked from 1",
      [(r["billing_customer_id"], r["priority_rank"]) for r in other]
      == [("BIL-506", 1), ("BIL-502", 2)], other)
mine = read_only_rows(data, "digest_customers")
check("Sam no longer sees them",
      len(mine) == 15 and not {"BIL-502", "BIL-506"} & {r["billing_customer_id"] for r in mine})
data = load()
find(data, "billing_subscriptions", "billing_customer_id", "BIL-515")["crm_account_id"] = "ACC-008"
mine = read_only_rows(data, "digest_customers")
check("customer without a known owner stays visible",
      len(mine) == 17 and find({"x": mine}, "x", "billing_customer_id", "BIL-515")["owner"] is None)
