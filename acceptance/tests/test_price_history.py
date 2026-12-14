"""AI free text (US 2.41, manual), WhatsApp chats (US 2.42) and their price samples (US 2.43)."""

from __future__ import annotations

import re

from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from support import Preparation

scenarios(
    "US_2.41_ai_free_text.feature",
    "US_2.42_whatsapp_upload.feature",
    "US_2.43_review_samples.feature",
)


def _sample(page: Page, text: str):
    return page.get_by_role("row").filter(has_text=text)


@given(parsers.parse('they open the import "{name}"'))
def open_import(page: Page, name: str) -> None:
    page.get_by_role("row").filter(has_text=name).get_by_role(
        "link", name="Revisar"
    ).click()
    expect(page.get_by_label("Mostrar")).to_be_visible()


@then(parsers.parse('the sample "{text}" is listed as pending review'))
def pending(page: Page, text: str) -> None:
    expect(page.get_by_label("Mostrar")).to_have_value("PENDING_REVIEW")
    expect(_sample(page, text).get_by_role("button", name="Confirmar")).to_be_visible()


@then(
    parsers.parse(
        '"Confirmar" of the sample "{text}" stays disabled until a product is chosen'
    )
)
def needs_product(page: Page, text: str) -> None:
    expect(_sample(page, text).get_by_role("button", name="Confirmar")).to_be_disabled()
    expect(_sample(page, text).get_by_label("Producto del catálogo")).to_be_visible()


@then(
    parsers.parse(
        'the quantity and the unit price of the sample "{text}" can be edited'
    )
)
def editable(page: Page, text: str) -> None:
    expect(page.get_by_label(f"Cantidad de {text}")).to_be_editable()
    expect(page.get_by_label(f"Precio unitario de {text}")).to_be_editable()


@when(parsers.parse('they discard the sample "{text}"'))
def discard(page: Page, text: str) -> None:
    _sample(page, text).get_by_role("button", name="Descartar").click()
    expect(_sample(page, text)).to_have_count(0)


@then(parsers.parse('the sample "{text}" shows "{status}"'))
def sample_status(page: Page, text: str, status: str) -> None:
    page.get_by_label("Mostrar").select_option(label="Todas")
    expect(_sample(page, text)).to_contain_text(status)


@when(parsers.parse('they confirm the sample "{text}" with the product'))
def confirm_sample(page: Page, product: dict, text: str) -> None:
    row = _sample(page, text)
    row.get_by_label("Producto del catálogo").fill(product["name"])
    row.get_by_role("option", name=re.compile(re.escape(product["name"]))).first.click()
    row.get_by_role("button", name="Confirmar").click()
    expect(_sample(page, text)).to_have_count(0)


@then(parsers.parse('a new quotation of the product is priced "{label}"'))
def priced_from_whatsapp(prep: Preparation, product: dict, label: str) -> None:
    quotation = prep.new_quotation([product])
    sources = [item.get("price_source") for item in quotation["items"]]
    assert sources == ["WHATSAPP"], quotation["items"]
