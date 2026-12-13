"""Customers: list, filters, modify, profile, history (US 2.14, 2.15, 2.17, 2.19, 2.20) and notes (2.21 to 2.24)."""

from __future__ import annotations

import re
import urllib.parse

from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from conftest import confirm_dialog, open_menu, resolve
from support import Account, ApiError, Preparation, call

scenarios(
    "US_2.14_list_customers.feature",
    "US_2.15_filter_customers.feature",
    "US_2.17_modify_customer.feature",
    "US_2.19_customer_profile.feature",
    "US_2.20_customer_history.feature",
    "US_2.21_consult_notes.feature",
    "US_2.22_register_note.feature",
    "US_2.23_modify_note.feature",
    "US_2.24_delete_note.feature",
)


def _names(text: str) -> list[str]:
    return [n.strip().strip('"') for n in re.split(r",| and | or ", text) if n.strip()]


# --- list and profile ----------------------------------------------------------------------------------


@given("they open the profile of the customer")
@when("they open the profile of the customer")
def open_profile(page: Page, customer: dict) -> None:
    page.goto(f"/clientes/{urllib.parse.quote(customer['tax_id'])}")
    expect(page.get_by_role("heading", level=1)).to_contain_text(customer["name"])


@given(parsers.parse('they choose "{name}"'))
@when(parsers.parse('they choose "{name}"'))
def choose(page: Page, name: str) -> None:
    page.get_by_role("link", name=name).or_(
        page.get_by_role("button", name=name)
    ).first.click()


@then("the profile of the customer is shown")
def profile_shown(page: Page, customer: dict) -> None:
    expect(page.get_by_role("heading", level=1)).to_contain_text(customer["name"])
    expect(page.get_by_text("Datos generales y de contacto")).to_be_visible()


@then(parsers.parse('the screen offers "{first}" and "{second}"'))
def offers_two(page: Page, first: str, second: str) -> None:
    for name in (first, second):
        expect(page.get_by_role("button", name=name)).to_be_visible()


@then(parsers.parse('from the list the screen offers "{name}"'))
def list_offers(page: Page, name: str) -> None:
    open_menu(page, "Clientes")
    expect(page.get_by_role("button", name=name)).to_be_visible()


@then("the address of the page is the NIT of the customer")
def url_nit(page: Page, customer: dict) -> None:
    assert urllib.parse.unquote(page.url).endswith(f"/clientes/{customer['tax_id']}"), (
        page.url
    )


@then(parsers.parse("the profile shows {names}"))
def profile_shows(page: Page, request, names: str) -> None:
    for name in _names(names):
        expect(page.get_by_text(resolve(name, request)).first).to_be_visible()


@then(parsers.parse('the profile does not show "{text}"'))
def profile_hides(page: Page, text: str) -> None:
    expect(page.get_by_text("Notas privadas")).to_be_visible()
    expect(page.get_by_text(text, exact=True)).to_have_count(0)


# --- modify ------------------------------------------------------------------------------------------------


def _form(page: Page):
    return page.get_by_role("dialog", name="Editar cliente")


@then("the customer form shows its current name and email")
def form_current(page: Page, customer: dict) -> None:
    form = _form(page)
    expect(form.get_by_label("Correo electrónico *")).to_have_value(customer["email"])
    name = form.get_by_label(re.compile(r"(Razón social|Nombre completo).*\*"))
    expect(name).to_have_value(customer["name"])


@then("the customer form lets them change the name, address, phone and email")
def form_editable(page: Page) -> None:
    form = _form(page)
    for label in (
        "Dirección (fiscal o de domicilio) *",
        "Teléfono principal *",
        "Correo electrónico *",
    ):
        expect(form.get_by_label(label)).to_be_editable()
    expect(
        form.get_by_label(re.compile(r"(Razón social|Nombre completo).*\*"))
    ).to_be_editable()


@then("the type of customer and the NIT cannot be edited")
def form_locked(page: Page) -> None:
    form = _form(page)
    expect(form.get_by_label("Tipo de cliente", exact=True)).to_be_disabled()
    expect(
        form.get_by_label(re.compile(r"^(NIT|Número de documento)"))
    ).to_be_disabled()


