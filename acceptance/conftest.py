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

ROLES = {
    "Superadministrador": "SUPERADMIN",
    "Administrador": "ADMIN",
    "Operador": "OPERATOR",
}
NO_PERMISSION = "No tiene permisos para realizar esta acción"

expect.set_options(timeout=15_000)


# --- configuration -----------------------------------------------------------------------------------


def pytest_bdd_apply_tag(tag: str, function):
    """@manual scenarios are part of the documentation, checked by people in the alpha sessions."""
    if tag == "manual":
        return pytest.mark.skip(reason="Checked by people in the alpha/beta sessions")(
            function
        )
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
        shown = page.locator("p", has_text="Clave para ingresarla manualmente").locator(
            "xpath=following-sibling::p[1]"
        )
        account.key = re.sub(r"\s", "", shown.inner_text())
        code.fill(account.next_code())
        page.get_by_role("button", name="Vincular autenticador").click()
    else:
        code.fill(account.next_code())  # the sixth digit sends it by itself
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
    # Another person may already be signed in on this browser (a Background): start clean.
    page.context.clear_cookies()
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
            call(
                "POST",
                "/auth/login/",
                {"email": account.email, "password": "Incorrecta#1"},
            )


def _user_id(prep: Preparation, account: Account) -> str:
    results = prep("GET", f"/users/?email={account.email}")["results"]
    return next(r["id"] for r in results if r["email"] == account.email)


@when(parsers.parse('they open "{path}"'))
def open_path(page: Page, path: str) -> None:
    page.goto(path)


@given(parsers.parse('they open the menu "{name}"'))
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


# --- shared steps: lists and filters -------------------------------------------------------------------
#
# Values written as {fixture.field} in a .feature come from the data the scenario prepared, e.g.
# "{product.code}" is the code of the product created by "Given a product of the catalog".

_TOKEN = re.compile(r"\{(\w+)((?:\.\w+)+)\}")


def resolve(text: str, request) -> str:
    """Replaces ``{fixture.field}`` (or ``{fixture.field.subfield}``) by the fixture's value."""

    def value(match: re.Match) -> str:
        holder = request.getfixturevalue(match.group(1))
        for field in match.group(2).strip(".").split("."):
            holder = (
                holder[field] if isinstance(holder, dict) else getattr(holder, field)
            )
        return str(holder)

    return _TOKEN.sub(value, text)


def filter_bar(page: Page):
    return page.locator("form.filter-bar")


@when(parsers.parse('they filter by "{label}" with "{value}"'))
def filter_by(page: Page, request, label: str, value: str) -> None:
    # The control inside the label whose own text is ``label`` (a select's name would include the
    # option chosen, so the accessible name cannot be matched exactly).
    control = (
        filter_bar(page)
        .locator(
            f"xpath=.//label[normalize-space(text()[1])='{label}']//*[self::input or self::select]"
        )
        .first
    )
    text = resolve(value, request)
    if control.evaluate("element => element.tagName") == "SELECT":
        control.select_option(label=text)
    else:
        control.fill(text)


@when("they search")
def search(page: Page) -> None:
    filter_bar(page).get_by_role("button", name="Buscar").click()
    # Wait for the new page of results: checking the rows earlier would read the previous list.
    page.wait_for_load_state("networkidle")


def _rows(page: Page, text: str):
    return page.get_by_role("row").filter(has_text=text)


@then(parsers.parse('the list shows "{text}"'))
def list_shows(page: Page, request, text: str) -> None:
    expect(_rows(page, resolve(text, request)).first).to_be_visible()


@then(parsers.parse('the list does not show "{text}"'))
def list_hides(page: Page, request, text: str) -> None:
    expect(page.get_by_role("row").first).to_be_visible()
    expect(_rows(page, resolve(text, request))).to_have_count(0)


@then(parsers.parse('every row of the list shows "{text}"'))
def every_row(page: Page, request, text: str) -> None:
    rows = page.locator("tbody tr")
    wanted = resolve(text, request)
    # Retried until the list is the filtered one: counting the rows first and then checking each
    # one raced with the refresh (the old list had more rows, or other statuses).
    expect(rows.first).to_contain_text(wanted)
    expect(rows.filter(has_not_text=wanted)).to_have_count(0)


@then(parsers.parse("the list has the columns {names}"))
def list_columns(page: Page, names: str) -> None:
    for name in [
        n.strip().strip('"') for n in re.split(r",| and ", names) if n.strip()
    ]:
        expect(
            page.get_by_role("columnheader", name=name, exact=True).first
        ).to_be_visible()


@then("the list says how many results there are and is paginated")
def paginated(page: Page) -> None:
    expect(
        page.get_by_text(re.compile(r"Mostrando \d+–\d+ de \d+")).first
    ).to_be_visible()


@then(parsers.parse('the row of "{text}" shows "{value}"'))
def row_shows(page: Page, request, text: str, value: str) -> None:
    expect(_rows(page, resolve(text, request)).first).to_contain_text(
        resolve(value, request)
    )


# --- shared steps: moved from the first delivery (used by several stories) ---------------------------


@given("they entered their email address and password")
@when("they enter their email address and password")
def enter_credentials(page: Page, account: Account) -> None:
    fill_credentials(page, account.email, account.password)


@then("they are inside the platform")
def inside(page: Page) -> None:
    expect(page.get_by_role("button", name="Cerrar sesión")).to_be_visible()


