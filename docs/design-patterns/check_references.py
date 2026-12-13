"""Checks that the code references of ``README.md`` still point to the right lines.

    python docs/design-patterns/check_references.py           # check
    python docs/design-patterns/check_references.py --update  # after reviewing the links by hand

``references.lock.json`` keeps the exact text of every line that the README links to
(``path#L42``), as it was when a person checked that the link was right. If the code moves, the
text is no longer on that line: this script says where it is now (or that it changed), so the README
can be corrected. It also checks that every linked file exists. Standard library only.
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
README = HERE / "README.md"
LOCK = HERE / "references.lock.json"
LINK = re.compile(r"\]\((\.\./\.\./[^)#\s]+)(?:#L(\d+))?\)")


def links() -> list[tuple[int, str, int | None]]:
    """``(README line, target, linked line)`` of every link to a file of the repository."""
    found = []
    for number, line in enumerate(README.read_text(encoding="utf-8").splitlines(), 1):
        for target, index in LINK.findall(line):
            found.append((number, target, int(index) if index else None))
    return found


def code_line(target: str, index: int) -> str | None:
    lines = (HERE / target).resolve().read_text(encoding="utf-8").splitlines()
    return lines[index - 1].strip() if index <= len(lines) else None


def main() -> int:
    if "--update" in sys.argv:
        lock = {
            f"{target}#L{index}": code_line(target, index)
            for _, target, index in links()
            if index is not None
        }
        LOCK.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"{len(lock)} lines saved in {LOCK.name}")
        return 0

    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    problems, all_links = [], links()
    for where, target, index in all_links:
        path = (HERE / target).resolve()
        if not path.exists():
            problems.append(f"README line {where}: {target} does not exist")
            continue
        if index is None:
            continue
        key = f"{target}#L{index}"
        expected = lock.get(key)
        if expected is None:
            problems.append(f"README line {where}: {key} is new; check it and run --update")
        elif code_line(target, index) != expected:
            lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
            moved = [n for n, line in enumerate(lines, 1) if line == expected]
            where_now = f"now at line {moved[0]}" if len(moved) == 1 else "changed"
            problems.append(f"README line {where}: {key} ({expected[:50]!r}) {where_now}")
    for problem in problems:
        print(problem)
    print(f"{len(all_links)} references checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
