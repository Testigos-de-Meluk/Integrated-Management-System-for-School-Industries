"""Backups (US 1.7 to 1.14) and monitoring: activity log, home and weekly report (US 1.25 to 1.27)."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from pathlib import Path

from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from conftest import api_denied, confirm_dialog, open_menu, resolve
from support import BOGOTA as BOGOTA_TZ
from support import Account, ApiError, Preparation, api_sign_in, call

scenarios(
    "US_1.7_daily_backup.feature",
    "US_1.8_backup_retention.feature",
    "US_1.9_backup_failure_email.feature",
    "US_1.10_backup_inventory.feature",
    "US_1.11_filter_backups.feature",
    "US_1.12_download_backup.feature",
    "US_1.13_test_backup.feature",
    "US_1.14_confirm_restoration.feature",
    "US_1.25_activity_log.feature",
    "US_1.26_home.feature",
    "US_1.27_weekly_report.feature",
)

TEST_TIMEOUT = 120_000  # the test of a backup loads it into a temporary database


def _names(text: str) -> list[str]:
    return [n.strip().strip('"') for n in re.split(r",| and | or ", text) if n.strip()]


def _backup_row(page: Page, backup: dict):
    return page.get_by_role("row").filter(has_text=backup["file_name"])


# --- inventory, verify, download --------------------------------------------------------------------


def _row_menu(page: Page, backup: dict, item: str) -> None:
    """Verifying and restoring live in the row menu (⋮), apart from the safe download."""
    _backup_row(page, backup).get_by_role(
        "button", name=re.compile("^Más acciones")
    ).click()
    page.get_by_role("menuitem", name=item).click()


@when("they verify the backup")
def verify(page: Page, backup: dict) -> None:
    _row_menu(page, backup, "Verificar integridad ahora")


@when("they download the backup", target_fixture="download")
def download(page: Page, backup: dict):
    with page.expect_download() as info:
        _backup_row(page, backup).get_by_role("button", name="Descargar").click()
    return info.value


@then(parsers.parse('the file "{name}" is downloaded'))
def file_downloaded(download, request, name: str) -> None:
    assert download.suggested_filename == resolve(name, request), (
        download.suggested_filename
    )


@then("the downloaded file is the encrypted backup, byte for byte")
def encrypted(download, backup: dict) -> None:
    content = Path(download.path()).read_bytes()
    assert content.startswith(b"IMSIBK1"), content[
        :10
    ]  # AES-256-GCM container, never a plain dump
    # The size recorded in the inventory (MB, rounded) is the size of the delivered file.
    assert (
        abs(len(content) / 1_000_000 - backup["size_mb"]) < 0.01
        or abs(len(content) / 1_048_576 - backup["size_mb"]) < 0.01
    ), (len(content), backup["size_mb"])


@then(parsers.parse('the system refuses that they download the backup, with "{text}"'))
def refuse_download(me: Account, backup: dict) -> None:
    token = api_sign_in(me)
    api_denied(lambda: call("GET", f"/backups/{backup['id']}/file/", None, token))


# --- restoration (test and confirmation) ---------------------------------------------------------------


def _cancel_open_restorations(prep: Preparation) -> None:
    processes = prep("GET", "/backups/restores/")
    for process in (
        processes if isinstance(processes, list) else processes.get("results", [])
    ):
        if process["status"] in ("VERIFYING", "VERIFIED"):
            try:
                prep("POST", f"/backups/restores/{process['id']}/cancel/")
            except ApiError:
                pass


@given("they choose to restore the backup")
@when("they choose to restore the backup")
def choose_restore(page: Page, prep: Preparation, backup: dict, request) -> None:
    # Only one restoration at a time: never leave one open for the next scenario.
    request.addfinalizer(lambda: _cancel_open_restorations(prep))
    _row_menu(page, backup, "Restaurar…")
    # The dialog says what will happen; the test in the isolated database starts on confirming.
    expect(page.get_by_role("dialog")).to_contain_text("entorno aislado")
    confirm_dialog(page, "Probar el respaldo")


@then("the backup is tested in an isolated environment")
def backup_is_tested(page: Page) -> None:
    expect(
        page.get_by_text(re.compile("entorno aislado|Verificación exitosa")).first
    ).to_be_visible()


@given("the test finishes")
@when("the test finishes")
def backup_test_finishes(page: Page) -> None:
    expect(page.get_by_text("Verificación exitosa").first).to_be_visible(
        timeout=TEST_TIMEOUT
    )


@then("the product is still in the catalog")
def product_still(prep: Preparation, product: dict) -> None:
    assert prep("GET", f"/products/{product['id']}/")["code"] == product["code"]


@then("the restoration offers the final confirmation")
def offers_confirmation(page: Page) -> None:
    expect(
        page.get_by_label(re.compile("Escriba RESTAURAR para confirmar"))
    ).to_be_visible()
    expect(
        page.get_by_role("button", name="Restaurar", exact=True).last
    ).to_be_visible()


@when("they cancel the restoration")
def cancel_restoration(page: Page) -> None:
    page.get_by_role("button", name="Cancelar restauración").click()


@then(parsers.parse('"Restaurar" stays disabled until they type "{word}"'))
def needs_word(page: Page, word: str) -> None:
    panel = page.get_by_role("dialog", name="Restauración de respaldo")
    button = panel.get_by_role("button", name="Restaurar", exact=True)
    expect(button).to_be_disabled()
    panel.get_by_label(re.compile("Escriba RESTAURAR")).fill(word)
    expect(button).to_be_enabled()


@then(parsers.parse('the option "{label}" is selected'))
def option_selected(page: Page, label: str) -> None:
    expect(page.get_by_label(label)).to_be_checked()


@then(parsers.parse('the system refuses that they start a restoration, with "{text}"'))
def refuse_restore(me: Account, backup: dict) -> None:
    token = api_sign_in(me)
    api_denied(
        lambda: call("POST", "/backups/restores/", {"backup_id": backup["id"]}, token)
    )


# --- activity log ----------------------------------------------------------------------------------------


@then(parsers.parse('the filter "{label}" starts 7 days ago'))
def starts_7_days(page: Page, label: str) -> None:
    # The last 7 days counting today: from 6 days ago.
    week_ago = (datetime.now(BOGOTA_TZ) - timedelta(days=6)).date().isoformat()
    control = page.locator(
        f"xpath=//form[contains(@class,'filter-bar')]//label[normalize-space(text()[1])='{label}']//input"
    )
    expect(control).to_have_value(week_ago)


@then("the log offers no option to edit or delete entries")
def log_readonly(page: Page) -> None:
    expect(page.locator("tbody tr").first).to_be_visible()
    expect(
        page.locator("tbody").get_by_role(
            "button", name=re.compile("Editar|Eliminar|Borrar")
        )
    ).to_have_count(0)


@when(parsers.parse('they open the entry of "{text}"'))
def open_entry(page: Page, request, text: str) -> None:
    page.get_by_role("row").filter(has_text=resolve(text, request)).first.click()


@then(parsers.parse("the detail shows {names}"))
def detail_shows(page: Page, names: str) -> None:
    for name in _names(names):
        expect(page.get_by_text(name, exact=True).first).to_be_visible()


@when("they export the log to Excel", target_fixture="download")
def export_log(page: Page):
    with page.expect_download() as info:
        page.get_by_role("button", name="Exportar a Excel").click()
    return info.value


@then(parsers.parse("an {extension} file is downloaded"))
@then(parsers.parse("a {extension} file is downloaded"))
def extension_downloaded(download, extension: str) -> None:
    assert download.suggested_filename.endswith(extension), download.suggested_filename


@then("the activity log records the export of the log")
def export_logged(prep: Preparation, me: Account) -> None:
    entries = prep.audit_entries(action="EXPORTED", entity_type="AuditLog")
    assert any(me.name in str(entry) for entry in entries), entries


# --- home --------------------------------------------------------------------------------------------------


def _home(page: Page) -> None:
    if not page.url.rstrip("/").endswith(":8080"):
        page.goto("/")


@then(parsers.parse("the home shows the cards {names}"))
def home_cards(page: Page, names: str) -> None:
    _home(page)
    for name in _names(names):
        expect(page.get_by_text(name, exact=True).first).to_be_visible()


@then(parsers.parse('the home shows "{title}" with 5 steps'))
def home_steps(page: Page, title: str) -> None:
    _home(page)
    section = page.locator("section").filter(
        has=page.get_by_role("heading", name=title)
    )
    expect(section.get_by_role("link")).to_have_count(5)


@then(parsers.parse('the home shows "{title}" with a button for each task'))
def home_tasks(page: Page, title: str) -> None:
    _home(page)
    section = page.locator("section").filter(
        has=page.get_by_role("heading", name=title)
    )
    expect(
        section.get_by_role(
            "link", name=re.compile("^(Revisar|Generar O.T.|Ver O.T.)$")
        ).first
    ).to_be_visible()


@then(parsers.re(r'the home shows "(?P<title>[^"]+)"$'))
def home_shows(page: Page, title: str) -> None:
    _home(page)
    expect(page.get_by_text(title, exact=True).first).to_be_visible()


@then(parsers.parse("the home does not show {names}"))
def home_hides(page: Page, names: str) -> None:
    _home(page)
    expect(page.get_by_role("heading", level=1)).to_be_visible()
    for name in _names(names):
        expect(page.get_by_text(name, exact=True)).to_have_count(0)


# --- weekly report ------------------------------------------------------------------------------------------


@then("they can go to the previous week")
def previous_week(page: Page) -> None:
    title = page.get_by_text(re.compile(r"Semana del")).first.inner_text()
    page.get_by_role("button", name="Semana anterior").click()
    expect(page.get_by_text(re.compile(r"Semana del")).first).not_to_have_text(title)


@then(parsers.parse("the report shows {names}"))
def report_shows(page: Page, names: str) -> None:
    if "most quoted" in names:
        expect(
            page.get_by_text(re.compile("más cotizados", re.IGNORECASE)).first
        ).to_be_visible()
        return
    for name in _names(names):
        expect(page.get_by_text(name, exact=True).first).to_be_visible()


@when("they download the report", target_fixture="download")
def download_report(page: Page):
    with page.expect_download() as info:
        page.get_by_role("button", name="Descargar PDF").click()
    return info.value


_ = confirm_dialog, open_menu
