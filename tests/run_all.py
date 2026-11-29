"""Run every test: .venv/bin/python tests/run_all.py"""
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import results  # noqa: E402

for path in sorted(Path(__file__).resolve().parent.glob("test_*.py")):
    before = results["passed"]
    print(f"\n== {path.stem}")
    try:
        runpy.run_path(str(path), run_name="__main__")
    except Exception as error:  # keep running the other files
        results["failed"] += 1
        print(f"FAIL {path.name} stopped: {type(error).__name__}: {error}")
    if results["passed"] == before:
        results["failed"] += 1
        print("FAIL no test passed in this file")

print(f"\n{results['passed']} passed, {results['failed']} failed")
sys.exit(1 if results["failed"] else 0)
