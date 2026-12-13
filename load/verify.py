"""Compares what IMSI confirmed to the simulated users with its database (NFR-04-02).

Runs inside the backend container after Locust, with its "created" file in the standard input:
nothing lost, duplicated or half saved, also after the stress run. Prints a JSON result.
"""

import json
import sys

sys.path.insert(0, "/app")

import django

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402

if settings.DATABASES["default"]["PASSWORD"] != "imsi-e2e-tests":
    sys.exit("verify.py only runs in docker-compose.load.yml")


def value(sql: str, parameters: tuple = ()) -> int:
    with connection.cursor() as cursor:
        cursor.execute(sql, parameters)
        return cursor.fetchone()[0]


created = json.load(sys.stdin)
problems = []


def none(description: str, sql: str, parameters: tuple = ()) -> None:
    count = value(sql, parameters)
    if count:
        problems.append(f"{count} {description}")


for name, table, column in (
    ("quotations", "quotation", "quotation_number"),
    ("work_orders", "work_order", "order_number"),
):
    numbers = created[name]
    if len(set(numbers)) != len(numbers):
        problems.append(f"{name}: the same number was given to two people")
    # Constant names; the numbers are parameters.
    found = value(f"SELECT count(*) FROM {table} WHERE {column} = ANY(%s)", (numbers,))  # nosec B608
    if found != len(set(numbers)):
        problems.append(f"{name}: {len(set(numbers)) - found} confirmed ones are not saved")

none(
    "approved quotations are not approved in the database",
    "SELECT count(*) FROM quotation WHERE quotation_number = ANY(%s) AND status <> 'APPROVED'",
    (created["approved"],),
)
# The counter and the document are saved together: with no gaps, the counter equals the rows.
for table in ("quotation", "work_order"):
    rows = value(f"SELECT count(*) FROM {table}")  # nosec B608 (constant names)
    counter = value(f"SELECT last_number FROM {table}_counter")  # nosec B608 (same)
    if rows != counter:
        problems.append(f"{table}: {rows} rows, but the counter says {counter}")

none(
    "quotations without products",
    "SELECT count(*) FROM quotation q WHERE NOT EXISTS "
    "(SELECT 1 FROM quotation_item i WHERE i.quotation_id = q.id)",
)
none(
    "work orders without products",
    "SELECT count(*) FROM work_order w WHERE NOT EXISTS "
    "(SELECT 1 FROM work_order_item i WHERE i.work_order_id = w.id)",
)
none(
    "quotations with two active work orders",
    "SELECT count(*) FROM (SELECT quotation_id FROM work_order WHERE status <> 'CANCELLED' "
    "GROUP BY quotation_id HAVING count(*) > 1) x",
)
none(
    "quotations whose 'has an active work order' mark is wrong",
    "SELECT count(*) FROM quotation q WHERE q.has_active_work_order <> EXISTS "
    "(SELECT 1 FROM work_order w WHERE w.quotation_id = q.id AND w.status <> 'CANCELLED')",
)
none(
    "work orders out of the export queue",
    "SELECT count(*) FROM work_order w WHERE NOT EXISTS "
    "(SELECT 1 FROM processing_queue_entry e WHERE e.work_order_id = w.id)",
)
# data.sql only makes its own sample of the activity log, so this looks at the new documents.
none(
    "confirmed quotations are not in the activity log",
    "SELECT count(*) FROM quotation q WHERE q.quotation_number = ANY(%s) AND NOT EXISTS "
    "(SELECT 1 FROM audit_entry a WHERE a.entity_type = 'Quotation' "
    "AND a.entity_id = q.id::text AND a.action = 'CREATED')",
    (created["quotations"],),
)
none(
    "confirmed work orders are not in the activity log",
    "SELECT count(*) FROM work_order w WHERE w.order_number = ANY(%s) AND NOT EXISTS "
    "(SELECT 1 FROM audit_entry a WHERE a.entity_type = 'WorkOrder' "
    "AND a.entity_id = w.id::text AND a.action = 'CREATED')",
    (created["work_orders"],),
)

counts = {name: len(numbers) for name, numbers in created.items()}
print(json.dumps({"checked": counts, "problems": problems}))
