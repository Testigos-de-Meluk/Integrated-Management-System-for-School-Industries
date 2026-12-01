"""SQL injection in every filter of the activity log and its Excel export (phase 4b).

The ZAP active scan reports it in the export, in a different filter each time (``text``,
``entity_type``…). It compares two answers, and that file is different every time (each export
adds its own entry to the log). ``security/zap/exceptions.json`` accepts those alerts ONLY for this
export and the filters in ``FILTERS``, which these tests attack directly.
"""

import time
from io import BytesIO

import pytest
from django.test import Client
from openpyxl import load_workbook

from modules.shared_kernel.domain.security import RoleType

pytestmark = pytest.mark.django_db

LIST = "/api/audit-log/"
EXPORT = "/api/audit-log/export/"
# Each filter with a value that finds the product created below.
FILTERS = {
    "text": "SQL-001",
    "entity_type": "Product",
    "action": "CREATED",
    "result": "SUCCESS",
    "user_id": None,  # the administrator of the test
    "occurred_from": "2020-01-01",
    "occurred_to": "2099-12-31",
}

# {}: the valid value. (always true, always false): with an injection, the first one would find
# entries and the second one would not (or the other way round).
BOOLEAN_PAIRS = [
    ("' OR '1'='1", "' OR '1'='2"),
    ("' OR 1=1 -- ", "' OR 1=2 -- "),
    ("%' OR '1'='1' -- ", "%' OR '1'='2' -- "),
    ("') OR ('1'='1", "') OR ('1'='2"),
    ("{}' AND '1'='1", "{}' AND '1'='2"),
    ("{}%' AND '1'='1' -- ", "{}%' AND '1'='2' -- "),
    ("{}' AND '1'='1' -- ", "{}' AND '1'='2' -- "),
    ("{} AND 1=1 -- ", "{} AND 1=2 -- "),
    ("{}' OR '1'='1' -- ", "{}' OR '1'='2' -- "),
]
SLEEPS = [
    "'; SELECT pg_sleep(3) -- ",
    "{}' || (SELECT pg_sleep(3)) || '",
    "{}%' AND 1=(SELECT 1 FROM pg_sleep(3)) -- ",
    "{}') OR 1=(SELECT 1 FROM pg_sleep(3)) -- ",
    "{}; SELECT pg_sleep(3) -- ",
]


@pytest.fixture
def admin(logged_in_client):
    client = logged_in_client(RoleType.ADMIN)
    product = {"code": "SQL-001", "name": "Silla", "unit_of_measure": "Unidad"}
    assert client.post("/api/products/", product, "json").status_code == 201
    return client


def value_of(client, name: str) -> str:
    return FILTERS[name] or client.get("/api/auth/me/").json()["id"]


def found(client, name: str, value: str) -> int:
    """Entries in the list; 0 when the value is refused (400). Any other answer is an error."""
    response = client.get(LIST, {name: value})
    assert response.status_code in (200, 400)
    return response.json()["count"] if response.status_code == 200 else 0


def exported(client, name: str, value: str) -> int:
    """Entries in the Excel file, without its header; 0 when the value is refused."""
    response = client.get(EXPORT, {name: value})
    assert response.status_code in (200, 400)
    if response.status_code == 400:
        return 0
    return load_workbook(BytesIO(response.content)).active.max_row - 1


def test_every_filter_of_the_export_is_tested():
    schema = Client().get("/api/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json").json()
    parameters = schema["paths"][EXPORT]["get"]["parameters"]
    assert {p["name"] for p in parameters} == set(FILTERS)


@pytest.mark.parametrize("name", FILTERS)
def test_the_valid_value_finds_entries_so_the_attacks_would_be_noticed(admin, name):
    value = value_of(admin, name)
    assert found(admin, name, value) >= 1
    assert exported(admin, name, value) >= 1


@pytest.mark.parametrize("name", FILTERS)
def test_conditions_are_only_text(admin, name):
    value = value_of(admin, name)
    for pair in BOOLEAN_PAIRS:
        for attack in (text.replace("{}", value) for text in pair):
            assert found(admin, name, attack) == 0, attack
            # An earlier export of the same text is never found: its filters are not searched.
            assert exported(admin, name, attack) == 0, attack


@pytest.mark.parametrize("path", [LIST, EXPORT])
@pytest.mark.parametrize("name", FILTERS)
def test_functions_are_not_executed(admin, name, path):
    value = value_of(admin, name)
    for text in SLEEPS:
        started = time.monotonic()
        response = admin.get(path, {name: text.replace("{}", value)})
        assert response.status_code in (200, 400)
        assert time.monotonic() - started < 2.5, text


@pytest.mark.parametrize("name", FILTERS)
@pytest.mark.parametrize("text", ["'", '"', "\\", "';", "%", "_", "''", "--", "/*"])
def test_special_characters_never_break_the_query(admin, name, text):
    assert admin.get(LIST, {name: text}).status_code in (200, 400)
    assert admin.get(EXPORT, {name: text}).status_code in (200, 400)
