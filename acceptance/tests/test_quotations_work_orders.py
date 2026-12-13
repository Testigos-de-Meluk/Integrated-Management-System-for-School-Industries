"""Quotations (US 2.7, 2.27, 2.28, 2.29), work orders (US 2.37, 2.39, 2.40) and Odoo (US 2.30, 2.34)."""

from __future__ import annotations

import base64
import io
import re
import zipfile
import zlib
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from conftest import api_denied, confirm_dialog, open_menu, resolve
from support import (
    Account,
    ApiError,
    Preparation,
    api_sign_in,
    bogota_date,
    call,
    wait_for_email,
)

scenarios(
    "US_2.7_request_quotation.feature",
    "US_2.27_approve_quotation.feature",
    "US_2.28_modify_quotation.feature",
    "US_2.29_reject_quotation.feature",
    "US_2.30_export_queue.feature",
    "US_2.34_odoo_file.feature",
    "US_2.37_generate_work_order.feature",
    "US_2.39_annul_work_order.feature",
    "US_2.40_work_order_status.feature",
    "US_2.8_download_quotation_pdf.feature",
    "US_2.9_email_quotation.feature",
    "US_2.10_quotation_registered.feature",
    "US_2.11_suggested_dispatch_date.feature",
    "US_2.12_confirm_dispatch_date.feature",
    "US_2.13_adjust_dispatch_date.feature",
    "US_2.25_list_quotations.feature",
    "US_2.26_filter_quotations.feature",
    "US_2.31_consult_queue.feature",
    "US_2.32_filter_queue.feature",
    "US_2.33_select_queue.feature",
    "US_2.35_list_work_orders.feature",
    "US_2.36_filter_work_orders.feature",
    "US_2.38_modify_work_order.feature",
)

ODOO_COLUMNS = {
    "partner_id",
    "client_order_ref",
    "origin",
    "commitment_date",
    "order_line/product_id",
}


def _names(text: str) -> list[str]:
    return [
        name.strip().strip('"')
        for name in re.split(r",| and | or ", text)
        if name.strip()
    ]


# --- public portal (US 2.7) ---------------------------------------------------------------------------


@when("a potential customer opens the quotation portal")
def open_portal(page: Page) -> None:
    page.goto("/cotizar")


@then(parsers.parse("the portal asks for {names}"))
def portal_asks(page: Page, names: str) -> None:
    for name in _names(names):
        expect(page.get_by_label(name, exact=True)).to_be_visible()


@when(parsers.parse('they continue with the email "{email}" and no phone'))
def continue_invalid(page: Page, email: str) -> None:
    page.get_by_label("Nombre completo *").fill("Solicitante Sintético")
    page.get_by_label("Correo electrónico *").fill(email)
    page.get_by_role("checkbox").check()
    page.get_by_role("button", name="Continuar a productos").click()


@then("they are still on the contact details")
def still_contact(page: Page) -> None:
    expect(page.get_by_role("heading", name="Tus datos de contacto")).to_be_visible()


@when("a potential customer gives their contact details")
def give_contact(page: Page) -> None:
    page.goto("/cotizar")
    page.get_by_label("Nombre completo *").fill("Solicitante Sintético")
    page.get_by_label("Correo electrónico *").fill("solicitante@example.com")
    page.get_by_label("Teléfono celular *").fill("300 000 0000")
    page.get_by_role("checkbox").check()
    page.get_by_role("button", name="Continuar a productos").click()


@when("they look for the product")
def look_for_product_portal(page: Page, product: dict) -> None:
    page.get_by_label("Buscar producto").fill(product["name"])


def _card(page: Page, product: dict):
    return page.get_by_role("listitem").filter(has_text=product["name"])


@then("the product is offered with its code and unit of measure")
def offered(page: Page, product: dict) -> None:
    expect(
        _card(page, product).get_by_text(
            f"{product['code']} · {product['unit_of_measure']}"
        )
    ).to_be_visible()


@when(parsers.parse('they write the quantity "{quantity}"'))
def write_quantity(page: Page, product: dict, quantity: str) -> None:
    _card(page, product).get_by_label("Cantidad").fill(quantity)


@then("the product cannot be added")
def cannot_add(page: Page, product: dict) -> None:
    expect(_card(page, product).get_by_role("button", name="Agregar")).to_be_disabled()


@given("a product with approved prices in recent quotations", target_fixture="priced")
def priced_product(prep: Preparation) -> dict:
    product = prep.new_product("Pupitre sintético")
    prep.approve(prep.new_quotation([product]))
    return product


@when("a potential customer requests a quotation for both products")
def request_both(page: Page, priced: dict, product: dict) -> None:
    give_contact(page)
    for item in (priced, product):
        page.get_by_label("Buscar producto").fill(item["name"])
        _card(page, item).get_by_label("Cantidad").fill("10")
        _card(page, item).get_by_role("button", name="Agregar").click()
    page.get_by_role("button", name="Generar cotización").click()


def _summary_row(page: Page, product: dict):
    return page.get_by_role("row").filter(has_text=product["name"])


@then("the summary shows a price range for the product with approved prices")
def has_range(page: Page, priced: dict) -> None:
    expect(
        _summary_row(page, priced).get_by_text(re.compile(r"\$\s?[\d.]+")).first
    ).to_be_visible()


