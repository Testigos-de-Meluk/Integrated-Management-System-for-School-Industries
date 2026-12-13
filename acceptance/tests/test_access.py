"""Access and security: US 1.1, 1.3, 1.4, 1.22 and 1.23."""

from __future__ import annotations

import re

from playwright.sync_api import Page, expect
from pytest_bdd import parsers, scenarios, then, when

from conftest import (
    _account_row,
    _menu_names,
    _user_id,
    api_denied,
    fill_credentials,
    row_action,
    ui_sign_in,
)
from support import (
    Account,
    Preparation,
    api_sign_in,
    call,
    current_step,
    totp,
    unique_id,
)

scenarios(
    "US_1.1_log_in.feature",
    "US_1.3_verification_code.feature",
    "US_1.4_roles.feature",
    "US_1.22_temporary_lock.feature",
    "US_1.23_unlock_account.feature",
)

WRONG_PASSWORD = "Incorrecta#1"


# --- login ----------------------------------------------------------------------------------------


@when("someone enters an email address that is not registered")
def unknown_email(page: Page) -> None:
    fill_credentials(page, f"nadie.{unique_id().lower()}@example.com", WRONG_PASSWORD)


@when("they enter their email address with a wrong password")
def wrong_password(page: Page, account: Account) -> None:
    fill_credentials(page, account.email, WRONG_PASSWORD)


@when(parsers.parse("they enter a wrong password {times:d} times"))
def wrong_password_times(page: Page, account: Account, times: int) -> None:
    for _ in range(times):
        fill_credentials(page, account.email, WRONG_PASSWORD)
        expect(page.get_by_role("alert").first).to_be_visible()


@when("someone presses Continuar with the email and password empty")
def empty_login(page: Page) -> None:
    page.goto("/login")
    page.get_by_role("button", name="Continuar").click()


@when(parsers.parse('they open "{path}" before entering the code'))
def open_before_code(page: Page, path: str) -> None:
    expect(page.get_by_label("Código de verificación")).to_be_visible()
    page.goto(path)


@then("the screen shows the pairing of the authenticator app")
def shows_pairing(page: Page) -> None:
    expect(page.get_by_text("Clave para ingresarla manualmente")).to_be_visible()
    expect(page.get_by_role("button", name="Vincular autenticador")).to_be_visible()


# --- verification code ------------------------------------------------------------------------------


def _verify(page: Page, code: str) -> None:
    # Six digits send the code by themselves; a shorter one needs the button.
    page.get_by_label("Código de verificación").fill(code)
    if len(re.sub(r"\D", "", code)) < 6:
        page.get_by_role("button", name="Verificar y entrar").click()


@when("they enter the current code of their authenticator app")
def right_code(page: Page, account: Account) -> None:
    _verify(page, account.next_code())


@when("they enter a wrong code")
def wrong_code(page: Page, account: Account) -> None:
    _verify(page, totp(account.key or "", current_step() + 50))


@when(parsers.parse("they enter a wrong code {times:d} times"))
def wrong_code_times(page: Page, account: Account, times: int) -> None:
    for attempt in range(times):
        _verify(page, totp(account.key or "", current_step() + 50 + attempt))
        expect(page.get_by_role("alert").first).to_be_visible()


@when(parsers.parse('they enter "{text}" as the code'))
def code_as_text(page: Page, text: str) -> None:
    _verify(page, text)


@then(parsers.parse('the code field only kept the digits "{digits}"'))
def code_digits(page: Page, digits: str) -> None:
    expect(page.get_by_label("Código de verificación")).to_have_value(digits)


# --- roles ----------------------------------------------------------------------------------------------


@then(parsers.parse("the menu shows {names}"))
def menu_shows(page: Page, names: str) -> None:
    menu = page.get_by_role("navigation", name="Menú principal")
    for name in _menu_names(names):
        expect(menu.get_by_role("link", name=name, exact=True)).to_be_visible()


@then(parsers.parse("the menu does not show {names}"))
def menu_hides(page: Page, names: str) -> None:
    menu = page.get_by_role("navigation", name="Menú principal")
    expect(menu.get_by_role("link").first).to_be_visible()
    for name in _menu_names(names):
        expect(menu.get_by_role("link", name=name, exact=True)).to_have_count(0)


@then(
    parsers.parse(
        'the system refuses that they open the quotations tray, with "{text}"'
    )
)
def refuses_quotations(me: Account) -> None:
    token = api_sign_in(me)
    api_denied(lambda: call("GET", "/quotations/", None, token))


@when("an Administrador changes their role to Administrador")
def change_role(prep: Preparation, me: Account) -> None:
    prep(
        "PATCH",
        f"/users/{_user_id(prep, me)}/",
        {"full_name": me.name, "job_title": "Cargo sintético", "role": "ADMIN"},
    )


@when("they reload the page")
def reload(page: Page) -> None:
    page.reload()


# --- temporary lock -----------------------------------------------------------------------------------


@when("they sign in correctly and sign out")
def sign_in_and_out(page: Page, account: Account) -> None:
    ui_sign_in(page, account)
    page.get_by_role("button", name="Cerrar sesión").click()
    expect(page.get_by_role("button", name="Continuar")).to_be_visible()


def _entries_about(prep: Preparation, account: Account, action: str) -> list[dict]:
    entries = prep.audit_entries(action=action)
    return [
        entry
        for entry in entries
        if account.email in str(entry) or account.name in str(entry)
    ]


@then('the activity log has a "Bloqueo de cuenta" entry for the account')
def lock_logged(prep: Preparation, account: Account) -> None:
    assert _entries_about(prep, account, "ACCOUNT_LOCKED"), (
        "no ACCOUNT_LOCKED entry for the account"
    )


# --- unlock ------------------------------------------------------------------------------------------


@when("they unlock it")
def unlock(page: Page, account: Account) -> None:
    row_action(page, _account_row(page, account), "Desbloquear")
    page.get_by_role("dialog").get_by_role(
        "button", name="Desbloquear", exact=True
    ).click()
    expect(page.get_by_role("dialog")).to_have_count(0)


@then("the person can enter with their email address and password")
def can_enter(account: Account) -> None:
    login = call(
        "POST", "/auth/login/", {"email": account.email, "password": account.password}
    )
    assert login["step"] in {"ENROLL_AUTHENTICATOR", "VERIFY_CODE"}, login


@then("the activity log records the unlock of the account")
def unlock_logged(prep: Preparation, account: Account) -> None:
    entries = prep.audit_entries(action="UPDATED", text=_user_id(prep, account))
    assert any("Desbloqueo manual de la cuenta" in str(entry) for entry in entries), (
        entries
    )


@then(parsers.parse('the system refuses that they unlock the account, with "{text}"'))
def refuses_unlock(prep: Preparation, me: Account, account: Account) -> None:
    target = _user_id(prep, account)
    token = api_sign_in(me)
    api_denied(lambda: call("POST", f"/users/{target}/unlock/", None, token))
