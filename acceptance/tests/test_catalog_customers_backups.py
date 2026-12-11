"""Backups (US 1.24), catalog (US 2.3, 2.5) and customers (US 2.16, 2.18)."""

from __future__ import annotations

import re

from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from conftest import api_denied, confirm_dialog, open_menu
from support import Account, Preparation, api_sign_in, call, new_nit, unique_id

scenarios(
    "US_1.24_backup_now.feature",
    "US_2.3_register_product.feature",
    "US_2.5_deactivate_product.feature",
    "US_2.16_register_customer.feature",
    "US_2.18_deactivate_customer.feature",
)


def _names(text: str) -> list[str]:
    return [name.strip().strip('"') for name in re.split(r",| and | or ", text) if name.strip()]


@then("the form is still open")
def form_open(page: Page) -> None:
    expect(page.get_by_role("dialog")).to_be_visible()


@then(parsers.parse("the form has the mandatory fields {names}"))
def mandatory_fields(page: Page, names: str) -> None:
    dialog = page.get_by_role("dialog")
    for name in _names(names):
        expect(dialog.get_by_label(name, exact=True)).to_be_visible()


# --- backups --------------------------------------------------------------------------------------


@when("they run a backup now", target_fixture="backup_name")
def run_backup(page: Page) -> str:
    page.get_by_role("button", name="Respaldar ahora").click()
    confirm_dialog(page, "Generar respaldo")
    notice = page.get_by_text(re.compile(r"Respaldo generado: IMSI-respaldo-\S+\.enc"))
    expect(notice).to_be_visible(timeout=60_000)
    return re.search(r"IMSI-respaldo-\S+\.enc", notice.inner_text()).group(0).rstrip(".")


@then("the new backup is an encrypted file, full or differential, with a verified signature")
def backup_rules(page: Page, backup_name: str) -> None:
    assert backup_name.endswith(".enc"), backup_name  # AES-256-GCM, never a plain dump
    row = page.get_by_role("row").filter(has_text=backup_name)
    expect(row.get_by_text(re.compile(r"^(Completo|Diferencial de .+)$"))).to_be_visible()
    expect(row.get_by_text("Íntegro", exact=True)).to_be_visible()  # SHA-256 checked after writing


@then("the new backup is listed in the inventory")
def backup_listed(page: Page, backup_name: str) -> None:
    expect(page.get_by_role("row").filter(has_text=backup_name)).to_be_visible()


@then("the activity log records the new backup")
def backup_logged(prep: Preparation, backup_name: str) -> None:
    entries = prep.audit_entries(action="BACKUP")
    assert any(backup_name in str(entry) for entry in entries), "no BACKUP entry with the new file"


@then(parsers.parse('the system refuses that they run a backup, with "{text}"'))
def refuses_backup(me: Account) -> None:
    token = api_sign_in(me)
    api_denied(lambda: call("POST", "/backups/", None, token))


# --- catalog ------------------------------------------------------------------------------------------



@given("a quotation requested with that product", target_fixture="quotation")
def quotation_with_product(prep: Preparation, product: dict) -> dict:
    return prep.new_quotation([product])



@when("they open the form to register a product")
def open_product_form(page: Page) -> None:
    open_menu(page, "Catálogo")
    page.get_by_role("button", name="Nuevo producto").click()


@when("they save it with the code and the description empty")
def save_empty_product(page: Page) -> None:
    page.get_by_role("dialog").get_by_role("button", name="Registrar producto").click()


def _register_product(page: Page, code: str, name: str) -> None:
    open_product_form(page)
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Código *").fill(code)
    dialog.get_by_label("Descripción o nombre *").fill(name)
    dialog.get_by_role("button", name="Registrar producto").click()


@when("they register a product with the same code")
def same_code(page: Page, product: dict) -> None:
    _register_product(page, product["code"], "Otro producto sintético")


@when("they register a new product", target_fixture="product")
def register_product(page: Page) -> dict:
    uid = unique_id()
    product = {"code": f"ACP-{uid}", "name": f"Mesa sintética {uid}"}
    _register_product(page, product["code"], product["name"])
    expect(page.get_by_role("dialog")).to_have_count(0)
    return product


def _product_row(page: Page, product: dict):
    return page.get_by_role("row").filter(has_text=product["code"])