@then('the summary shows "Precio por confirmar" for the product without references')
def no_range(page: Page, product: dict) -> None:
    expect(
        _summary_row(page, product).get_by_text("Precio por confirmar")
    ).to_be_visible()


# --- quotations: data ----------------------------------------------------------------------------------


@given("a quotation requested in the portal", target_fixture="quotation")
def portal_quotation(prep: Preparation, world: dict) -> dict:
    product = prep.new_product()
    world["product"] = product
    quotation = prep.new_quotation([product])
    return {**quotation, **prep("GET", f"/quotations/{quotation['id']}/")}


@given("the quotation was approved")
def quotation_approved(prep: Preparation, quotation: dict) -> None:
    prep.approve(quotation)


@given("the quotation was rejected")
def quotation_rejected(prep: Preparation, quotation: dict) -> None:
    prep(
        "POST",
        f"/quotations/{quotation['id']}/reject/",
        {"reason": "Rechazo sintético"},
    )


@given("a second quotation requested with the same product", target_fixture="second")
def second_quotation(prep: Preparation, world: dict) -> dict:
    return prep.new_quotation([world["product"]])


@given("an inactive product of the catalog", target_fixture="inactive")
def inactive_product(prep: Preparation) -> dict:
    product = prep.new_product("Silla retirada")
    prep("POST", f"/products/{product['id']}/deactivate/")
    return product


# --- quotations: review screen ---------------------------------------------------------------------------


@when("they open the quotation")
def open_quotation(page: Page, quotation: dict) -> None:
    page.goto(f"/cotizaciones/{quotation['id']}")
    expect(
        page.get_by_role("heading", name=re.compile(quotation["number"]))
    ).to_be_visible()


def _line(page: Page, world: dict, field: str):
    return page.get_by_label(f"{field} de {world['product']['name']}")


@when("they approve it with a final price for every product and a dispatch date")
def approve_ui(page: Page, world: dict) -> None:
    _line(page, world, "Precio final").fill("150000")
    page.get_by_label("Fecha de despacho").fill(bogota_date(20))
    page.get_by_role("button", name="Aprobar", exact=True).click()
    confirm_dialog(page, "Aprobar y enviar")
    expect(page.get_by_role("dialog")).to_have_count(0)


@when("they try to approve it without final prices")
def approve_without_prices(page: Page) -> None:
    page.get_by_label("Fecha de despacho").fill(bogota_date(20))


@then("the approval is blocked and says what is missing")
def approval_blocked(page: Page, quotation: dict) -> None:
    # Blocked before the dialog: a formal quotation never goes out without final prices.
    expect(page.get_by_role("button", name="Aprobar", exact=True)).to_be_disabled()
    expect(
        page.get_by_text(re.compile(r"Falta el precio final de \d+ producto"))
    ).to_be_visible()


@then(parsers.parse('the quotation shows the status "{status}"'))
def quotation_status(page: Page, status: str) -> None:
    expect(
        page.get_by_role("heading", level=1).get_by_text(status, exact=True)
    ).to_be_visible()


@then("it offers no option to modify, approve or reject it")
def immutable(page: Page) -> None:
    expect(page.get_by_text("Precios de la cotización.")).to_be_visible()
    for name in ("Aprobar", "Rechazar", "Guardar cambios"):
        expect(page.get_by_role("button", name=name, exact=True)).to_have_count(0)


@then("the quantities and final prices can be edited")
def can_edit(page: Page, world: dict) -> None:
    expect(_line(page, world, "Cantidad")).to_be_editable()
    expect(_line(page, world, "Precio final")).to_be_editable()


@then("products can be added from the catalog and removed")
def add_remove(page: Page) -> None:
    expect(page.get_by_label("Agregar producto del catálogo")).to_be_visible()
    expect(page.get_by_role("button", name="Quitar").first).to_be_visible()


@then("the dispatch date and the commercial conditions can be edited")
def dates_terms(page: Page) -> None:
    expect(page.get_by_label("Fecha de despacho")).to_be_editable()
    expect(page.get_by_label("Condiciones comerciales")).to_be_editable()


@when(parsers.parse("they change the quantity to {quantity}"))
def change_quantity(page: Page, world: dict, quantity: str) -> None:
    _line(page, world, "Cantidad").fill(quantity)


@when(
    parsers.parse(
        "they change the quantity to {quantity} and save the changes with a reason"
    )
)
def change_and_save(page: Page, world: dict, quantity: str) -> None:
    change_quantity(page, world, quantity)
    page.get_by_role("button", name="Guardar cambios").click()
    page.get_by_role("dialog").get_by_label("Motivo de la modificación").fill(
        "El colegio pidió más unidades"
    )
    confirm_dialog(page, "Guardar cambios")
    expect(page.get_by_role("dialog")).to_have_count(0)


@when(
    parsers.parse(
        "they change the quantity to {quantity} and try to save without a reason"
    )
)
def change_no_reason(page: Page, world: dict, quantity: str) -> None:
    change_quantity(page, world, quantity)
    page.get_by_role("button", name="Guardar cambios").click()
    confirm_dialog(page, "Guardar cambios")


@then("the changes cannot be saved")
def cannot_save(page: Page) -> None:
    expect(page.get_by_role("button", name="Guardar cambios")).to_be_disabled()