@then("the system keeps the original type and NIT if someone tries to change them")
def type_nit_kept(prep: Preparation, customer: dict) -> None:
    try:
        prep(
            "PATCH",
            f"/customers/{customer['id']}/",
            {
                "customer_type": "NATURAL_PERSON",
                "tax_id": "1234567890",
                "name": customer["name"],
            },
        )
    except ApiError:
        pass
    current = prep("GET", f"/customers/{customer['id']}/")
    assert (current["customer_type"], current["tax_id"]) == (
        customer["customer_type"],
        customer["tax_id"],
    )


def _save_field(page: Page, label, value: str) -> None:
    form = _form(page)
    form.get_by_label(label).fill(value)
    form.get_by_role("button", name="Guardar cambios").click()


@when(parsers.parse('they write the email "{email}" and save'))
def write_email(page: Page, email: str) -> None:
    _save_field(page, "Correo electrónico *", email)


@when(parsers.parse('they write the address "{address}" and save'))
def write_address(page: Page, address: str) -> None:
    _save_field(page, "Dirección (fiscal o de domicilio) *", address)
    expect(page.get_by_role("dialog")).to_have_count(0)


@when(parsers.parse('they write the name "{name}" and save'))
def write_name(page: Page, name: str) -> None:
    _save_field(page, re.compile(r"(Razón social|Nombre completo).*\*"), name)
    expect(page.get_by_role("dialog")).to_have_count(0)


@given("a work order of the customer", target_fixture="order")
def customer_order(prep: Preparation, customer: dict, world: dict) -> dict:
    product = prep.new_product()
    quotation = prep.new_quotation([product])
    prep.approve(quotation)
    world["quotation"] = quotation
    return prep.new_work_order(quotation, customer)


@then("the work order still shows the original name of the customer")
def order_keeps_name(prep: Preparation, order: dict, customer: dict) -> None:
    detail = prep("GET", f"/work-orders/{order['id']}/")
    assert customer["name"] in str(detail), detail


# --- history -----------------------------------------------------------------------------------------------


@then(parsers.parse('the tab "{tab}" lists the quotation of the work order'))
def tab_quotation(page: Page, world: dict, tab: str) -> None:
    page.get_by_role("tab", name=tab).click()
    expect(page.get_by_text(world["quotation"]["number"]).first).to_be_visible()


@then(parsers.parse('the tab "{tab}" lists the work order'))
def tab_order(page: Page, order: dict, tab: str) -> None:
    page.get_by_role("tab", name=tab).click()
    expect(page.get_by_text(order["number"]).first).to_be_visible()


@then("the history says how many records there are")
def history_count(page: Page, prep: Preparation, customer: dict) -> None:
    # Server-side pages; the pager only appears with more than one page of records.
    section = page.locator("section").filter(
        has_text="Historial de cotizaciones y órdenes de trabajo"
    )
    expect(section.get_by_role("table")).to_be_visible()
    history = prep("GET", f"/customers/{customer['id']}/history/?type=QUOTATION")
    assert {"count", "page", "page_size", "total_pages"} <= set(history), history


# --- notes ---------------------------------------------------------------------------------------------------


def _note(page: Page, text: str):
    return page.get_by_role("listitem").filter(has_text=text)


def _add_note(token_or_prep, customer: dict, content: str) -> dict:
    if isinstance(token_or_prep, Preparation):
        return token_or_prep(
            "POST", f"/customers/{customer['id']}/notes/", {"content": content}
        )
    return call(
        "POST",
        f"/customers/{customer['id']}/notes/",
        {"content": content},
        token_or_prep,
    )


@given(
    parsers.parse('the customer has the notes "{first}" and "{second}"'),
    target_fixture="notes",
)
def has_notes(prep: Preparation, customer: dict, first: str, second: str) -> dict:
    return {text: _add_note(prep, customer, text) for text in (first, second)}


@given(parsers.parse('the note "{old}" was edited to "{new}"'))
def note_edited(
    prep: Preparation, customer: dict, notes: dict, old: str, new: str
) -> None:
    prep(
        "PATCH",
        f"/customers/{customer['id']}/notes/{notes[old]['id']}/",
        {"content": new},
    )


