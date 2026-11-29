"""Rebuild every result from a folder of six CSV files.

Example:
    .venv/bin/python run.py --data data --date 2026-11-16 --owner "Sam Ortega"

This script only loads the files, runs sql/*.sql in order and checks the result.
All business rules are in the SQL files. The CSV files are never changed.
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

import duckdb

SQL_DIR = Path(__file__).resolve().parent / "sql"

# Columns our SQL needs. Any other column is loaded as text.
# Values that do not fit the type stop the run. Empty cells become NULL.
SOURCES = {
    "crm_accounts": {
        "account_id": "VARCHAR", "account_name": "VARCHAR", "website": "VARCHAR", "owner": "VARCHAR",
        "product_org_id": "VARCHAR", "account_type": "VARCHAR", "arr_usd": "DOUBLE",
        "seats_purchased": "INTEGER", "contract_start": "DATE",
        "renewal_date": "DATE", "is_deleted": "BOOLEAN",
    },
    "billing_subscriptions": {
        "billing_customer_id": "VARCHAR", "billing_customer_name": "VARCHAR",
        "billing_domain": "VARCHAR", "crm_account_id": "VARCHAR", "plan": "VARCHAR",
        "seats": "INTEGER", "mrr_usd": "DOUBLE", "status": "VARCHAR",
        "current_period_end": "DATE",
    },
    "crossbeam_workspaces": {
        "org_id": "VARCHAR", "org_name": "VARCHAR", "domain": "VARCHAR",
        "created_at": "DATE", "verification_status": "VARCHAR",
        "is_dormant": "BOOLEAN", "partners_connected": "INTEGER",
        "partners_with_overlaps": "INTEGER", "data_source_connected": "BOOLEAN",
        "add_seat_clicks_90d": "INTEGER",
    },
    "crossbeam_users": {
        "user_id": "VARCHAR", "org_id": "VARCHAR", "email": "VARCHAR",
        "full_name": "VARCHAR", "role": "VARCHAR", "status": "VARCHAR",
        "last_login_date": "DATE", "login_days_30d": "INTEGER",
        "login_days_90d": "INTEGER",
    },
    "crm_contacts": {
        "contact_id": "VARCHAR", "account_id": "VARCHAR", "first_name": "VARCHAR",
        "last_name": "VARCHAR", "email": "VARCHAR", "title": "VARCHAR",
        "is_primary": "BOOLEAN", "left_company": "BOOLEAN",
        "last_activity_date": "DATE",
    },
    "activity": {
        "activity_id": "VARCHAR", "activity_date": "DATE", "source": "VARCHAR",
        "account_id": "VARCHAR", "contact_email": "VARCHAR", "direction": "VARCHAR",
        "subject": "VARCHAR", "summary": "VARCHAR", "bounced": "BOOLEAN",
    },
}

# A repeated id would create duplicate rows in the joins.
UNIQUE_IDS = {
    "crm_accounts": "account_id",
    "billing_subscriptions": "billing_customer_id",
    "crossbeam_workspaces": "org_id",
    "crossbeam_users": "user_id",
    "crm_contacts": "contact_id",
    "activity": "activity_id",
}

# Results saved as CSV. Every table is also in results.duckdb.
EXPORTS = [
    "customer_overview", "weekly_priorities", "renewal_usage",
    "classify_contacts", "contact_leads", "list_other_orgs", "bd_leads",
]

# Small results for the skill. With --owner, only that person's customers,
# plus customers without a known owner.
DIGESTS = [
    "digest_customers", "digest_contacts", "digest_activity", "digest_handoffs",
]

MONTH_COLUMN = re.compile(r"active_users_(\d{4})_(0[1-9]|1[0-2])")


class InputError(Exception):
    """Something in the input files must be fixed first."""


def quote(name):
    return '"' + name.replace('"', '""') + '"'


def load_sources(con, data_dir):
    """Load the six CSV files. Return the monthly active user columns."""
    missing = [f"{t}.csv" for t in SOURCES if not (data_dir / f"{t}.csv").is_file()]
    if missing:
        raise InputError(f"Missing files in {data_dir}: {', '.join(missing)}")

    month_columns = []
    for table, types in SOURCES.items():
        path = str(data_dir / f"{table}.csv")
        # Fixed CSV settings: nothing is guessed from the content.
        raw = con.read_csv(path, header=True, all_varchar=True, sep=",",
                           quotechar='"', escapechar='"')
        absent = [c for c in types if c not in raw.columns]
        if absent:
            raise InputError(f"{table}.csv: missing columns: {', '.join(absent)}")

        columns = dict(types)
        if table == "crossbeam_workspaces":
            month_columns = [c for c in raw.columns if MONTH_COLUMN.fullmatch(c)]
            if not month_columns:
                raise InputError(f"{table}.csv: no active_users_YYYY_MM column")
            columns.update({c: "INTEGER" for c in month_columns})

        fields = ", ".join(
            f"CAST(NULLIF(TRIM({quote(c)}), '') AS {columns.get(c, 'VARCHAR')}) "
            f"AS {quote(c)}" for c in raw.columns)
        try:
            con.execute(f"CREATE TABLE {table} AS SELECT {fields} FROM raw")
        except duckdb.ConversionException as error:
            reason = str(error).splitlines()[0]
            raise InputError(f"{table}.csv: {reason}") from error

        key = UNIQUE_IDS[table]
        bad = con.execute(
            f"SELECT {key} FROM {table} GROUP BY {key} "
            f"HAVING COUNT(*) > 1 OR {key} IS NULL").fetchall()
        if bad:
            ids = ", ".join(str(r[0]) for r in bad[:5])
            raise InputError(f"{table}.csv: empty or repeated {key}: {ids}")
    return month_columns


def build_months(con, month_columns):
    """One row per org and month, so new month names need no SQL change."""
    selects = []
    for column in month_columns:
        year, month = MONTH_COLUMN.fullmatch(column).groups()
        selects.append(
            f"SELECT org_id, DATE '{year}-{month}-01' AS month_start, "
            f"{quote(column)} AS active_users FROM crossbeam_workspaces")
    con.execute("CREATE TABLE monthly_active_users AS " + " UNION ALL ".join(selects))


def build_database(con, data_dir, snapshot_date):
    """Load the files, then run each SQL file in order.

    05_seat_demand.sql becomes the table seat_demand, and so on.
    """
    month_columns = load_sources(con, Path(data_dir))
    con.execute("CREATE TABLE run_settings (snapshot_date DATE)")
    con.execute("INSERT INTO run_settings VALUES (?)", [snapshot_date])
    build_months(con, month_columns)
    for path in sorted(SQL_DIR.glob("[0-9][0-9]_*.sql")):
        sql = path.read_text(encoding="utf-8")
        con.execute(f"CREATE TABLE {path.stem[3:]} AS\n{sql}")


def check_results(con):
    """Every active subscription and its ARR must be in the final tables once."""
    expected = con.execute(
        "SELECT COUNT(*), SUM(ROUND(mrr_usd * 12)) FROM billing_subscriptions "
        "WHERE LOWER(TRIM(status)) = 'active'").fetchone()
    for table in ("customer_overview", "weekly_priorities"):
        rows, ids, arr = con.execute(
            f"SELECT COUNT(*), COUNT(DISTINCT billing_customer_id), SUM(arr_usd) "
            f"FROM {table}").fetchone()
        if rows != ids or (rows, arr) != expected:
            raise RuntimeError(
                f"{table}: expected (rows, ARR) {expected}, got {(rows, arr)} "
                f"with {ids} distinct customers")
    if not expected[0]:
        raise InputError("billing_subscriptions.csv: no active subscription")
    return expected


def find_warnings(con):
    """Problems Sam should know about, but that do not stop the run."""
    warnings = []
    snapshot, last_month, previous_month = con.execute("""
        SELECT s.snapshot_date,
               MAX(m.month_start) FILTER (
                   WHERE m.month_start < DATE_TRUNC('month', s.snapshot_date)),
               CAST(DATE_TRUNC('month', s.snapshot_date) - INTERVAL 1 MONTH AS DATE)
        FROM run_settings s CROSS JOIN monthly_active_users m
        GROUP BY s.snapshot_date""").fetchone()
    if last_month != previous_month:
        warnings.append(f"Monthly usage for {previous_month:%Y-%m} is missing: "
                        "the decline alert may use older months or be unknown.")
    latest = con.execute("""
        SELECT GREATEST((SELECT MAX(last_login_date) FROM crossbeam_users),
                        (SELECT MAX(activity_date) FROM activity))""").fetchone()[0]
    if latest and latest > snapshot:
        warnings.append(f"The files contain dates after the snapshot (up to {latest}): "
                        "check --date.")
    elif latest and (snapshot - latest).days > 3:
        warnings.append(f"The latest login or activity is from {latest}: "
                        "check --date, or whether the files are out of date.")
    return warnings


def export_digests(con, target, owner):
    for table in DIGESTS:
        result = con.table(table)
        if owner:
            safe_owner = owner.replace("'", "''")
            result = result.filter(f"owner = '{safe_owner}' OR owner IS NULL")
        result.write_csv(str(target / f"{table}.csv"))


def check_owner(con, owner):
    owners = [r[0] for r in con.execute(
        "SELECT DISTINCT owner FROM customer_overview "
        "WHERE owner IS NOT NULL ORDER BY 1").fetchall()]
    if owner and owner not in owners:
        raise InputError(f"No customer for owner '{owner}'. "
                         f"Owners found: {', '.join(owners)}")


def main():
    parser = argparse.ArgumentParser(description="Rebuild Sam's weekly results.")
    parser.add_argument("--data", required=True, type=Path,
                        help="folder with the six CSV files")
    parser.add_argument("--date", required=True, type=date.fromisoformat,
                        help="snapshot date, YYYY-MM-DD")
    parser.add_argument("--owner",
                        help="account owner for the digest files (default: all)")
    parser.add_argument("--out", type=Path, default=Path("output"),
                        help="results folder (default: output)")
    args = parser.parse_args()

    target = args.out / args.date.isoformat()
    target.mkdir(parents=True, exist_ok=True)
    database = target / "results.duckdb"
    # Build next to the old results, so a failed run cannot damage them.
    draft = target / "results.building.duckdb"
    draft.unlink(missing_ok=True)

    try:
        with duckdb.connect(str(draft)) as con:
            build_database(con, args.data, args.date)
            rows, arr = check_results(con)
            check_owner(con, args.owner)
            warnings = find_warnings(con)
            parts = dict(con.execute(
                "SELECT priority_part, COUNT(*) FROM weekly_priorities GROUP BY 1"
            ).fetchall())
            for table in EXPORTS:
                con.table(table).write_csv(str(target / f"{table}.csv"))
            export_digests(con, target, args.owner)
        draft.replace(database)
    except InputError as error:
        draft.unlink(missing_ok=True)
        sys.exit(f"Input error: {error}")
    except Exception:
        draft.unlink(missing_ok=True)
        raise

    print(f"Snapshot {args.date}: {rows} active customers, ${arr:,.0f} ARR")
    print(f"Part 1 (real risks): {parts.get(1, 0)} | "
          f"Part 2 (less urgent): {parts.get(2, 0)} | "
          f"No alert: {parts.get(0, 0)}")
    for warning in warnings:
        print(f"Warning: {warning}")
    print(f"Results: {target}")


if __name__ == "__main__":
    main()