@then(parsers.parse("the quantity shown is {quantity}"))
def quantity_shown(page: Page, world: dict, quantity: str) -> None:
    expect(_line(page, world, "Cantidad")).to_have_value(quantity)


@then("the second quotation keeps its own quantity")
def second_unchanged(prep: Preparation, second: dict) -> None:
    detail = prep("GET", f"/quotations/{second['id']}/")
    assert [item["quantity"] for item in detail["items"]] == [40], detail["items"]


@when("they look for the inactive product to add it")
def look_inactive(page: Page, inactive: dict) -> None:
    page.get_by_label("Agregar producto del catálogo").fill(inactive["name"])


@then("the inactive product is not offered")
def inactive_not_offered(page: Page, inactive: dict) -> None:
    expect(page.get_by_text("No hay productos activos con ese nombre.")).to_be_visible()


@when("they choose to reject it")
def choose_reject(page: Page) -> None:
    page.get_by_role("button", name="Rechazar", exact=True).click()


@then(parsers.parse('the dialog asks for "{label}"'))
def dialog_asks(page: Page, label: str) -> None:
    expect(page.get_by_role("dialog").get_by_label(label)).to_be_visible()


@when("they confirm without a reason")
def confirm_no_reason(page: Page) -> None:
    page.get_by_role("dialog").get_by_role("button").filter(
        has_text=re.compile("Rechazar|Anular")
    ).last.click()


@when(parsers.parse('they reject it with the reason "{reason}"'))
def reject_with(page: Page, reason: str) -> None:
    choose_reject(page)
    page.get_by_role("dialog").get_by_label("Motivo del rechazo").fill(reason)
    confirm_dialog(page, "Rechazar cotización")
    expect(page.get_by_role("dialog")).to_have_count(0)


def _quotation_entries(prep: Preparation, quotation: dict, action: str) -> list[dict]:
    return prep.audit_entries(
        entity_type="Quotation", action=action, text=quotation["id"]
    )


@then("the activity log records the approval by the Administrador")
def approval_logged(prep: Preparation, quotation: dict, me: Account) -> None:
    entries = _quotation_entries(prep, quotation, "APPROVED")
    assert entries and me.name in str(entries[0]), entries
    assert entries[0].get("occurred_at"), entries[0]


@then("the activity log records the modification with its reason")
def modification_logged(prep: Preparation, quotation: dict) -> None:
    entries = _quotation_entries(prep, quotation, "UPDATED")
    assert any("El colegio pidió más unidades" in str(entry) for entry in entries), (
        entries
    )


@then(
    parsers.parse('the activity log records the rejection with the reason "{reason}"')
)
def rejection_logged(prep: Preparation, quotation: dict, reason: str) -> None:
    entries = _quotation_entries(prep, quotation, "REJECTED")
    assert any(reason in str(entry) for entry in entries), entries


@then("the applicant receives an email with the formal quotation attached")
def approval_email(quotation: dict) -> None:
    message = wait_for_email(
        f"Cotización {quotation['number']} aprobada", quotation["requester_email"]
    )
    assert message.get("Attachments", 0) >= 1, message


@then("the applicant receives an email about the rejection")
def rejection_email(quotation: dict) -> None:
    wait_for_email(
        f"Su solicitud de cotización {quotation['number']}",
        quotation["requester_email"],
    )


def _refuse_on_quotation(me: Account, quotation: dict, path: str, body: dict) -> None:
    token = api_sign_in(me)
    api_denied(
        lambda: call("POST", f"/quotations/{quotation['id']}/{path}/", body, token)
    )


@then(
    parsers.parse('the system refuses that they approve the quotation, with "{text}"')
)
def refuse_approve(me: Account, quotation: dict) -> None:
    _refuse_on_quotation(
        me, quotation, "approve", {"prices": [], "dispatch_date": bogota_date(20)}
    )


@then(parsers.parse('the system refuses that they modify the quotation, with "{text}"'))
def refuse_modify(me: Account, quotation: dict) -> None:
    items = [
        {"product_id": i["product_id"], "quantity": i["quantity"]}
        for i in quotation["items"]
    ]
    _refuse_on_quotation(
        me, quotation, "modify", {"items": items, "reason": "Sin permiso"}
    )


@then(parsers.parse('the system refuses that they reject the quotation, with "{text}"'))
def refuse_reject(me: Account, quotation: dict) -> None:
    _refuse_on_quotation(me, quotation, "reject", {"reason": "Sin permiso"})


# --- work orders: data ------------------------------------------------------------------------------------


@given("the approved quotation already has a work order")
def already_has_order(prep: Preparation, quotation: dict, customer: dict) -> None:
    prep.new_work_order(quotation, customer)


@given("a work order generated from an approved quotation", target_fixture="order")
def generated_order(prep: Preparation, world: dict) -> dict:
    product = prep.new_product()
    world["product"] = product
    quotation = prep.new_quotation([product])
    prep.approve(quotation)
    return prep.new_work_order(quotation, prep.new_customer())


@given(
    "a second work order generated from an approved quotation",
    target_fixture="second_order",
)
def second_order(prep: Preparation) -> dict:
    quotation = prep.new_quotation([prep.new_product()])
    prep.approve(quotation)
    return prep.new_work_order(quotation, prep.new_customer())


