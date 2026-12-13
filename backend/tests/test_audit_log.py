"""Activity log screen ("Bitácora de actividad"): read-only search, detail and Excel export."""

from io import BytesIO

import pytest
from openpyxl import load_workbook

from modules.shared_kernel.domain.audit_labels import action_label, entity_label, reference_of
from modules.shared_kernel.domain.security import RoleType
from modules.shared_kernel.infrastructure.models import AuditEntryModel

LOG = "/api/audit-log/"


def test_labels_and_references_in_spanish():
    assert action_label("APPROVED") == "Aprobación"
    assert entity_label("WorkOrder") == "Orden de trabajo"
    assert entity_label("Unknown") == "Unknown"
    assert reference_of({"number": "OT-20261127-00001", "file_name": "x"}) == "OT-20261127-00001"
    assert reference_of(None, {"email": "a@b.co"}) == "a@b.co"
    assert reference_of({"items": []}) == ""


@pytest.fixture
def admin(logged_in_client):
    return logged_in_client(RoleType.ADMIN)


def create_product(admin, code="BIT-001"):
    return admin.post(
        "/api/products/",
        {"code": code, "name": "Silla de prueba", "unit_of_measure": "Unidad"},
        "json",
    ).json()


@pytest.mark.django_db
def test_search_filters_and_actor_names(admin):
    product = create_product(admin)
    AuditEntryModel.objects.create(
        actor_type="ANONYMOUS",
        actor_label="desconocido@correo.co",
        action="LOGIN_FAILED",
        entity_type="User",
        entity_id="-",
        result="FAILURE",
    )

    everything = admin.get(LOG).json()
    assert everything["count"] >= 3  # the login, the enrollment, the product, the failed login
    created = admin.get(LOG, {"entity_type": "Product"}).json()["results"]
    assert len(created) == 1
    entry = created[0]
    assert entry["action_label"] == "Creación" and entry["entity_label"] == "Producto"
    assert entry["reference"] == "BIT-001" and entry["entity_id"] == product["id"]
    assert entry["actor_type"] == "USER" and entry["actor_name"]  # the account's full name

    failed = admin.get(LOG, {"result": "FAILURE"}).json()["results"]
    assert failed[0]["actor_name"] == "Anónimo · desconocido@correo.co"
    assert admin.get(LOG, {"text": "BIT-001"}).json()["count"] == 1
    assert admin.get(LOG, {"text": "no-existe-nada"}).json()["count"] == 0
    assert admin.get(LOG, {"action": "INVENTED"}).status_code == 400

    options = admin.get(f"{LOG}options/").json()
    assert {"value": "Product", "label": "Producto"} in options["entity_types"]
    assert options["users"] and options["users"][0]["label"]


@pytest.mark.django_db
def test_detail_shows_values_and_targeted_accounts(admin):
    create_product(admin)
    entry_id = admin.get(LOG, {"entity_type": "Product"}).json()["results"][0]["id"]

    detail = admin.get(f"{LOG}{entry_id}/").json()
    assert detail["new_values"]["code"] == "BIT-001" and detail["old_values"] is None

    user_id = detail["entry"]["user_id"]
    AuditEntryModel.objects.create(
        actor_type="USER", user_id=user_id, action="LOGIN_FAILED", entity_type="User",
        entity_id=user_id, result="FAILURE",
    )  # fmt: skip
    targeted = admin.get(LOG, {"action": "LOGIN_FAILED"}).json()["results"][0]
    assert targeted["targeted_account"] is True


@pytest.mark.django_db
def test_export_is_an_excel_and_is_audited(admin):
    create_product(admin)
    response = admin.get(f"{LOG}export/", {"entity_type": "Product"})

    assert response.status_code == 200 and response["X-Export-Rows"] == "1"
    sheet = load_workbook(BytesIO(response.content)).active
    rows = list(sheet.iter_rows(values_only=True))
    assert rows[0][0] == "Fecha y hora (Bogotá)" and rows[1][3] == "Creación"
    exported = AuditEntryModel.objects.get(entity_type="AuditLog", action="EXPORTED")
    assert exported.new_values["rows"] == 1
    assert exported.new_values["filters"]["entity_type"] == "Product"


@pytest.mark.django_db
def test_only_administrators_can_see_it(logged_in_client):
    operator = logged_in_client(RoleType.OPERATOR)
    for path in (LOG, f"{LOG}options/", f"{LOG}export/"):
        assert operator.get(path).status_code == 403
    superadmin = logged_in_client(RoleType.SUPERADMIN, email="super@empresa.com")
    assert superadmin.get(LOG).status_code == 200


def test_system_actors_and_closed_sessions_read_like_people_write():
    """The screen and the home page show "Control de sesiones", not "Sistema · session-control",
    and say why a session was closed (one session per account, inactivity…)."""
    from modules.shared_kernel.domain.audit_labels import (
        action_label,
        session_close_reason,
        system_actor_label,
    )

    assert system_actor_label("session-control") == "Control de sesiones"
    assert system_actor_label("respaldo programado") == "Respaldo programado"
    assert system_actor_label("otro proceso") == "Otro proceso"
    assert session_close_reason({"reason": "NEW_LOGIN"}).startswith("Sesión anterior cerrada")
    assert session_close_reason({"reason": "DESCONOCIDO"}) == ""
    assert session_close_reason(None) == ""
    assert action_label("BACKUP") == "Creación de respaldo"
