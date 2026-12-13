"""API contract: regression tests of the defects found by Schemathesis (test plan, phase 3)."""

import pytest
from django.test import Client

from modules.shared_kernel.domain.exceptions import ValidationError
from modules.shared_kernel.domain.pagination import MAX_PAGE, PageRequest
from modules.shared_kernel.domain.security import RoleType

pytestmark = pytest.mark.django_db

HUGE_PAGE = 10**18  # its offset does not fit in a PostgreSQL bigint


@pytest.fixture
def schema():
    response = Client().get("/api/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json")
    return response.json()


def operations(schema):
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            yield f"{method.upper()} {path}", operation


@pytest.mark.parametrize(
    "path",
    [
        "/api/products/",
        "/api/customers/",
        "/api/users/",
        "/api/quotations/",
        "/api/work-orders/",
        "/api/work-orders/available-quotations/",
        "/api/accounting-export/queue/",
        "/api/accounting-export/batches/",
        "/api/price-history/imports/",
        "/api/audit-log/",
        "/api/backups/",
    ],
)
def test_a_huge_page_number_is_a_field_error_not_a_500(logged_in_client, path):
    response = logged_in_client(RoleType.ADMIN).get(path, {"page": HUGE_PAGE})

    assert response.status_code == 400
    assert "page" in response.json()["errors"]


def test_a_huge_page_number_in_the_public_catalog():
    assert Client().get("/api/chatbot/catalog/", {"page": HUGE_PAGE}).status_code == 400


def test_the_domain_also_limits_the_page():
    assert PageRequest(page=MAX_PAGE).offset > 0
    with pytest.raises(ValidationError):
        PageRequest(page=MAX_PAGE + 1)


@pytest.mark.parametrize("path", ["/api/products/not-a-uuid/", "/api/does-not-exist/"])
def test_unknown_urls_answer_the_standard_json_error(path):
    response = Client().get(path)

    assert response.status_code == 404
    assert response.json() == {"detail": "El recurso no existe.", "errors": {}}


def test_an_unexpected_error_answers_json_without_details(monkeypatch):
    def fail():
        raise RuntimeError("internal detail")

    monkeypatch.setattr("modules.shared_kernel.infrastructure.api.views._check_database", fail)
    response = Client(raise_request_exception=False).get("/api/health/")

    assert response.status_code == 500
    assert set(response.json()) == {"detail", "errors"}
    assert "internal detail" not in response.content.decode()


def test_a_malformed_request_answers_json():
    response = Client().get("/api/health/", HTTP_HOST="bad host")

    assert response.status_code == 400
    assert response.json() == {"detail": "La solicitud no es válida.", "errors": {}}


@pytest.mark.parametrize("path", ["/api/health/", "/api/chatbot/catalog/"])
def test_public_endpoints_ignore_the_token_of_a_closed_session(logged_in_client, path):
    client = logged_in_client(RoleType.OPERATOR)
    assert client.post("/api/auth/logout/").status_code == 204
    assert client.get("/api/auth/me/").status_code == 401

    assert client.get(path).status_code != 401


@pytest.mark.parametrize("path", ["/api/health/", "/api/docs/", "/api/does-not-exist/"])
def test_every_answer_has_the_security_headers(path):
    headers = Client().get(path).headers

    assert headers["X-Frame-Options"] == "DENY"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Referrer-Policy"] == "same-origin"


def test_the_schema_documents_the_shared_errors(schema):
    for name, operation in operations(schema):
        responses = operation["responses"]
        for code, response in responses.items():
            if code.startswith("4"):
                content = response["content"]["application/json"]["schema"]
                assert content == {"$ref": "#/components/schemas/ApiError"}, f"{name} {code}"
        if operation.get("security"):
            # Required, not optional ("or no token at all").
            assert operation["security"] == [{"BearerAuth": []}], name
            assert {"401", "403"} <= set(responses), name
    assert "404" in schema["paths"]["/api/work-orders/"]["post"]["responses"]


def test_the_schema_marks_the_public_endpoints(schema):
    public = {name for name, operation in operations(schema) if not operation.get("security")}

    assert "GET /api/health/" in public and "POST /api/chatbot/quotations/" in public
    assert all(
        path.split(" ")[1].startswith(("/api/health/", "/api/chatbot/", "/api/auth/"))
        for path in public
    )


def test_the_schema_documents_the_real_content_type_of_every_file(schema):
    xlsx = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    expected = {
        ("/api/accounting-export/batches/{batch_id}/file/", "get"): xlsx,
        ("/api/audit-log/export/", "get"): xlsx,
        ("/api/backups/{backup_id}/file/", "get"): "application/octet-stream",
        ("/api/reports/weekly/pdf/", "get"): "application/pdf",
        ("/api/quotations/{quotation_id}/pdf/", "get"): "application/pdf",
        ("/api/chatbot/quotations/{quotation_id}/pdf/", "post"): "application/pdf",
    }
    for (path, method), content_type in expected.items():
        content = schema["paths"][path][method]["responses"]["200"]["content"]
        assert list(content) == [content_type], path


def test_the_schema_allows_prices_from_whatsapp(schema):
    text = Client().get("/api/schema/").content.decode()
    assert "WHATSAPP" in text
    for name, component in schema["components"]["schemas"].items():
        source = str(component.get("properties", {}).get("price_source", ""))
        for enum in [n for n in schema["components"]["schemas"] if f"schemas/{n}'" in source]:
            values = schema["components"]["schemas"][enum].get("enum", [])
            assert "AI" not in values or "WHATSAPP" in values, name