@given("the work order was annulled")
def order_annulled(prep: Preparation, order: dict) -> None:
    prep(
        "POST", f"/work-orders/{order['id']}/cancel/", {"reason": "Anulación sintética"}
    )


@given("the work order was exported to Odoo")
def order_exported(prep: Preparation, order: dict) -> None:
    prep("POST", "/accounting-export/batches/", {"work_order_ids": [order["id"]]})


@given("the work order was reconciled")
def order_reconciled(prep: Preparation, order: dict) -> None:
    prep(
        "POST",
        f"/work-orders/{order['id']}/reconcile/",
        {"actual_dispatch_date": bogota_date(0)},
    )


# --- work orders: generate (US 2.37) ------------------------------------------------------------------


@when('they open "Generar O.T."')
def open_generate(page: Page) -> None:
    open_menu(page, "Órdenes de trabajo")
    page.get_by_role("button", name="Generar O.T.").click()


def _offered(page: Page, quotation: dict):
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Buscar cotización").fill(quotation["number"])
    return dialog.get_by_role("button", name=re.compile(quotation["number"]))


@given("another quotation still under review", target_fixture="pending")
def under_review(prep: Preparation) -> dict:
    return prep.new_quotation([prep.new_product()])


@then("the approved quotation is offered")
def approved_offered(page: Page, quotation: dict) -> None:
    expect(_offered(page, quotation)).to_be_visible()


@then("the approved quotation is not offered")
def approved_not_offered(page: Page, quotation: dict) -> None:
    expect(_offered(page, quotation)).to_have_count(0)
    expect(
        page.get_by_role("dialog").get_by_text(
            re.compile("Ninguna cotización aprobada coincide")
        )
    ).to_be_visible()


@then("the quotation still under review is not offered")
def pending_not_offered(page: Page, pending: dict) -> None:
    expect(_offered(page, pending)).to_have_count(0)


@when('they open "Generar O.T." and choose the approved quotation')
def choose_approved(page: Page, quotation: dict) -> None:
    open_generate(page)
    _offered(page, quotation).click()


@then('"Generar O.T." stays disabled until they choose the customer')
def disabled_until_customer(page: Page, customer: dict) -> None:
    dialog = page.get_by_role("dialog")
    generate = dialog.get_by_role("button", name="Generar O.T.")
    expect(generate).to_be_disabled()
    # The customer is suggested while typing: choose it from the list.
    dialog.get_by_label("NIT o documento del cliente").fill(customer["tax_id"])
    dialog.get_by_role("button", name=re.compile(re.escape(customer["name"]))).click()
    expect(generate).to_be_enabled()


@then("the agreed delivery date is the dispatch date of the quotation")
def agreed_default(page: Page, prep: Preparation, quotation: dict) -> None:
    dispatch = prep("GET", f"/quotations/{quotation['id']}/")["estimated_dispatch_date"]
    expect(
        page.get_by_role("dialog").get_by_label("Fecha acordada de entrega")
    ).to_have_value(dispatch)


@then("a date before today is not accepted")
def no_past_date(page: Page) -> None:
    field = page.get_by_role("dialog").get_by_label("Fecha acordada de entrega")
    expect(field).to_have_attribute("min", bogota_date(0))


@when("they generate the work order choosing the customer", target_fixture="order")
def generate_ui(page: Page, quotation: dict, customer: dict) -> dict:
    choose_approved(page, quotation)
    dialog = page.get_by_role("dialog")
    # The customer is suggested while typing: choose it from the list.
    dialog.get_by_label("NIT o documento del cliente").fill(customer["tax_id"])
    dialog.get_by_role("button", name=re.compile(re.escape(customer["name"]))).click()
    dialog.get_by_role("button", name="Generar O.T.").click()
    heading = page.get_by_role("heading", level=1)
    expect(heading).to_contain_text(re.compile(r"OT-\d{8}-\d{5}"))
    number = re.search(r"OT-\d{8}-\d{5}", heading.inner_text()).group(0)
    return {"id": page.url.rstrip("/").split("/")[-1], "number": number}


@then("the work order lists the products of the quotation with quantity 40")
def order_items(page: Page, prep: Preparation, quotation: dict) -> None:
    for item in prep("GET", f"/quotations/{quotation['id']}/")["items"]:
        expect(page.get_by_label(f"Cantidad de {item['description']}")).to_have_value(
            "40"
        )


@then("the work order has a number like OT-YYYYMMDD-NNNNN")
def order_number(order: dict) -> None:
    assert re.fullmatch(
        rf"OT-{bogota_date(0).replace('-', '')}-\d{{5}}", order["number"]
    ), order


@then(parsers.parse('the work order shows the status "{status}"'))
def order_status(page: Page, order: dict, status: str) -> None:
    if f"/ordenes-trabajo/{order['id']}" not in page.url:
        page.goto(f"/ordenes-trabajo/{order['id']}")
    expect(
        page.get_by_role("heading", level=1).get_by_text(status, exact=True)
    ).to_be_visible()


def _order_entries(prep: Preparation, order: dict, action: str) -> list[dict]:
    return prep.audit_entries(entity_type="WorkOrder", action=action, text=order["id"])


