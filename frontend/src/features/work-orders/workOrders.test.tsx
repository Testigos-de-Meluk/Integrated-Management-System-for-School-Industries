import { screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { page, renderPage, signIn } from "@/test/render";
import { server } from "@/test/server";

import type { AvailableQuotation, WorkOrderDetail } from "./api";
import { WorkOrderDetailPage } from "./WorkOrderDetailPage";
import { WorkOrdersPage } from "./WorkOrdersPage";

const items = [{ product_id: "p1", product_code: "SIL-501", description: "Silla escolar", unit_of_measure: "Unidad", quantity: 40 }];
const customer = { id: "c1", tax_id: "900123456-8", name: "Colegio Prueba S.A.S.", is_active: true };

function orderOf(overrides: Partial<WorkOrderDetail> = {}): WorkOrderDetail {
  return {
    id: "w1", number: "OT-20261201-00001", quotation_id: "q1", quotation_number: "COT-20261201-00001",
    customer_id: "c1", customer_tax_id: "900123456-8", customer_name: "Colegio Prueba S.A.S.", items,
    agreed_delivery_date: "2099-12-18", status: "PENDING", created_at: "2026-12-01T15:00:00Z",
    actual_dispatch_date: null, cancellation_reason: "", created_by_name: "Ana Prueba",
    can_edit: true, can_reconcile: false, can_cancel: true, was_exported: false,
    ...overrides,
  };
}

const quotation: AvailableQuotation = {
  id: "q1", number: "COT-20261201-00001", approved_at: "2026-12-01T15:00:00Z", requester_name: "Ana Prueba",
  requester_institution: "Colegio Prueba", requester_tax_id: "900123456-8", customer_id: null, customer_name: null,
  customer_active: null, dispatch_date: "2099-12-18", items,
};

const holidays = http.get("/api/calendar/holidays/", () => HttpResponse.json({ year: 2099, holidays: [] }));
const customerLookup = http.get("/api/customers/", () =>
  HttpResponse.json({ count: 1, page: 1, page_size: 8, total_pages: 1, results: [customer] }),
);

describe("WorkOrdersPage: generate an O.T. from an approved quotation (US 2.37)", () => {
  it("chooses the quotation and the customer, generates the O.T. and opens it", async () => {
    signIn("OPERATOR");
    let generated: unknown = null;
    server.use(
      holidays,
      customerLookup,
      http.get("/api/work-orders/", () => HttpResponse.json(page([]))),
      http.get("/api/work-orders/available-quotations/", () => HttpResponse.json(page([quotation]))),
      http.post("/api/work-orders/", async ({ request }) => {
        generated = await request.json();
        return HttpResponse.json(orderOf(), { status: 201 });
      }),
    );
    const { user } = renderPage(<WorkOrdersPage />, { route: "/ordenes-trabajo", path: "/ordenes-trabajo" });
    await user.click(screen.getByRole("button", { name: "Generar O.T." }));
    const dialog = screen.getByRole("dialog");
    await user.click(await within(dialog).findByRole("button", { name: /COT-20261201-00001/ }));

    expect(within(dialog).getByText("Tomada de la fecha de despacho de la cotización.")).toBeInTheDocument();
    const generate = within(dialog).getByRole("button", { name: "Generar O.T." });
    expect(generate).toBeDisabled(); // the quotation has no customer yet

    await user.type(within(dialog).getByLabelText("NIT o documento del cliente"), "900123456");
    // Suggestions while typing: choose the customer from the list.
    await user.click(await within(dialog).findByRole("button", { name: new RegExp(customer.name) }));
    await user.click(generate);

    expect(await screen.findByTestId("location")).toHaveTextContent("/ordenes-trabajo/w1");
    expect(generated).toEqual({ quotation_id: "q1", customer_id: "c1", agreed_delivery_date: "2099-12-18" });
  });

  it("explains when the quotation already has an active O.T.", async () => {
    signIn("OPERATOR");
    server.use(
      holidays,
      http.get("/api/work-orders/", () => HttpResponse.json(page([]))),
      http.get("/api/work-orders/available-quotations/", () =>
        HttpResponse.json(page([{ ...quotation, customer_id: "c1", customer_name: "Colegio Prueba S.A.S.", customer_active: true }])),
      ),
      http.post("/api/work-orders/", () =>
        HttpResponse.json(
          { detail: "La cotización ya tiene una orden de trabajo activa.", errors: {}, code: "ACTIVE_WORK_ORDER_EXISTS" },
          { status: 409 },
        ),
      ),
    );
    const { user } = renderPage(<WorkOrdersPage />);
    expect(await screen.findByText("Aún no hay órdenes de trabajo. Genere la primera desde una cotización aprobada.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Generar O.T." }));
    const dialog = screen.getByRole("dialog");
    await user.click(await within(dialog).findByRole("button", { name: /COT-20261201-00001/ }));
    await user.click(within(dialog).getByRole("button", { name: "Generar O.T." }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("La cotización ya tiene una orden de trabajo activa.");
  });
});

describe("WorkOrderDetailPage (US 2.38 … US 2.40)", () => {
  function detailApi(initial: WorkOrderDetail) {
    const sent: Record<string, unknown> = {};
    let current = initial;
    server.use(
      holidays,
      customerLookup,
      http.get("/api/products/", () => HttpResponse.json(page([]))),
      http.get("/api/work-orders/w1/", () => HttpResponse.json(current)),
      http.patch("/api/work-orders/w1/", async ({ request }) => {
        sent.update = await request.json();
        return HttpResponse.json(current);
      }),
      http.post("/api/work-orders/w1/cancel/", async ({ request }) => {
        sent.cancel = await request.json();
        const body = sent.cancel as { reason: string };
        current = { ...current, status: "CANCELLED", cancellation_reason: body.reason, can_edit: false, can_cancel: false, can_reconcile: false };
        return HttpResponse.json(current);
      }),
      http.post("/api/work-orders/w1/reconcile/", async ({ request }) => {
        sent.reconcile = await request.json();
        current = { ...current, status: "RECONCILED", actual_dispatch_date: "2026-12-01", can_reconcile: false, can_cancel: false };
        return HttpResponse.json(current);
      }),
    );
    return sent;
  }

  const renderDetail = () =>
    renderPage(<WorkOrderDetailPage />, { route: "/ordenes-trabajo/w1", path: "/ordenes-trabajo/:workOrderId" });

  it("edits a pending O.T.: quantities and agreed date", async () => {
    signIn("OPERATOR");
    const sent = detailApi(orderOf({ customer_id: "c1" }));
    const { user } = renderDetail();
    const quantity = await screen.findByLabelText("Cantidad de Silla escolar");
    await user.clear(quantity);
    expect(screen.getByText("Cada cantidad debe ser mayor que cero.")).toBeInTheDocument();
    await user.type(quantity, "50");
    await user.click(screen.getByRole("button", { name: "Guardar cambios" }));
    expect(await screen.findByText("Cambios guardados.")).toBeInTheDocument();
    expect(sent.update).toEqual({
      customer_id: "c1",
      items: [{ product_id: "p1", quantity: 50 }],
      agreed_delivery_date: "2099-12-18",
    });
  });

  it("annulling an exported O.T. warns to annul it in Odoo too", async () => {
    signIn("ADMIN");
    const sent = detailApi(orderOf({ status: "REGISTERED_IN_ACCOUNTING", can_edit: false, can_reconcile: true, was_exported: true }));
    const { user } = renderDetail();
    await user.click(await screen.findByRole("button", { name: "Anular" }));
    expect(screen.getByText(/anúlela también manualmente en Odoo/)).toBeInTheDocument();
    await user.type(screen.getByLabelText("Motivo de la anulación"), "El colegio canceló el pedido");
    await user.click(screen.getByRole("button", { name: "Anular orden de trabajo" }));
    expect(await screen.findByText(/Motivo: El colegio canceló el pedido/)).toBeInTheDocument();
    expect(sent.cancel).toEqual({ reason: "El colegio canceló el pedido" });
  });

  it("reconciles with the real dispatch date", async () => {
    signIn("OPERATOR");
    const sent = detailApi(orderOf({ status: "REGISTERED_IN_ACCOUNTING", can_edit: false, can_reconcile: true }));
    const { user } = renderDetail();
    await user.click(await screen.findByRole("button", { name: "Marcar como Conciliada" }));
    const dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Marcar como Conciliada" }));
    expect(await screen.findByText("Orden de trabajo conciliada.")).toBeInTheDocument();
    expect(sent.reconcile).toEqual({ actual_dispatch_date: expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/) });
  });

  it("shows the server's message when the O.T. does not exist", async () => {
    signIn("OPERATOR");
    server.use(http.get("/api/work-orders/w1/", () => HttpResponse.json({ detail: "La orden de trabajo no existe.", errors: {} }, { status: 404 })));
    renderDetail();
    expect(await screen.findByText("La orden de trabajo no existe.")).toBeInTheDocument();
  });
});