@when("they look for the product in the catalog")
def look_for_product(page: Page, product: dict) -> None:
    open_menu(page, "Catálogo")
    page.get_by_role("combobox", name="Código").fill(product["code"])
    page.get_by_role("button", name="Buscar").click()
    expect(_product_row(page, product)).to_be_visible()


@then(parsers.parse('the catalog lists it as "{status}"'))
def catalog_status(page: Page, product: dict, status: str) -> None:
    expect(_product_row(page, product).get_by_text(status, exact=True)).to_be_visible()


@then(parsers.parse('the product has the option "{option}"'))
def product_option(page: Page, product: dict, option: str) -> None:
    expect(_product_row(page, product).get_by_role("button", name=option)).to_be_visible()


@when("they deactivate it")
def deactivate_product(page: Page, product: dict) -> None:
    _product_row(page, product).get_by_role("button", name="Desactivar").click()
    confirm_dialog(page, "Desactivar")
    expect(page.get_by_role("dialog")).to_have_count(0)


@then("the product has no option to delete it")
def no_product_delete(page: Page, product: dict) -> None:
    row = _product_row(page, product)
    expect(row.get_by_role("button")).not_to_have_count(0)
    expect(row.get_by_role("button", name=re.compile("Eliminar|Borrar"))).to_have_count(0)


def _portal_search(page: Page, text: str) -> None:
    page.goto("/cotizar")
    page.get_by_label("Nombre completo *").fill("Solicitante Sintético")
    page.get_by_label("Correo electrónico *").fill("solicitante@example.com")
    page.get_by_label("Teléfono celular *").fill("300 000 0000")
    page.get_by_role("checkbox").check()
    page.get_by_role("button", name="Continuar a productos").click()
    page.get_by_label("Buscar producto").fill(text)


@then("a potential customer can find it in the quotation portal")
def portal_finds(page: Page, product: dict) -> None:
    _portal_search(page, product["name"])
    expect(page.get_by_text(product["name"]).first).to_be_visible()


@then("a potential customer cannot find it in the quotation portal")
def portal_does_not_find(page: Page, product: dict) -> None:
    _portal_search(page, product["name"])
    expect(page.get_by_text(re.compile("No hay productos|No encontramos|Ningún producto"))).to_be_visible()
    expect(page.get_by_text(product["name"])).to_have_count(0)


@when("they open the earlier quotation")
def open_quotation(page: Page, quotation: dict) -> None:
    page.goto(f"/cotizaciones/{quotation['id']}")


@then("the quotation still shows the product")
def quotation_shows_product(page: Page, product: dict) -> None:
    expect(page.get_by_text(product["name"]).first).to_be_visible()


@then('there is no "Nuevo producto" button')
def no_new_product(page: Page) -> None:
    expect(page.get_by_role("heading", name="Catálogo de productos")).to_be_visible()
    expect(page.get_by_role("button", name="Nuevo producto")).to_have_count(0)


@then(parsers.parse('the system refuses that they register a product, with "{text}"'))
def refuses_product(me: Account) -> None:
    token = api_sign_in(me)
    body = {"code": f"ACP-{unique_id()}", "name": "Producto no permitido", "unit_of_measure": "Unidad"}
    api_denied(lambda: call("POST", "/products/", body, token))


@then(parsers.parse('the system refuses that they deactivate the product, with "{text}"'))
def refuses_deactivate(me: Account, product: dict) -> None:
    token = api_sign_in(me)
    api_denied(lambda: call("POST", f"/products/{product['id']}/deactivate/", None, token))


# --- customers ----------------------------------------------------------------------------------------





@when("they open the form to register a customer")
def open_customer_form(page: Page) -> None:
    open_menu(page, "Clientes")
    page.get_by_role("button", name="Registrar cliente").click()


@then(parsers.parse('the form asks for the type of customer "{first}" or "{second}"'))
def customer_types(page: Page, first: str, second: str) -> None:
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_role("radio", name=first)).to_be_visible()
    expect(dialog.get_by_role("radio", name=second)).to_be_visible()


@when("they save the customer form empty")
def save_empty_customer(page: Page) -> None:
    page.get_by_role("dialog").get_by_role("button", name="Registrar cliente").click()