@then("the activity log records the creation of the work order")
def creation_logged(prep: Preparation, order: dict, me: Account) -> None:
    entries = _order_entries(prep, order, "CREATED")
    assert entries and me.name in str(entries[0]), entries


# --- export queue (US 2.30, 2.37.8) ------------------------------------------------------------------------


def _queue_row(page: Page, order: dict):
    return page.get_by_role("row").filter(has_text=order["number"])


def _open_queue(page: Page, order: dict | None = None) -> None:
    if "/exportacion-odoo" not in page.url:
        open_menu(page, "Exportación a Odoo")
    expect(page.get_by_role("tab", name="Pendientes de exportar")).to_be_visible()
    page.wait_for_load_state(
        "networkidle"
    )  # the queue decides between filters and its empty state
    if order is not None and page.locator("form.filter-bar").count():
        # An empty queue shows a plain message instead of the filters: nothing to look up then.
        # The queue grows with every run (oldest first): look the work order up by its number.
        # The selection is kept while filtering, so several orders can be checked one by one.
        page.locator("form.filter-bar").get_by_label("Número de O.T.").fill(
            order["number"]
        )
        page.locator("form.filter-bar").get_by_role("button", name="Buscar").click()
        page.wait_for_load_state("networkidle")


@then("the queue lists the work order")
@then("the export queue lists the work order")
def queue_lists(page: Page, order: dict) -> None:
    _open_queue(page, order)
    expect(_queue_row(page, order)).to_be_visible()


@then("the queue lists the work order exactly once")
def queue_once(page: Page, order: dict) -> None:
    _open_queue(page, order)
    expect(_queue_row(page, order)).to_have_count(1)


@then("the queue does not list the work order")
def queue_without(page: Page, order: dict) -> None:
    _open_queue(page, order)
    expect(page.get_by_role("row").first).to_be_visible()
    expect(_queue_row(page, order)).to_have_count(0)


@then("the queue shows the number of the work order and today's date")
def queue_date(page: Page, order: dict) -> None:
    _open_queue(page, order)
    row = _queue_row(page, order)
    expect(row.get_by_role("link", name=order["number"])).to_be_visible()
    expect(row).to_contain_text(bogota_date(0)[:4])


@then('"Generar archivo para Odoo" is disabled')
def export_disabled(page: Page) -> None:
    expect(
        page.get_by_role("button", name="Generar archivo para Odoo")
    ).to_be_disabled()


@when("they export the work order to Odoo", target_fixture="download")
def export_ui(page: Page, order: dict):
    _open_queue(page, order)
    page.get_by_label(f"Seleccionar {order['number']}").check()
    page.get_by_role("button", name="Generar archivo para Odoo").click()
    with page.expect_download() as info:
        confirm_dialog(page, "Generar y descargar")
    return info.value


@then("they get one .xlsx file whose first row has Odoo's sale order columns")
def odoo_file(download) -> None:
    assert download.suggested_filename.endswith(".xlsx"), download.suggested_filename
    content = Path(download.path()).read_bytes()
    with zipfile.ZipFile(io.BytesIO(content)) as book:
        strings = (
            book.read("xl/sharedStrings.xml").decode()
            if "xl/sharedStrings.xml" in book.namelist()
            else ""
        )
        sheet = book.read("xl/worksheets/sheet1.xml").decode()
    text = strings + sheet
    assert all(column in text for column in ODOO_COLUMNS), "missing Odoo columns"


@when(parsers.parse('they open the tab "{name}"'))
def open_tab(page: Page, name: str) -> None:
    page.get_by_role("tab", name=name).click()


@then('the batch with the work order offers "Descargar de nuevo"')
def batch_again(page: Page, order: dict) -> None:
    batch = page.get_by_role("row").filter(has_text=order["number"]).first
    expect(batch.get_by_role("button", name="Descargar de nuevo")).to_be_visible()


@then("Odoo has no new sale order until someone imports the file by hand")
def odoo_untouched() -> None:
    pytest.skip("Checked in Odoo by people")


@then("the activity log records the export of the batch with the work order")
def export_logged(prep: Preparation, order: dict) -> None:
    entries = prep.audit_entries(action="EXPORTED", text=order["number"])
    assert entries, "no EXPORTED entry naming the work order"


@when("they select both work orders in the queue")
def select_both(page: Page, order: dict, second_order: dict) -> None:
    _open_queue(page, order)
    page.get_by_label(f"Seleccionar {order['number']}").check()
    _open_queue(page, second_order)
    page.get_by_label(f"Seleccionar {second_order['number']}").check()


@when("the second work order is annulled by someone else meanwhile")
def annul_meanwhile(prep: Preparation, second_order: dict) -> None:
    prep(
        "POST",
        f"/work-orders/{second_order['id']}/cancel/",
        {"reason": "Anulada mientras tanto"},
    )


@when("they try to generate the file for Odoo")
def try_generate(page: Page) -> None:
    page.get_by_role("button", name="Generar archivo para Odoo").click()
    confirm_dialog(page, "Generar y descargar")


@then("an error explains the problem")
def error_explains(page: Page) -> None:
    expect(page.get_by_role("dialog").get_by_role("alert")).to_be_visible()


