"""Tests for run.py: bad inputs must stop the run with a clear message."""
import tempfile
from datetime import date
from pathlib import Path

import duckdb

from helpers import SNAPSHOT, build, check, find, load, pipeline, rows, save


def error_for(change):
    """Edit the files, run the pipeline and return the input error."""
    with tempfile.TemporaryDirectory() as folder:
        data = load()
        change(data)
        save(data, folder)
        try:
            pipeline.build_database(duckdb.connect(), folder, date.fromisoformat(SNAPSHOT))
        except pipeline.InputError as error:
            return str(error)
    return ""


def remove_column(data, table, column):
    for row in data[table]:
        del row[column]


con = build(load())
check("REAL final tables keep 17 customers and 492100 ARR",
      pipeline.check_results(con) == (17, 492100))
check("REAL no warning on the case snapshot", pipeline.find_warnings(con) == [])

message = error_for(lambda d: d.pop("activity"))
check("missing file is named", "activity.csv" in message, message)

message = error_for(lambda d: remove_column(d, "billing_subscriptions", "seats"))
check("missing column is named", "seats" in message, message)

message = error_for(lambda d: find(
    d, "crm_accounts", "account_id", "ACC-001").update(renewal_date="31/12/2026"))
check("wrong date format stops the run", "crm_accounts.csv" in message, message)

message = error_for(lambda d: d["crm_accounts"].append(dict(d["crm_accounts"][0])))
check("repeated id stops the run", "ACC-001" in message, message)


def remove_months(data):
    for column in [c for c in data["crossbeam_workspaces"][0]
                   if c.startswith("active_users_")]:
        remove_column(data, "crossbeam_workspaces", column)


message = error_for(remove_months)
check("no monthly column stops the run", "active_users_YYYY_MM" in message, message)

warnings = pipeline.find_warnings(build(load(), "2026-12-07"))
check("missing November usage and old files give warnings on 7 December",
      len(warnings) == 2 and "2026-11" in warnings[0], warnings)
warnings = pipeline.find_warnings(build(load(), "2026-11-10"))
check("dates after the snapshot give a warning",
      any("after the snapshot" in w for w in warnings), warnings)

data = load()
find(data, "activity", "activity_id", "ACT-0001")["summary"] = 'New "team", two\nlines'
saved = find({"activity": rows(build(data), "activity")},
             "activity", "activity_id", "ACT-0001")["summary"]
check("commas, quotes and line breaks in text are kept",
      saved == 'New "team", two\nlines', saved)
