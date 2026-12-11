"""Writes acceptance/TRACEABILITY.md from the .feature files (run from the repository root)."""

import re
from pathlib import Path

FEATURES = Path("acceptance/features")


# Other test levels per story (backend folder under backend/tests/, browser test file under e2e/tests/).
def other_levels(story: str) -> tuple[str, str]:
    m, n = (int(x) for x in story.split("."))
    if m == 1:
        if n <= 6:
            return "authentication", {
                1: "access",
                2: "access",
                3: "access",
                4: "administration",
                5: "access",
            }.get(n, "")
        if n <= 14 or n == 24:
            return "backups", "administration" if n in (10, 24) else ""
        if n <= 23:
            return "user_accounts", "administration" if n == 17 else ""
        if n == 25:
            return "test_audit_log.py, test_audit_insert_only.py", "administration"
        return "reports", ""
    if n <= 6:
        return "products", "administration" if n == 3 else ""
    if n <= 13 or n == 41:
        return "quotations", "business, keyboard" if n == 7 else ""
    if n <= 24:
        return "customers", "administration" if n == 16 else ""
    if n <= 29:
        return "quotations", "business, keyboard" if n == 27 else ""
    if n <= 34:
        return "accounting_export", "business" if n in (30, 34) else ""
    if n <= 40:
        return "work_orders", "business" if n in (37, 40) else ""
    return "price_history", ""


rows = []
for path in FEATURES.glob("US_*.feature"):
    text = path.read_text(encoding="utf-8")
    story = re.match(r"US_(\d+\.\d+)_", path.name).group(1)
    title = re.search(r"Feature: US [\d.]+ (.+)", text).group(1).strip()
    feature_manual = bool(re.search(r"@manual\s*\n\s*Feature:", text))
    scenarios = re.findall(r"((?:\s*@[\w ]+\n)?)\s*Scenario:", text)
    total = len(scenarios)
    manual = total if feature_manual else sum("@manual" in tags for tags in scenarios)
    rows.append(
        (
            tuple(int(x) for x in story.split(".")),
            story,
            title,
            path.name,
            total,
            total - manual,
            manual,
        )
    )
rows.sort()

lines = [
    "# Traceability matrix: user stories → tests",
    "",
    "One row per user story of Workshop 1 (70; corrected numbering of `docs/workshops/Corrections/README.md`).",
    "*Acceptance* counts the scenarios of its `.feature` (one per acceptance criterion): **auto** run by",
    "pytest-bdd + Playwright in a real browser, **manual** (`@manual`) checked by people in the alpha",
    "session because they depend on the clock, on the AI or on an empty system. *Backend* is the folder",
    "or file of `backend/tests/` with its unit, use-case and API tests; *Browser (e2e)* is the file of",
    "`e2e/tests/` (`*.spec.ts`) that walks through it. Every endpoint is also covered by the API tests",
    "(`api-tests/`: Newman flows and Schemathesis), see `docs/testing/test-plan.md`.",
    "",
    "Regenerate after changing a `.feature`: `python acceptance/traceability.py`.",
    "",
    "| Story | Title | Feature | Criteria | Auto | Manual | Backend | Browser (e2e) |",
    "|---|---|---|---:|---:|---:|---|---|",
]
totals = [0, 0, 0]
for _, story, title, name, total, auto, manual in rows:
    backend, e2e = other_levels(story)
    totals = [totals[0] + total, totals[1] + auto, totals[2] + manual]
    lines.append(
        f"| {story} | {title} | [{name}](features/{name}) | {total} | {auto} | {manual} | {backend} | {e2e or '—'} |"
    )
lines.append(
    f"| **{len(rows)}** | | | **{totals[0]}** | **{totals[1]}** | **{totals[2]}** | | |"
)
Path("acceptance/TRACEABILITY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(len(rows), totals)