@then("the first work order is still waiting in the queue")
def first_still_waiting(page: Page, prep: Preparation, order: dict) -> None:
    page.get_by_role("dialog").get_by_role("button", name="Cancelar").click()
    _open_queue(page, order)
    expect(_queue_row(page, order)).to_be_visible()
    assert prep("GET", f"/work-orders/{order['id']}/")["status"] == "PENDING"


# --- work orders: annul and status (US 2.39, 2.40) ------------------------------------------------------


@when("they open the work order")
def open_order(page: Page, order: dict) -> None:
    page.goto(f"/ordenes-trabajo/{order['id']}")
    expect(page.get_by_role("heading", level=1)).to_contain_text(order["number"])


@when("they choose to annul it")
def choose_annul(page: Page) -> None:
    page.get_by_role("button", name="Anular", exact=True).click()


@when(parsers.parse('they annul it with the reason "{reason}"'))
def annul_with(page: Page, reason: str) -> None:
    choose_annul(page)
    page.get_by_role("dialog").get_by_label("Motivo de la anulación").fill(reason)
    confirm_dialog(page, "Anular orden de trabajo")
    expect(page.get_by_role("dialog")).to_have_count(0)


@then(
    parsers.parse('the activity log records the annulment with the reason "{reason}"')
)
def annul_logged(prep: Preparation, order: dict, reason: str) -> None:
    entries = _order_entries(prep, order, "CANCELLED")
    assert any(reason in str(entry) for entry in entries), entries


@then(parsers.parse('the work order offers no option "{option}"'))
def order_no_option(page: Page, option: str) -> None:
    expect(page.get_by_role("heading", level=1)).to_be_visible()
    expect(page.get_by_role("button", name=option, exact=True)).to_have_count(0)


@then('the work order offers no option to mark it "Registrada en Odoo"')
def no_manual_registration(page: Page) -> None:
    expect(page.get_by_role("heading", level=1)).to_be_visible()
    expect(
        page.get_by_role(
            "button", name=re.compile("Registrada en Odoo|Registrar en Odoo")
        )
    ).to_have_count(0)


@then(parsers.parse('the work order offers "{first}" and "{second}"'))
def order_offers(page: Page, first: str, second: str) -> None:
    for name in (first, second):
        expect(page.get_by_role("button", name=name, exact=True)).to_be_visible()


@then('the work order offers "Anular" with the warning to annul it in Odoo too')
def annul_with_warning(page: Page) -> None:
    choose_annul(page)
    odoo_warning(page)


@then("the dialog warns that it must also be annulled in Odoo")
def odoo_warning(page: Page) -> None:
    expect(
        page.get_by_role("dialog").get_by_text("anúlela también manualmente en Odoo")
    ).to_be_visible()


@then("the system refuses to reconcile a pending work order")
def refuse_reconcile(prep: Preparation, order: dict) -> None:
    with pytest.raises(ApiError) as refused:
        prep(
            "POST",
            f"/work-orders/{order['id']}/reconcile/",
            {"actual_dispatch_date": bogota_date(0)},
        )
    assert refused.value.status in (400, 409), refused.value


def _reconcile(page: Page, date: str) -> None:
    page.get_by_role("button", name="Marcar como Conciliada").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Fecha real de despacho").fill(date)
    dialog.get_by_role("button", name="Marcar como Conciliada").click()


@when("they reconcile it with today's dispatch date")
def reconcile_today(page: Page) -> None:
    _reconcile(page, bogota_date(0))
    expect(page.get_by_role("dialog")).to_have_count(0)


@when("they try to reconcile it with tomorrow's date")
def reconcile_tomorrow(page: Page) -> None:
    _reconcile(page, bogota_date(1))


@then("the reconciliation is refused")
def reconcile_refused(page: Page) -> None:
    expect(page.get_by_role("dialog").get_by_role("alert")).to_be_visible()
    page.get_by_role("dialog").get_by_role("button", name="Cancelar").click()


@then("the activity log records the change of status of the work order")
def status_logged(prep: Preparation, order: dict, me: Account) -> None:
    entries = _order_entries(prep, order, "STATUS_CHANGED")
    assert any(me.name in str(entry) for entry in entries), entries


# --- portal: PDF and email (US 2.8, 2.9) --------------------------------------------------------------------


def _request_in_portal(page: Page, product: dict) -> None:
    give_contact(page)
    page.get_by_label("Buscar producto").fill(product["name"])
    _card(page, product).get_by_label("Cantidad").fill("40")
    _card(page, product).get_by_role("button", name="Agregar").click()
    page.get_by_role("button", name="Generar cotización").click()
    expect(page.get_by_text("Conserva tu cotización")).to_be_visible()


@given("a potential customer requested a quotation for the product")
@when("a potential customer requests a quotation for that product")
def request_one(page: Page, product: dict) -> None:
    _request_in_portal(page, product)


@then(parsers.parse('the summary offers "{name}"'))
def summary_offers(page: Page, name: str) -> None:
    expect(page.get_by_role("button", name=name)).to_be_visible()


@when("they download the PDF of the quotation", target_fixture="download")
def download_quotation(page: Page):
    with page.expect_download() as info:
        page.get_by_role("button", name="Descargar PDF preliminar").click()
    return info.value


