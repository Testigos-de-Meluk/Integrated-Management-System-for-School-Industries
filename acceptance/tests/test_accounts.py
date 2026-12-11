"""Accounts and sessions: US 1.2, 1.5, 1.6, 1.15 to 1.21."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Browser, Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from conftest import (
    _account_row,
    _user_id,
    confirm_dialog,
    fill_credentials,
    open_menu,
    resolve,
    ui_sign_in,
)
from support import (
    Account,
    ApiError,
    Preparation,
    api_sign_in,
    call,
    current_step,
    totp,
    unique_id,
    wait_for_email,
)

scenarios(
    "US_1.2_link_authenticator.feature",
    "US_1.5_single_session.feature",
    "US_1.6_inactivity.feature",
    "US_1.15_list_accounts.feature",
    "US_1.16_filter_accounts.feature",
    "US_1.17_register_account.feature",
    "US_1.18_modify_account.feature",
    "US_1.19_change_password.feature",
    "US_1.20_deactivate_account.feature",
    "US_1.21_reactivate_account.feature",
)

POLICY = "Mínimo 8 caracteres"


def _second_page(browser: Browser, base_url: str) -> Page:
    context = browser.new_context(
        base_url=base_url, viewport={"width": 1349, "height": 633}, locale="es-CO"
    )
    return context.new_page()


# --- US 1.2 pairing --------------------------------------------------------------------------------------


def _shown_key(page: Page) -> str:
    shown = page.locator("p", has_text="Clave para ingresarla manualmente").locator(
        "xpath=following-sibling::p[1]"
    )
    return re.sub(r"\s", "", shown.inner_text())


@then("the pairing shows the QR code, the key in text and its validity of 5 minutes")
def pairing_shown(page: Page) -> None:
    expect(
        page.get_by_role(
            "img", name="Código QR para vincular la aplicación autenticadora"
        )
    ).to_be_visible()
    assert len(_shown_key(page)) >= 16
    expect(page.get_by_text(re.compile(r"Vigencia: [45]:\d\d"))).to_be_visible()


@when("they enter the code of the app they just linked")
def link_right(page: Page, account: Account) -> None:
    account.key = _shown_key(page)
    page.get_by_label("Código de verificación").fill(account.next_code())
    page.get_by_role("button", name="Vincular autenticador").click()


@then("the next login asks for the 6-digit code")
def next_login_code(account: Account) -> None:
    login = call(
        "POST", "/auth/login/", {"email": account.email, "password": account.password}
    )
    assert login["step"] == "VERIFY_CODE", login


@when("they enter a wrong pairing code")
def link_wrong(page: Page, account: Account) -> None:
    account.key = _shown_key(page)
    page.get_by_label("Código de verificación").fill(
        totp(account.key, current_step() + 50)
    )
    page.get_by_role("button", name="Vincular autenticador").click()


@then("they can still link the app with the right code")
def link_retry(page: Page, account: Account) -> None:
    page.get_by_label("Código de verificación").fill(account.next_code())
    page.get_by_role("button", name="Vincular autenticador").click()
    expect(page.get_by_role("button", name="Cerrar sesión")).to_be_visible()


@then("the system refuses to start a new pairing for the account")
def no_new_pairing(account: Account) -> None:
    login = call(
        "POST", "/auth/login/", {"email": account.email, "password": account.password}
    )
    assert login["step"] == "VERIFY_CODE", login
    with pytest.raises(ApiError) as refused:
        call("POST", "/auth/enrollment/", {"pre_auth_token": login["pre_auth_token"]})
    assert refused.value.status in (400, 401, 403, 409), refused.value


# --- US 1.5 single session ----------------------------------------------------------------------------


@when("the same account signs in on another computer")
def other_computer(browser: Browser, base_url: str, me: Account) -> None:
    other = _second_page(browser, base_url)
    ui_sign_in(other, me)
    other.context.close()


@when(parsers.parse('the first computer opens the menu "{name}"'))
def first_computer(page: Page, name: str) -> None:
    open_menu(page, name)


@then("after a second login the tokens of the first session are refused")
def first_tokens_refused(account: Account) -> None:
    first = api_sign_in(account)
    call("GET", "/auth/me/", None, first)
    api_sign_in(account)
    with pytest.raises(ApiError) as refused:
        call("GET", "/auth/me/", None, first)
    assert refused.value.status == 401, refused.value


# --- US 1.15, 1.16 list and filters -------------------------------------------------------------------


@then(parsers.parse('the screen offers "{name}"'))
def screen_offers(page: Page, name: str) -> None:
    expect(page.get_by_role("button", name=name, exact=True)).to_be_visible()


@then(parsers.parse('the row of the account offers "{first}" and "{second}"'))
def row_offers_two(page: Page, account: Account, first: str, second: str) -> None:
    for name in (first, second):
        expect(
            _account_row(page, account).get_by_role("button", name=name, exact=True)
        ).to_be_visible()


@then(parsers.re(r'the row of the account offers "(?P<name>[^"]+)"$'))
def row_offers(page: Page, account: Account, name: str) -> None:
    expect(
        _account_row(page, account).get_by_role("button", name=name, exact=True)
    ).to_be_visible()


# --- US 1.17 register -----------------------------------------------------------------------------------


def _dialog(page: Page):
    return page.get_by_role("dialog")


@then("the form offers to generate the password or enter it manually")
def password_options(page: Page) -> None:
    expect(
        _dialog(page).get_by_label(
            re.compile("Generarla automáticamente|Generar una contraseña nueva")
        )
    ).to_be_visible()
    expect(_dialog(page).get_by_label("Ingresarla manualmente")).to_be_visible()


@when(parsers.parse('they press "{name}" in the form'))
def press_in_form(page: Page, name: str) -> None:
    _dialog(page).get_by_role("button", name=name, exact=True).click()


def _fill_account(page: Page, email: str, password: str | None = None) -> dict:
    uid = unique_id()
    data = {"name": f"Persona Sintética {uid}", "email": email}
    dialog = _dialog(page)
    dialog.get_by_label("Nombre completo *").fill(data["name"])
    dialog.get_by_label("Correo electrónico *").fill(email)
    dialog.get_by_label("Cargo *").fill("Auxiliar sintético")
    dialog.get_by_label("Rol *").select_option(label="Operador")
    if password is not None:
        dialog.get_by_label("Ingresarla manualmente").check()
        dialog.get_by_label("Contraseña", exact=True).fill(password)
    dialog.get_by_role("button", name="Crear cuenta").click()
    return data


@when(parsers.parse('they fill the account form with the email "{email}"'))
def account_email(page: Page, request, email: str) -> None:
    _fill_account(page, resolve(email, request))


@when(parsers.parse('they fill the account form with the manual password "{password}"'))
def account_password(page: Page, password: str) -> None:
    _fill_account(page, f"nueva.{unique_id().lower()}@example.com", password)


@then(parsers.parse('the password is marked invalid with the policy "{text}"'))
def password_invalid(page: Page, text: str) -> None:
    field = _dialog(page).get_by_label(re.compile(r"^(Nueva )?[Cc]ontraseña$"))
    expect(field).to_have_attribute("aria-invalid", "true")
    expect(field).to_have_accessible_description(re.compile(text))


@when("they create an account with a generated password", target_fixture="created")
def create_generated(page: Page) -> dict:
    data = _fill_account(page, f"nueva.{unique_id().lower()}@example.com")
    expect(_dialog(page)).to_have_count(0)
    return data


def _password_from_email(subject: str, email: str) -> str:
    message = wait_for_email(subject, email)
    text = call_mailpit(message["ID"])
    found = re.search(r"(?i)contraseña[^:\n]*:\s*(\S+)", text)
    assert found, "no password in the email"
    return found.group(1)


def call_mailpit(message_id: str) -> str:
    import json
    import urllib.request

    with urllib.request.urlopen(
        f"http://mailpit:8025/api/v1/message/{message_id}", timeout=10
    ) as response:  # nosec B310
        return json.loads(response.read())["Text"]


@then("the new user can sign in with the password from the email")
def new_user_signs_in(created: dict) -> None:
    password = _password_from_email("IMSI · Tu cuenta de acceso", created["email"])
    login = call(
        "POST", "/auth/login/", {"email": created["email"], "password": password}
    )
    assert login["step"] == "ENROLL_AUTHENTICATOR", login


@then(parsers.parse('the accounts list shows it as "{status}"'))
def accounts_list_status(page: Page, created: dict, status: str) -> None:
    open_menu(page, "Cuentas y permisos")
    page.get_by_role("combobox", name="Correo").fill(created["email"])
    page.get_by_role("button", name="Buscar").click()
    expect(
        page.get_by_role("row")
        .filter(has_text=created["email"])
        .get_by_text(status, exact=True)
    ).to_be_visible()


@then(parsers.parse('the new user receives the email "{subject}"'))
def new_user_email(created: dict, subject: str) -> None:
    wait_for_email(subject, created["email"])


# --- US 1.18 modify -------------------------------------------------------------------------------------


@given("they open the account to edit it")
@when("they open the account to edit it")
def open_edit(page: Page, account: Account) -> None:
    _account_row(page, account).get_by_role("button", name="Editar").click()
    expect(_dialog(page)).to_be_visible()


@then("the edit form shows the name and position of the account")
def edit_prefilled(page: Page, account: Account) -> None:
    expect(_dialog(page).get_by_label("Nombre completo *")).to_have_value(account.name)
    expect(_dialog(page).get_by_label("Cargo *")).to_have_value("Cargo sintético")


@then(parsers.parse("the fields {names} can be edited"))
def fields_editable(page: Page, names: str) -> None:
    for name in [
        n.strip().strip('"') for n in re.split(r",| and ", names) if n.strip()
    ]:
        expect(_dialog(page).get_by_label(name, exact=True)).to_be_editable()


@then("the email is shown but cannot be edited")
def email_readonly(page: Page, account: Account) -> None:
    email = _dialog(page).get_by_label("Correo electrónico", exact=True)
    expect(email).to_have_value(account.email)
    expect(email).not_to_be_editable()


@when("they empty the name and save")
def empty_name(page: Page) -> None:
    _dialog(page).get_by_label("Nombre completo *").fill("")
    _dialog(page).get_by_role("button", name="Guardar cambios").click()


@when(parsers.parse('they change the position to "{position}" and save'))
def change_position(page: Page, position: str) -> None:
    _dialog(page).get_by_label("Cargo *").fill(position)
    _dialog(page).get_by_role("button", name="Guardar cambios").click()
    expect(_dialog(page)).to_have_count(0)


@when(parsers.parse('they change the role to "{role}" and save'))
def change_role_ui(page: Page, role: str) -> None:
    _dialog(page).get_by_label("Rol *").select_option(label=role)
    _dialog(page).get_by_role("button", name="Guardar cambios").click()
    expect(_dialog(page)).to_have_count(0)


@then("the account can open the quotations tray")
def can_open_quotations(account: Account) -> None:
    token = api_sign_in(account)
    call("GET", "/quotations/", None, token)


@then("the system keeps the original email if someone tries to change it")
def email_kept(prep: Preparation, account: Account) -> None:
    user = _user_id(prep, account)
    body = {
        "full_name": account.name,
        "job_title": "Cargo sintético",
        "role": "OPERATOR",
        "email": "otro@example.com",
    }
    try:
        prep("PATCH", f"/users/{user}/", body)
    except ApiError:
        pass
    assert prep("GET", f"/users/{user}/")["email"] == account.email


# --- US 1.19 password ------------------------------------------------------------------------------------


@given("they open the password of the account")
def open_password(page: Page, account: Account) -> None:
    _account_row(page, account).get_by_role("button", name="Contraseña").click()
    expect(_dialog(page)).to_be_visible()


@when(parsers.parse('they choose to enter the password manually with "{password}"'))
def manual_password(page: Page, password: str) -> None:
    _dialog(page).get_by_label("Ingresarla manualmente").check()
    _dialog(page).get_by_label("Nueva contraseña").fill(password)
    _dialog(page).get_by_role("button", name="Cambiar contraseña").click()


@when("they confirm a generated password")
def generated_password(page: Page) -> None:
    _dialog(page).get_by_role("button", name="Cambiar contraseña").click()
    expect(_dialog(page)).to_have_count(0)


@then("the user can sign in with the password from the email")
def user_signs_in_new(account: Account) -> None:
    password = _password_from_email(
        "IMSI · Tu contraseña fue actualizada", account.email
    )
    login = call("POST", "/auth/login/", {"email": account.email, "password": password})
    assert login["step"] in ("ENROLL_AUTHENTICATOR", "VERIFY_CODE"), login


@then(parsers.parse('the user receives the email "{subject}"'))
def user_email(account: Account, subject: str) -> None:
    wait_for_email(subject, account.email)


# --- US 1.20, 1.21 deactivate and reactivate ----------------------------------------------------------------


@given("the account is signed in on another computer", target_fixture="other")
def account_elsewhere(browser: Browser, base_url: str, account: Account) -> Page:
    other = _second_page(browser, base_url)
    ui_sign_in(other, account)
    return other


@when("they deactivate the account")
def deactivate_account(page: Page, account: Account) -> None:
    _account_row(page, account).get_by_role("button", name="Desactivar").click()
    confirm_dialog(page, "Desactivar")
    expect(_dialog(page)).to_have_count(0)


@when("they reactivate the account")
def reactivate_account(page: Page, account: Account) -> None:
    _account_row(page, account).get_by_role("button", name="Reactivar").click()
    confirm_dialog(page, "Reactivar")
    expect(_dialog(page)).to_have_count(0)


@then("the other computer is sent to the login screen")
def other_logged_out(other: Page) -> None:
    open_menu(other, "Clientes")
    expect(other).to_have_url(re.compile(r"/login"))
    other.context.close()


@then(parsers.parse('the person gets "{text}" when signing in'))
def person_denied(browser: Browser, base_url: str, account: Account, text: str) -> None:
    other = _second_page(browser, base_url)
    fill_credentials(other, account.email, account.password)
    expect(other.get_by_text(text).first).to_be_visible()
    other.context.close()


@then("the person is asked for the 6-digit code when signing in")
def person_asked_code(browser: Browser, base_url: str, account: Account) -> None:
    other = _second_page(browser, base_url)
    fill_credentials(other, account.email, account.password)
    expect(other.get_by_label("Código de verificación")).to_be_visible()
    expect(other.get_by_role("button", name="Verificar y entrar")).to_be_visible()
    other.context.close()
