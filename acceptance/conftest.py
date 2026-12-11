"""Fixtures and the steps shared by every feature (see acceptance/README.md).

Steps are written in business language: who does what and what the person sees. The API is only
used to prepare data, to sign in a second person, or for a criterion that is not visible on screen
(an operation forbidden to a role, an entry of the activity log).
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, then, when

from support import Account, ApiError, Preparation, api_sign_in, call

ROLES = {"Superadministrador": "SUPERADMIN", "Administrador": "ADMIN", "Operador": "OPERATOR"}
NO_PERMISSION = "No tiene permisos para realizar esta acción"

expect.set_options(timeout=15_000)


# --- configuration -----------------------------------------------------------------------------------


def pytest_bdd_apply_tag(tag: str, function):
    """@manual scenarios are part of the documentation, checked by people in the alpha sessions."""
    if tag == "manual":
        return pytest.mark.skip(reason="Checked by people in the alpha/beta sessions")(function)
    return None


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    # What the company's screens leave (NFR-03-01), in Spanish and in Bogotá time.
    return {
        **browser_context_args,
        "viewport": {"width": 1349, "height": 633},
        "locale": "es-CO",
        "timezone_id": "America/Bogota",
        "accept_downloads": True,
    }


@pytest.fixture(scope="session")
def prep() -> Preparation:
    return Preparation()


@pytest.fixture
def world() -> dict:
    """What a scenario remembers between its steps."""
    return {}


@pytest.fixture(autouse=True)
def _timeouts(page: Page):
    page.set_default_timeout(15_000)


# --- browser helpers ---------------------------------------------------------------------------------


def fill_credentials(page: Page, email: str, password: str) -> None:
    page.goto("/login")
    page.get_by_label("Correo electrónico").fill(email)
    page.get_by_label("Contraseña", exact=True).fill(password)
    page.get_by_role("button", name="Continuar").click()


def ui_sign_in(page: Page, account: Account) -> None:
    """The real login. The first access links the authenticator; the next ones ask for a new code."""
    fill_credentials(page, account.email, account.password)
    code = page.get_by_label("Código de verificación")
    expect(code).to_be_visible()
    if account.key is None:
        shown = page.locator("p", has_text="Clave para ingresarla manualmente").locator("xpath=following-sibling::p[1]")
        account.key = re.sub(r"\s", "", shown.inner_text())
        code.fill(account.next_code())
        page.get_by_role("button", name="Vincular autenticador").click()
    else:
        code.fill(account.next_code())
        page.get_by_role("button", name="Verificar y entrar").click()
    expect(page.get_by_role("button", name="Cerrar sesión")).to_be_visible()


def open_menu(page: Page, name: str) -> None:
    page.get_by_role("navigation").get_by_role("link", name=name, exact=True).click()


def confirm_dialog(page: Page, button: str) -> None:
    page.get_by_role("dialog").get_by_role("button", name=button, exact=True).click()


# --- shared steps: people ------------------------------------------------------------------------------


@given(parsers.parse("an active {role} account"), target_fixture="account")
def active_account(prep: Preparation, role: str) -> Account:
    return prep.new_account(ROLES[role])


@given(parsers.parse("the {role} is signed in"), target_fixture="me")
def signed_in(page: Page, prep: Preparation, role: str) -> Account:
    account = prep.new_account(ROLES[role])
    ui_sign_in(page, account)
    return account


@given("the account has already linked its authenticator app")
def already_linked(account: Account) -> None:
    api_sign_in(account)


@given("the account was deactivated by an Administrador")
def deactivated(prep: Preparation, account: Account) -> None:
    user = _user_id(prep, account)
    prep("POST", f"/users/{user}/deactivate/")


@given("the account was locked after 3 failed attempts")
def locked(account: Account) -> None:
    for _ in range(3):
        with pytest.raises(ApiError):
            call("POST", "/auth/login/", {"email": account.email, "password": "Incorrecta#1"})


def _user_id(prep: Preparation, account: Account) -> str:
    results = prep("GET", f"/users/?email={account.email}")["results"]
    return next(r["id"] for r in results if r["email"] == account.email)


@when(parsers.parse('they open "{path}"'))
def open_path(page: Page, path: str) -> None:
    page.goto(path)


@when(parsers.parse('they open the menu "{name}"'))
def menu(page: Page, name: str) -> None:
    open_menu(page, name)


# --- shared steps: synthetic data ----------------------------------------------------------------------


@given("a product of the catalog", target_fixture="product")
def a_product(prep: Preparation) -> dict:
    return prep.new_product()


@given("the product was deactivated")
def product_deactivated(prep: Preparation, product: dict) -> None:
    prep("POST", f"/products/{product['id']}/deactivate/")


@given("a customer registered with a NIT", target_fixture="customer")
def a_customer(prep: Preparation) -> dict:
    return prep.new_customer()


@given("the customer was deactivated")
def customer_deactivated(prep: Preparation, customer: dict) -> None:
    prep("POST", f"/customers/{customer['id']}/deactivate/")


@given("an approved quotation without a customer", target_fixture="quotation")
def approved_quotation(prep: Preparation) -> dict:
    quotation = prep.new_quotation([prep.new_product()])
    prep.approve(quotation)
    return quotation


# --- shared steps: what the person sees -------------------------------------------------------------------


@then(parsers.parse('the message "{text}" is shown'))
def message_shown(page: Page, text: str) -> None:
    expect(page.get_by_text(text, exact=False).first).to_be_visible()


@then(parsers.parse('the screen says "{text}"'))
def screen_says(page: Page, text: str) -> None:
    expect(page.get_by_text(text, exact=False).first).to_be_visible()


@then("the login screen is shown")
def login_shown(page: Page) -> None:
    expect(page).to_have_url(re.compile(r"/login"))
    expect(page.get_by_role("button", name="Continuar")).to_be_visible()


@then(parsers.parse('the system denies it with the message "{text}"'))
def denied_on_screen(page: Page, text: str) -> None:
    expect(page.get_by_text(text).first).to_be_visible()


def api_denied(operation) -> None:
    """For a criterion about an operation forbidden to a role: the server must refuse it."""
    with pytest.raises(ApiError) as refused:
        operation()
    assert refused.value.status == 403, refused.value
    assert NO_PERMISSION in refused.value.body.get("detail", ""), refused.value.body
