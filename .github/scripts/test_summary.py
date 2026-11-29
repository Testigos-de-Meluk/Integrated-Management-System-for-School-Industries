"""Writes a Markdown summary of a pytest run for the GitHub Actions job summary.

Usage: python test_summary.py reports/junit.xml  (run from backend/, after pytest --cov).
Prints the totals of the JUnit report, the failed tests and the coverage table.
"""

import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def main(junit_path: str) -> None:
    print("## Backend tests\n")
    path = Path(junit_path)
    if not path.exists():
        print("No test report was produced (the job failed before pytest).")
        return
    suite = ET.parse(path).getroot()
    suite = suite if suite.tag == "testsuite" else suite.find("testsuite")
    total = int(suite.get("tests", 0))
    failed = int(suite.get("failures", 0)) + int(suite.get("errors", 0))
    skipped = int(suite.get("skipped", 0))
    passed = total - failed - skipped
    status = "✅" if failed == 0 else "❌"
    print(f"{status} **{passed} passed**, {failed} failed, {skipped} skipped "
          f"of {total} in {float(suite.get('time', 0)):.0f} s\n")
    failures = [
        f"{case.get('classname')}::{case.get('name')}"
        for case in suite.iter("testcase")
        if case.find("failure") is not None or case.find("error") is not None
    ]
    if failures:
        print("### Failed\n")
        print("\n".join(f"- `{name}`" for name in failures))
        print()
    coverage = subprocess.run(
        ["coverage", "report", "--format=markdown"], capture_output=True, text=True, check=False
    )
    if coverage.returncode in (0, 2):  # 2 = below fail_under: still show the table
        print("### Coverage (line + branch, files below 100 %)\n")
        print(coverage.stdout)


if __name__ == "__main__":
    main(sys.argv[1])