@given(parsers.parse('the Operador wrote the note "{text}"'))
def operator_note(page: Page, customer: dict, text: str) -> None:
    # In the screen: signing in through the API would close the browser's session (one per account).
    open_profile(page, customer)
    add_note_ui(page, text)
    expect(_note(page, text)).to_be_visible()


@then(parsers.parse('"{newer}" is shown before "{older}"'))
def newer_first(page: Page, newer: str, older: str) -> None:
    expect(_note(page, older)).to_be_visible()
    texts = page.get_by_role("listitem").all_inner_texts()
    positions = [
        next(i for i, t in enumerate(texts) if text in t) for text in (newer, older)
    ]
    assert positions[0] < positions[1], texts


@then(parsers.parse('the note "{text}" shows its author and date'))
def note_author(page: Page, me: Account, text: str) -> None:
    note = _note(page, text)
    expect(note).to_be_visible()
    expect(note).to_contain_text(re.compile(r"\d{1,2}[/ ]"))
    # Written in the screen by the person signed in, or prepared by the preparation account.
    expect(note).to_contain_text(
        re.compile(f"{re.escape(me.name)}|Cuenta De Preparación")
    )


@then(parsers.parse('the note "{text}" says "{words}"'))
def note_says(page: Page, text: str, words: str) -> None:
    expect(_note(page, text)).to_contain_text(words)


@then(parsers.parse('the profile offers the field "{label}"'))
def offers_field(page: Page, label: str) -> None:
    expect(page.get_by_label(label, exact=True)).to_be_editable()


@then(parsers.parse('the profile does not offer the field "{label}"'))
def no_field(page: Page, label: str) -> None:
    expect(page.get_by_label(label, exact=True)).to_have_count(0)


@when(parsers.re(r'they add the note "(?P<text>[^"]*)"'))
def add_note_ui(page: Page, text: str) -> None:
    page.get_by_label("Agregar nota", exact=True).fill(text)
    page.get_by_role("button", name="Agregar nota").click()


@then(parsers.parse('the note "{text}" offers "{action}"'))
def note_offers(page: Page, text: str, action: str) -> None:
    expect(_note(page, text).get_by_role("button", name=action)).to_be_visible()


@then(parsers.parse('the note "{text}" does not offer "{action}"'))
def note_lacks(page: Page, text: str, action: str) -> None:
    expect(_note(page, text)).to_be_visible()
    expect(_note(page, text).get_by_role("button", name=action)).to_have_count(0)


@when(parsers.re(r'they edit the note "(?P<text>[^"]+)" to "(?P<new>[^"]*)"'))
def edit_note(page: Page, text: str, new: str) -> None:
    _note(page, text).get_by_role("button", name="Editar").click()
    page.get_by_label("Editar nota").fill(new)
    page.get_by_role("button", name="Guardar", exact=True).click()


@when(parsers.parse('they choose to delete the note "{text}"'))
def choose_delete(page: Page, text: str) -> None:
    _note(page, text).get_by_role("button", name="Eliminar").click()


@then(parsers.parse('a dialog asks "{text}"'))
def dialog_asks(page: Page, text: str) -> None:
    expect(page.get_by_role("dialog")).to_contain_text(text)


@when("they cancel the dialog")
def cancel_dialog(page: Page) -> None:
    page.get_by_role("dialog").get_by_role("button", name="Cancelar").click()
    expect(page.get_by_role("dialog")).to_have_count(0)


@when(parsers.parse('they delete the note "{text}"'))
def delete_note(page: Page, text: str) -> None:
    choose_delete(page, text)
    confirm_dialog(page, "Eliminar")
    expect(page.get_by_role("dialog")).to_have_count(0)


@then(parsers.parse('the activity log records the deletion with the text "{text}"'))
def deletion_logged(prep: Preparation, customer: dict, text: str) -> None:
    entries = prep.audit_entries(action="DELETED", entity_type="CommercialNote")
    details = [prep("GET", f"/audit-log/{entry['id']}/") for entry in entries[:10]]
    assert any(text in str(detail) for detail in details), details
