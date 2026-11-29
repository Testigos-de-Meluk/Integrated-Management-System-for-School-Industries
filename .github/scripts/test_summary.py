"""Writes a Markdown summary of a test run for the GitHub Actions job summary.

Usage (from the backend or frontend folder, after the tests ran):
  python test_summary.py reports/junit.xml --title "Backend tests" --coverage-py
  python test_summary.py reports/junit.xml --title "Frontend tests" \
      --coverage-json reports/coverage/coverage-summary.json

Prints the totals of the JUnit report (every test suite in it), the failed tests and the
coverage: the coverage.py table (backend) or the Istanbul/V8 summary (frontend).
"""

import argparse
import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


def junit_totals(path: Path) -> None:
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    total = sum(int(s.get("tests", 0)) for s in suites)
    failed = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    seconds = sum(float(s.get("time", 0)) for s in suites)
    passed = total - failed - skipped
    status = "✅" if failed == 0 else "❌"
    print(
        f"{status} **{passed} passed**, {failed} failed, {skipped} skipped "
        f"of {total} in {seconds:.0f} s\n"
    )
    failures = [
        f"{case.get('classname')}::{case.get('name')}"
        for case in root.iter("testcase")
        if case.find("failure") is not None or case.find("error") is not None
    ]
    if failures:
        print("### Failed\n")
        print("\n".join(f"- `{name}`" for name in failures))
        print()


def coverage_py() -> None:
    result = subprocess.run(
        ["coverage", "report", "--format=markdown"], capture_output=True, text=True, check=False
    )
    if result.returncode in (0, 2):  # 2 = below fail_under: still show the table
        print("### Coverage (line + branch, files below 100 %)\n")
        print(result.stdout)


def coverage_json(path: Path) -> None:
    if not path.exists():
        return
    total = json.loads(path.read_text(encoding="utf-8"))["total"]
    print("### Coverage (shared code and client logic)\n")
    print("| Metric | Covered | Total | % |\n|---|---:|---:|---:|")
    for metric in ("lines", "statements", "branches", "functions"):
        m = total[metric]
        print(f"| {metric.capitalize()} | {m['covered']} | {m['total']} | {m['pct']} % |")
    print()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("junit")
    parser.add_argument("--title", default="Tests")
    parser.add_argument("--coverage-py", action="store_true")
    parser.add_argument("--coverage-json")
    args = parser.parse_args()

    print(f"## {args.title}\n")
    path = Path(args.junit)
    if not path.exists():
        print("No test report was produced (the job failed before the tests).")
        return
    junit_totals(path)
    if args.coverage_py:
        coverage_py()
    if args.coverage_json:
        coverage_json(Path(args.coverage_json))


if __name__ == "__main__":
    main()