def _pdf_text(path) -> str:
    """The text drawn by a ReportLab PDF: its compressed page streams, decompressed."""
    data = Path(path).read_bytes()
    chunks = [data.decode("latin-1")]
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.DOTALL):
        raw = match.group(1).strip()
        try:
            if raw.endswith(b"~>"):  # ReportLab writes ASCII85 on top of Flate
                raw = base64.a85decode(raw[:-2])
            chunks.append(zlib.decompress(raw).decode("latin-1"))
        except (ValueError, zlib.error):
            pass
    return "\n".join(chunks)


@then("the PDF contains the product, the total and the validity")
def pdf_contents(download, product: dict) -> None:
    text = _pdf_text(download.path())
    assert text.startswith("%PDF"), text[:10]
    for expected in (product["code"], "Total", "hasta el"):
        assert expected in text, f"{expected!r} is not in the PDF"


@then(parsers.parse("a {extension} file is downloaded"))
def file_type_downloaded(download, extension: str) -> None:
    assert download.suggested_filename.endswith(extension), download.suggested_filename


@when("they ask to receive it by email")
def ask_email(page: Page) -> None:
    page.get_by_role("button", name="Recibir por correo").click()


@then("the requester receives the quotation by email with the PDF attached")
def requester_email(page: Page) -> None:
    number = page.get_by_text(re.compile(r"COT-\d{8}-\d{5}")).first.inner_text()
    found = re.search(r"COT-\d{8}-\d{5}", number)
    message = wait_for_email(
        f"Cotización preliminar {found.group(0)}", "solicitante@example.com"
    )
    assert message.get("Attachments", 0) >= 1, message


# --- quotation tray (US 2.10) --------------------------------------------------------------------------------


@then(
    "the quotation shows the contact details, the products, the total and the date of the request"
)
def quotation_details(page: Page, quotation: dict, world: dict) -> None:
    for text in (quotation["requester_email"], world["product"]["name"]):
        expect(page.get_by_text(text).first).to_be_visible()
    expect(page.get_by_text(re.compile("Total", re.IGNORECASE)).first).to_be_visible()
    expect(
        page.get_by_text(
            re.compile(r"\d{1,2}/\d{2}/\d{4}|\d{1,2} de \w+ de \d{4}")
        ).first
    ).to_be_visible()


# --- dispatch date (US 2.11, 2.12, 2.13) ---------------------------------------------------------------------


def _dispatch(page: Page):
    return page.locator("#dispatch-date")


@then("the summary shows an estimated dispatch date")
def summary_date(page: Page) -> None:
    expect(page.get_by_text("Fecha estimada de despacho")).to_be_visible()
    expect(page.get_by_text("(sujeta a confirmación)", exact=False)).to_be_visible()
    expect(page.get_by_text("Por confirmar por la empresa")).to_have_count(0)


@then("there is no suggested date for the new quantity")
def no_suggestion_now(page: Page, prep: Preparation, quotation: dict) -> None:
    assert (
        prep("GET", f"/quotations/{quotation['id']}/")["suggested_dispatch_date"]
        is None
    )
    expect(page.get_by_text("Usar esta fecha")).to_have_count(0)


@then("the dispatch date field shows the suggested date")
def field_suggested(page: Page, prep: Preparation, quotation: dict) -> None:
    suggested = prep("GET", f"/quotations/{quotation['id']}/")[
        "suggested_dispatch_date"
    ]
    assert suggested, "no suggested date"
    expect(_dispatch(page)).to_have_value(suggested)


@when("they approve it with a final price for every product and the suggested date")
def approve_suggested(page: Page, world: dict) -> None:
    _line(page, world, "Precio final").fill("150000")
    if page.get_by_role("button", name="Usar esta fecha").count():
        page.get_by_role("button", name="Usar esta fecha").click()
    page.get_by_role("button", name="Aprobar", exact=True).click()
    confirm_dialog(page, "Aprobar y enviar")
    expect(page.get_by_role("dialog")).to_have_count(0)


@then("the final dispatch date is the suggested one")
def final_suggested(prep: Preparation, quotation: dict) -> None:
    detail = prep("GET", f"/quotations/{quotation['id']}/")
    assert detail["status"] == "APPROVED", detail["status"]
    assert detail["dispatch_date_source"] == "SUGGESTED", detail["dispatch_date_source"]


@then('there is no option "Usar esta fecha"')
def no_use_date(page: Page) -> None:
    expect(_dispatch(page)).to_be_visible()
    expect(page.get_by_role("button", name="Usar esta fecha")).to_have_count(0)


@then("the dispatch date field is empty")
def dispatch_empty(page: Page) -> None:
    expect(_dispatch(page)).to_have_value("")


@then("the dispatch date cannot be edited")
def dispatch_locked(page: Page) -> None:
    expect(page.get_by_text("Fecha de despacho").first).to_be_visible()
    expect(_dispatch(page)).to_have_count(0)


@when(
    parsers.parse(
        "they set the dispatch date in {days:d} days and save the changes with a reason"
    )
)
def set_dispatch(page: Page, days: int) -> None:
    _dispatch(page).fill(bogota_date(days))
    page.get_by_role("button", name="Guardar cambios").click()
    page.get_by_role("dialog").get_by_label("Motivo de la modificación").fill(
        "El colegio pidió más unidades"
    )
    confirm_dialog(page, "Guardar cambios")
    expect(page.get_by_role("dialog")).to_have_count(0)


