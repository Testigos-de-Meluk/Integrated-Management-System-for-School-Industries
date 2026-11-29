import { screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { page, renderPage, signIn } from "@/test/render";
import { server } from "@/test/server";

import type { QuotationDetail } from "./api";
import { QuotationReviewPage } from "./QuotationReviewPage";
import { QuotationsPage } from "./QuotationsPage";

function detailOf(overrides: Partial<QuotationDetail> = {}): QuotationDetail {
  return {
    id: "q1",
    number: "COT-20261201-00001",
    issued_at: "2026-12-01T15:00:00Z",
    valid_until: "2026-12-16",
    status: "PENDING_REVIEW",
    is_editable: true,
    requester_name: "Ana Prueba",
    requester_email: "ana.prueba@example.com",
    requester_phone: "3000000000",
    requester_institution: "Colegio Prueba",
    requester_tax_id: "900123456-8",
    items: [
      {
        id: "i1", product_id: "p1", product_code: "SIL-501", description: "Silla escolar", unit_of_measure: "Unidad",
        quantity: 40, unit_price_min: "120000", unit_price_max: "150000", subtotal_min: "4800000",
        subtotal_max: "6000000", final_unit_price: null, final_subtotal: null, price_source: "AI",
      },
    ],
    total_min: "4800000",
    total_max: "6000000",
    final_total: null,
    unpriced_items: 0,
    estimated_dispatch_date: null,
    dispatch_date_source: null,
    commercial_terms: "",
    rejection_reason: "",
    approved_at: null,
    approved_by_name: "",
    customer: null,
    suggested_customer: null,
    suggested_dispatch_date: null,
    ...overrides,
  };
}

/** The review API: records the bodies sent to each action. */
function reviewApi(initial: QuotationDetail) {
  const sent: Record<string, unknown> = {};
  let current = initial;
  const action = (name: string, next: (body: Record<string, unknown>) => Partial<QuotationDetail>) =>
    http.post(`/api/quotations/q1/${name}/`, async ({ request }) => {
      const body = (await request.json()) as Record<string, unknown>;
      sent[name] = body;
      current = { ...current, ...next(body) };
      return HttpResponse.json(current);
    });
  server.use(
    http.get("/api/quotations/q1/", () => HttpResponse.json(current)),
    http.get("/api/calendar/holidays/", () => HttpResponse.json({ year: 2026, holidays: [] })),
    action("approve", () => ({ status: "APPROVED", is_editable: false, final_total: "6000000" })),
    action("modify", () => ({ status: "MODIFIED" })),
    action("reject", (body) => ({ status: "REJECTED", is_editable: false, rejection_reason: String(body.reason) })),
    action("customer", (body) => ({
      customer: body.customer_id ? { id: String(body.customer_id), tax_id: "900123456-8", name: "Colegio Prueba S.A.S.", is_active: true } : null,
    })),
  );
  return sent;
}

const renderReview = () =>
  renderPage(<QuotationReviewPage />, { route: "/cotizaciones/q1", path: "/cotizaciones/:quotationId" });

describe("QuotationReviewPage (4b)", () => {
  it("approves with a final price per item and the suggested dispatch date", async () => {
    signIn("ADMIN");
    const sent = reviewApi(detailOf({ suggested_dispatch_date: "2026-12-18" }));
    const { user } = renderReview();
    expect(await screen.findByText("Cotización COT-20261201-00001")).toBeInTheDocument();
    expect(screen.getByText("Pendiente de revisión")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Precio final de Silla escolar"), "150000");
    await user.click(screen.getByRole("button", { name: "Usar esta fecha" }));
    expect(screen.getByLabelText("Fecha de despacho")).toHaveValue("2026-12-18");
    await user.type(screen.getByLabelText("Condiciones comerciales"), "Pago a 30 días");

    await user.click(screen.getByRole("button", { name: "Aprobar" }));
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent("Total final: $6.000.000");
    expect(dialog).toHaveTextContent("Se enviará la cotización formal en PDF a ana.prueba@example.com.");
    await user.click(within(dialog).getByRole("button", { name: "Aprobar y enviar" }));

    expect(await screen.findByText("Aprobada")).toBeInTheDocument();
    expect(sent.approve).toEqual({
      prices: [{ item_id: "i1", final_unit_price: "150000" }],
      dispatch_date: "2026-12-18",
      commercial_terms: "Pago a 30 días",
    });
    expect(screen.queryByRole("button", { name: "Aprobar" })).not.toBeInTheDocument();
  });

  it("changing quantities must be saved (with a reason) before approving", async () => {
    signIn("ADMIN");
    const sent = reviewApi(detailOf());
    const { user } = renderReview();
    const quantity = await screen.findByLabelText("Cantidad de Silla escolar");

    await user.clear(quantity);
    expect(screen.getByText("Cada cantidad debe ser un número entero mayor que cero.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Guardar cambios" })).toBeDisabled();

    await user.type(quantity, "45");
    expect(screen.getByText("Cambió productos o cantidades: guarde los cambios antes de aprobar.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Aprobar" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Guardar cambios" }));
    await user.type(screen.getByLabelText("Motivo de la modificación"), "El colegio pidió 5 sillas más");
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Guardar cambios" }));
    expect(await screen.findByText("Modificada")).toBeInTheDocument();
    expect(sent.modify).toMatchObject({
      items: [{ product_id: "p1", quantity: 45, final_unit_price: null }],
      reason: "El colegio pidió 5 sillas más",
    });
  });

  it("rejects with a mandatory reason", async () => {
    signIn("ADMIN");
    const sent = reviewApi(detailOf());
    const { user } = renderReview();
    await user.click(await screen.findByRole("button", { name: "Rechazar" }));
    await user.type(screen.getByLabelText("Motivo del rechazo"), "Fuera del presupuesto");
    await user.click(screen.getByRole("button", { name: "Rechazar cotización" }));
    expect(await screen.findByText("Rechazada")).toBeInTheDocument();
    expect(sent.reject).toEqual({ reason: "Fuera del presupuesto" });
  });

  it("links the customer suggested by the NIT", async () => {
    signIn("ADMIN");
    const sent = reviewApi(
      detailOf({ suggested_customer: { id: "c1", tax_id: "900123456-8", name: "Colegio Prueba S.A.S.", is_active: true } }),
    );
    const { user } = renderReview();
    expect(await screen.findByText(/El NIT coincide con/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Vincular" }));
    expect(await screen.findByRole("link", { name: "Colegio Prueba S.A.S." })).toHaveAttribute(
      "href",
      "/clientes/900123456-8",
    );
    expect(sent.customer).toEqual({ customer_id: "c1" });
  });

  it("finds a customer by tax id and refuses to link an inactive one", async () => {
    signIn("ADMIN");
    reviewApi(detailOf());
    server.use(
      http.get("/api/customers/by-tax-id/:taxId/", ({ params }) =>
        params.taxId === "800111222"
          ? HttpResponse.json({ id: "c2", tax_id: "800111222-1", name: "Cliente Inactivo", is_active: false })
          : HttpResponse.json({ detail: "No existe un cliente con ese NIT.", errors: {} }, { status: 404 }),
      ),
    );
    const { user } = renderReview();
    const taxId = await screen.findByLabelText("NIT o documento del cliente");
    await user.type(taxId, "123");
    await user.click(screen.getByRole("button", { name: "Buscar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("No existe un cliente con ese NIT.");
    await user.clear(taxId);
    await user.type(taxId, "800111222");
    await user.click(screen.getByRole("button", { name: "Buscar" }));
    expect(await screen.findByText(/Inactivo: no se puede vincular/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Vincular" })).toBeDisabled();
  });

  it("an approved quotation is read-only", async () => {
    signIn("ADMIN");
    reviewApi(detailOf({ status: "APPROVED", is_editable: false, estimated_dispatch_date: "2026-12-18", dispatch_date_source: "MANUAL" }));
    renderReview();
    expect(await screen.findByText("Aprobada")).toBeInTheDocument();
    expect(screen.queryByLabelText("Precio final de Silla escolar")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Rechazar" })).not.toBeInTheDocument();
    expect(screen.getByText("Ingresada manualmente.")).toBeInTheDocument();
  });
});

describe("QuotationsPage (tray)", () => {
  it("lists quotations and filters by status", async () => {
    signIn("ADMIN");
    const queries: URLSearchParams[] = [];
    server.use(
      http.get("/api/quotations/", ({ request }) => {
        queries.push(new URL(request.url).searchParams);
        return HttpResponse.json(
          page([
            {
              id: "q1", number: "COT-20261201-00001", issued_at: "2026-12-01T15:00:00Z", status: "PENDING_REVIEW",
              requester_name: "Ana Prueba", requester_email: "ana.prueba@example.com", requester_phone: "3000000000",
              requester_institution: "Colegio Prueba", products: ["Silla escolar"], total_min: null, total_max: null,
              final_total: null, unpriced_items: 1, has_customer: false,
            },
          ]),
        );
      }),
    );
    const { user } = renderPage(<QuotationsPage />);
    expect(await screen.findByText("COT-20261201-00001")).toBeInTheDocument();
    expect(screen.getByText("1 sin precio")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Estado"), "APPROVED");
    await user.click(screen.getByRole("button", { name: "Buscar" }));
    await expect.poll(() => queries.at(-1)?.get("status")).toBe("APPROVED");
  });
});
