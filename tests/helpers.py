"""Shared test tools. Each case edits a copy of the case files, then runs the
same load and SQL steps as run.py. The real files are never changed."""
import csv
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import run as pipeline  # noqa: E402

DATA = ROOT / "data"
SNAPSHOT = "2026-11-16"
results = {"passed": 0, "failed": 0}


def to_python(value):
    if value == "":
        return None
    if value in ("true", "false"):
        return int(value == "true")
    return int(value) if value.isdigit() else value


def load():
    """Read the case files as lists of rows that a test can edit."""
    data = {}
    for table in pipeline.SOURCES:
        with open(DATA / f"{table}.csv", newline="", encoding="utf-8") as file:
            data[table] = [{k: to_python(v) for k, v in row.items()}
                           for row in csv.DictReader(file)]
    return data


def save(data, folder):
    for table, rows in data.items():
        with open(Path(folder) / f"{table}.csv", "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def build(data, snapshot=SNAPSHOT):
    """Run the real pipeline on edited data, in memory."""
    con = duckdb.connect()
    with tempfile.TemporaryDirectory() as folder:
        save(data, folder)
        pipeline.build_database(con, folder, date.fromisoformat(snapshot))
    return con


def rows(con, table):
    """Return a table as dictionaries, with dates as YYYY-MM-DD text."""
    cursor = con.execute(f"SELECT * FROM {table}")
    names = [column[0] for column in cursor.description]

    def clean(value):
        if isinstance(value, datetime):
            return value.date().isoformat()
        return value.isoformat() if isinstance(value, date) else value

    return [{n: clean(v) for n, v in zip(names, row)} for row in cursor.fetchall()]


def find(data, table, column, value):
    return next(row for row in data[table] if row[column] == value)


def check(name, passed, details=""):
    results["passed" if passed else "failed"] += 1
    print(f"{'PASS' if passed else 'FAIL'} {name}" + ("" if passed else f" -> {details}"))