@when("they try to approve it with prices but without a dispatch date")
def approve_no_date(page: Page, world: dict) -> None:
    _line(page, world, "Precio final").fill("150000")
    _dispatch(page).fill("")
    page.get_by_role("button", name="Aprobar", exact=True).click()
    confirm_dialog(page, "Aprobar y enviar")


@then("the approval is refused and asks for the dispatch date")
def refused_no_date(page: Page, prep: Preparation, quotation: dict) -> None:
    expect(page.get_by_role("dialog").get_by_role("alert")).to_contain_text(
        re.compile("despacho", re.IGNORECASE)
    )
    assert prep("GET", f"/quotations/{quotation['id']}/")["status"] != "APPROVED"


@then("the dispatch date field does not accept days before today")
def min_today(page: Page) -> None:
    expect(_dispatch(page)).to_have_attribute("min", bogota_date(0))


# --- quotation list (US 2.25) ------------------------------------------------------------------------------


@when(parsers.parse('they choose "{name}" in the row of "{text}"'))
def choose_in_row(page: Page, request, name: str, text: str) -> None:
    page.get_by_role("row").filter(has_text=resolve(text, request)).get_by_role(
        "link", name=name
    ).click()


@then(parsers.parse("the screen offers the buttons {names}"))
def offers_buttons(page: Page, names: str) -> None:
    for name in _names(names):
        expect(page.get_by_role("button", name=name, exact=True)).to_be_visible()


# --- export queue (US 2.31, 2.33) ----------------------------------------------------------------------------


@then(parsers.parse('the queue says "{text}"'))
def queue_says(page: Page, text: str) -> None:
    expect(page.get_by_text(text, exact=False).first).to_be_visible()


@when("they uncheck the second work order")
def uncheck_second(page: Page, second_order: dict) -> None:
    page.get_by_label(f"Seleccionar {second_order['number']}").uncheck()


# --- work order list (US 2.35) --------------------------------------------------------------------------------


@then(parsers.parse('the row of "{text}" offers "{name}"'))
def row_offers(page: Page, request, text: str, name: str) -> None:
    row = page.get_by_role("row").filter(has_text=resolve(text, request))
    expect(row.get_by_role("link", name=name)).to_be_visible()
    row.get_by_role("link", name=name).click()


# --- modify a work order (US 2.38) ----------------------------------------------------------------------------


def _order_quantity(page: Page, world: dict):
    return page.get_by_label(f"Cantidad de {world['product']['name']}")


@then(parsers.parse("the work order shows the quantity {quantity} for its product"))
def order_quantity(page: Page, world: dict, quantity: str) -> None:
    expect(_order_quantity(page, world)).to_have_value(quantity)


@then("the customer, the products, the quantities and the agreed date can be edited")
def order_editable(page: Page, world: dict) -> None:
    expect(_order_quantity(page, world)).to_be_editable()
    expect(page.get_by_label("Fecha acordada de entrega")).to_be_editable()
    expect(page.get_by_text("Cliente", exact=True).first).to_be_visible()
    expect(
        page.get_by_label(re.compile("Agregar producto|Buscar producto")).first
    ).to_be_visible()


@then("the number of the work order is not an editable field")
def number_fixed(page: Page, order: dict) -> None:
    expect(page.get_by_role("heading", level=1)).to_contain_text(order["number"])
    expect(page.locator(f"input[value='{order['number']}']")).to_have_count(0)


@then("the system keeps the original number if someone tries to change it")
def number_kept(prep: Preparation, order: dict) -> None:
    try:
        prep("PATCH", f"/work-orders/{order['id']}/", {"number": "OT-20000101-00001"})
    except ApiError:
        pass
    assert prep("GET", f"/work-orders/{order['id']}/")["number"] == order["number"]


@then("the only product cannot be removed")
def cannot_remove_last(page: Page) -> None:
    expect(page.get_by_role("button", name="Quitar")).to_be_disabled()


@then(parsers.parse('with the quantity "{quantity}" the changes cannot be saved'))
def invalid_quantity(page: Page, world: dict, quantity: str) -> None:
    _order_quantity(page, world).fill(quantity)
    expect(page.get_by_role("button", name="Guardar cambios")).to_be_disabled()


@when(
    parsers.parse("they change the quantity of the work order to {quantity} and save")
)
def change_order_quantity(page: Page, world: dict, quantity: str) -> None:
    _order_quantity(page, world).fill(quantity)
    page.get_by_role("button", name="Guardar cambios").click()
    expect(page.get_by_text(re.compile("guardad", re.IGNORECASE)).first).to_be_visible()


@then(parsers.parse("the work order keeps the quantity {quantity:d}"))
def order_saved(prep: Preparation, order: dict, quantity: int) -> None:
    detail = prep("GET", f"/work-orders/{order['id']}/")
    assert [item["quantity"] for item in detail["items"]] == [quantity], detail["items"]


@then("the activity log records the modification of the work order")
def order_update_logged(prep: Preparation, order: dict) -> None:
    entries = prep.audit_entries(
        entity_type="WorkOrder", action="UPDATED", text=order["id"]
    )
    assert entries, "no UPDATED entry for the work order"
