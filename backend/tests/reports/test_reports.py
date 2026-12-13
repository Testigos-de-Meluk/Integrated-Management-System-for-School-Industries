"""Home dashboard and weekly report, through the API with real data (synthetic)."""

from datetime import date, timedelta
from io import BytesIO

import pytest

from modules.reports.domain.weeks import requested_week, week_of
from modules.reports.infrastructure.dependencies import weekly_reports
from modules.shared_kernel.domain.exceptions import ValidationError
from modules.shared_kernel.domain.security import RoleType

from ..work_orders.test_api import approved_quotation

DASHBOARD = "/api/reports/dashboard/"
WEEKLY = "/api/reports/weekly/"


def test_weeks_go_from_monday_to_sunday():
    week = week_of(date(2026, 11, 28))  # a Saturday
    assert (week.first_day, week.last_day) == (date(2026, 11, 23), date(2026, 11, 29))
    assert week.previous.first_day == date(2026, 11, 16)
    with pytest.raises(ValidationError):
        requested_week(date(2026, 12, 10), today=date(2026, 11, 28))


@pytest.fixture
def admin(logged_in_client):
    return logged_in_client(RoleType.ADMIN)


@pytest.fixture
def catalog(admin):
    def create(code, name):
        return admin.post(
            "/api/products/", {"code": code, "name": name, "unit_of_measure": "Unidad"}, "json"
        ).json()["id"]

    return {"chair": create("SIL-501", "Silla escolar"), "desk": create("MES-502", "Mesa")}


@pytest.mark.django_db
def test_admin_dashboard_and_weekly_report(admin, catalog):
    approved_quotation(admin, catalog)  # requested and approved today

    dashboard = admin.get(DASHBOARD).json()
    assert dashboard["approved_without_order"] == 1
    assert dashboard["pending_quotations"] == 0 and dashboard["received_last_7_days"] == 1
    assert dashboard["next_tasks"][0]["kind"] == "GENERATE_WORK_ORDER"
    assert dashboard["week"]["received"] == 1 and dashboard["week"]["approved"] == 1
    assert dashboard["backup"] is not None and dashboard["activity"]

    report = admin.get(WEEKLY).json()
    assert report["received"] == 1 and report["approved"] == 1 and report["approval_rate"] == 100.0
    assert report["approved_total"] == "7500000"  # 40 chairs + 10 desks at 150,000
    assert report["average_response_business_days"] is not None
    assert {p["code"] for p in report["top_products"]} == {"MES-502", "SIL-501"}

    pdf = admin.get(f"{WEEKLY}pdf/")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    last_week = (date.today() - timedelta(days=7)).isoformat()
    assert admin.get(WEEKLY, {"week": last_week}).json()["received"] == 0


@pytest.mark.django_db
def test_operator_sees_only_work_order_sections(logged_in_client):
    operator = logged_in_client(RoleType.OPERATOR)
    dashboard = operator.get(DASHBOARD).json()
    assert dashboard["pending_quotations"] is None and dashboard["week"] is None
    assert dashboard["activity"] is None and dashboard["backup"] is None
    assert dashboard["overdue"] == 0 and dashboard["pending_export"] == 0
    assert operator.get(WEEKLY).status_code == 403


@pytest.mark.django_db
def test_monday_email_goes_to_the_administrators_with_the_pdf(admin, mailoutbox):
    sent = weekly_reports().send_last_week()
    assert sent == 1
    # The notifier sends after commit through Celery; the message is queued for the test outbox.
    from django.db import connection

    for callback in [c for _, c, _ in connection.run_on_commit]:
        callback()
    email = mailoutbox[-1]
    assert email.subject.startswith("Informe semanal de IMSI")
    assert email.attachments[0][0].startswith("IMSI-informe-semanal-")
    assert BytesIO(email.attachments[0][1]).read(4) == b"%PDF"