def _account_row(page: Page, account: Account):
    return page.get_by_role("row").filter(has_text=account.email)


@given(parsers.parse('they look for the account in "{menu}"'))
@when(parsers.parse('they look for the account in "{menu}"'))
def look_for_account(page: Page, account: Account, menu: str) -> None:
    open_menu(page, menu)
    page.get_by_role("combobox", name="Correo").fill(account.email)
    page.get_by_role("button", name="Buscar").click()
    expect(_account_row(page, account)).to_be_visible()


@then(parsers.parse('the account is marked "{label}"'))
def marked(page: Page, account: Account, label: str) -> None:
    expect(_account_row(page, account).get_by_text(label, exact=True)).to_be_visible()


@then(parsers.parse('the account is no longer marked "{label}"'))
def not_marked(page: Page, account: Account, label: str) -> None:
    expect(_account_row(page, account).get_by_text(label, exact=True)).to_have_count(0)


@given("they open the form to create an account")
@when("they open the form to create an account")
def open_create_account(page: Page) -> None:
    open_menu(page, "Cuentas y permisos")
    page.get_by_role("button", name="Crear cuenta").click()


@then(parsers.parse("the role options are exactly {names}"))
def role_options(page: Page, names: str) -> None:
    options = page.get_by_role("dialog").get_by_label("Rol *").locator("option")
    texts = [text.strip() for text in options.all_inner_texts()]
    assert texts == _menu_names(names), texts


def _menu_names(text: str) -> list[str]:
    return [
        name.strip().strip('"')
        for name in text.replace(" and ", ", ").replace(" or ", ", ").split(",")
    ]


@then("the screen asks for the 6-digit code of the authenticator app")
def asks_code(page: Page) -> None:
    expect(page.get_by_label("Código de verificación")).to_be_visible()
    expect(page.get_by_role("button", name="Verificar y entrar")).to_be_visible()


def _names(text: str) -> list[str]:
    return [
        name.strip().strip('"')
        for name in re.split(r",| and | or ", text)
        if name.strip()
    ]


@then("the form is still open")
def form_open(page: Page) -> None:
    expect(page.get_by_role("dialog")).to_be_visible()


@then(parsers.parse("the form has the mandatory fields {names}"))
def mandatory_fields(page: Page, names: str) -> None:
    dialog = page.get_by_role("dialog")
    for name in _names(names):
        expect(dialog.get_by_label(name, exact=True)).to_be_visible()


# --- shared data: dates and backups --------------------------------------------------------------------


@pytest.fixture
def today() -> dict:
    from support import bogota_date

    return {"iso": bogota_date(0), "yesterday": bogota_date(-1)}


@given("a backup was generated", target_fixture="backup")
def a_backup(prep: Preparation) -> dict:
    return prep("POST", "/backups/")


@given(parsers.parse("someone failed to sign in with that account"))
def failed_login(account: Account) -> None:
    with pytest.raises(ApiError):
        call(
            "POST", "/auth/login/", {"email": account.email, "password": "Incorrecta#1"}
        )


# --- shared data: quotations with dispatch history -------------------------------------------------------


@given("a quotation requested with that product", target_fixture="quotation")
def quotation_with_product(prep: Preparation, product: dict, world: dict) -> dict:
    world["product"] = product
    quotation = prep.new_quotation([product])
    return {**quotation, **prep("GET", f"/quotations/{quotation['id']}/")}


@given("a product with 3 real dispatches", target_fixture="product")
def product_with_dispatches(prep: Preparation, world: dict) -> dict:
    """Three quotations of 40 units, approved, turned into O.T.s, exported and dispatched today."""
    from support import bogota_date

    product = prep.new_product("Pupitre con historial")
    customer = prep.new_customer()
    orders = []
    for _ in range(3):
        quotation = prep.new_quotation([product])
        prep.approve(quotation)
        orders.append(prep.new_work_order(quotation, customer))
    prep(
        "POST",
        "/accounting-export/batches/",
        {"work_order_ids": [o["id"] for o in orders]},
    )
    for order in orders:
        prep(
            "POST",
            f"/work-orders/{order['id']}/reconcile/",
            {"actual_dispatch_date": bogota_date(0)},
        )
    world["product"] = product
    return product


# --- row actions: a visible button, or an item of the row menu (⋮) -------------------------------------

_ACTION_ALIASES = {"Contraseña": "Cambiar contraseña"}


def _menu_item(page: Page, name: str):
    wanted = _ACTION_ALIASES.get(name, name)
    return page.get_by_role("menuitem", name=re.compile(rf"^{re.escape(wanted)}…?$"))


def row_action(page: Page, row, name: str) -> None:
    """Runs a row action wherever the screen put it: a visible button or the row menu (⋮)."""
    button = row.get_by_role("button", name=name, exact=True)
    if button.count():
        button.click()
        return
    row.get_by_role("button", name=re.compile("^Más acciones de ")).click()
    _menu_item(page, name).click()


def expect_row_offers(page: Page, row, name: str) -> None:
    """The row offers the action, as a visible button or in its menu (then closed again)."""
    expect(row).to_be_visible()
    if row.get_by_role("button", name=name, exact=True).count():
        expect(row.get_by_role("button", name=name, exact=True)).to_be_enabled()
        return
    row.get_by_role("button", name=re.compile("^Más acciones de ")).click()
    expect(_menu_item(page, name)).to_be_enabled()
    page.keyboard.press("Escape")