def _fill_customer(page: Page, tax_id: str, name: str, email: str) -> None:
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Razón social *").fill(name)
    dialog.get_by_label("NIT *").fill(tax_id)
    dialog.get_by_label("Dirección (fiscal o de domicilio) *").fill("Calle 1 # 2-3")
    dialog.get_by_label("Teléfono principal *").fill("6010000000")
    dialog.get_by_label("Correo electrónico *").fill(email)
    dialog.get_by_role("button", name="Registrar cliente").click()


@when(parsers.parse('they fill the customer form with the email "{email}"'))
def customer_bad_email(page: Page, email: str) -> None:
    open_customer_form(page)
    _fill_customer(page, new_nit(), f"Colegio Sintético {unique_id()}", email)


@when("they register a customer with the same NIT")
def same_nit(page: Page, customer: dict) -> None:
    open_customer_form(page)
    _fill_customer(page, customer["tax_id"], f"Colegio Repetido {unique_id()}", "compras@example.com")


@when("they register a new customer", target_fixture="customer")
def register_customer(page: Page) -> dict:
    customer = {"tax_id": new_nit(), "name": f"Colegio Sintético {unique_id()}"}
    open_customer_form(page)
    _fill_customer(page, customer["tax_id"], customer["name"], "compras@example.com")
    expect(page.get_by_role("dialog")).to_have_count(0)
    return customer


@then(parsers.parse('the customers list shows it as "{status}"'))
def customer_listed(page: Page, customer: dict, status: str) -> None:
    open_menu(page, "Clientes")
    page.get_by_role("combobox", name="NIT o documento").fill(customer["tax_id"].split("-")[0])
    page.get_by_role("button", name="Buscar").click()
    row = page.get_by_role("row").filter(has_text=customer["name"])
    expect(row.get_by_text(status, exact=True)).to_be_visible()


@when("they open the profile of the customer")
def open_profile(page: Page, customer: dict) -> None:
    page.goto(f"/clientes/{customer['tax_id']}")
    expect(page.get_by_role("heading", name=customer["name"])).to_be_visible()


@then(parsers.parse('the profile has the option "{option}"'))
def profile_option(page: Page, option: str) -> None:
    expect(page.get_by_role("button", name=option)).to_be_visible()


@then(parsers.parse('the profile has no option "{option}"'))
def profile_no_option(page: Page, option: str) -> None:
    expect(page.get_by_role("button", name=option)).to_have_count(0)


@when("they deactivate the customer")
def deactivate_customer(page: Page) -> None:
    page.get_by_role("button", name="Desactivar cliente").click()
    confirm_dialog(page, "Desactivar")
    expect(page.get_by_role("dialog")).to_have_count(0)


@when("they reactivate the customer")
def reactivate_customer(page: Page) -> None:
    page.get_by_role("button", name="Reactivar cliente").click()
    confirm_dialog(page, "Reactivar")
    expect(page.get_by_role("dialog")).to_have_count(0)


@then(parsers.parse('the profile shows the status "{status}"'))
def profile_status(page: Page, status: str) -> None:
    expect(page.get_by_text(status, exact=True).first).to_be_visible()


@then("the profile has no option to delete the customer")
def no_customer_delete(page: Page) -> None:
    expect(page.get_by_role("button", name="Desactivar cliente")).to_be_visible()
    expect(page.get_by_role("button", name=re.compile("Eliminar cliente|Borrar"))).to_have_count(0)


@then("the activity log records the reactivation of the customer")
def reactivation_logged(prep: Preparation, customer: dict) -> None:
    entries = prep.audit_entries(entity_type="Customer", action="STATUS_CHANGED", text=customer["id"])
    assert len(entries) >= 2, entries  # deactivated, then reactivated


@when("they start a work order for that quotation and look for the customer")
def start_work_order(page: Page, quotation: dict, customer: dict) -> None:
    open_menu(page, "Órdenes de trabajo")
    page.get_by_role("button", name="Generar O.T.").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Buscar cotización").fill(quotation["number"])
    dialog.get_by_role("button", name=re.compile(quotation["number"])).click()
    dialog.get_by_label("NIT o documento del cliente").fill(customer["tax_id"])
    dialog.get_by_role("button", name="Buscar").click()


@then("the customer cannot be chosen")
def cannot_choose(page: Page) -> None:
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_text("Inactivo: reactívelo en Clientes para usarlo")).to_be_visible()
    expect(dialog.get_by_role("button", name="Elegir")).to_be_disabled()
