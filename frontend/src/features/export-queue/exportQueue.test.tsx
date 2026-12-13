import { screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { page, renderPage, signIn } from "@/test/render";
import { server } from "@/test/server";

import type { ExportBatch, QueueEntry } from "./api";
import { ExportQueuePage } from "./ExportQueuePage";

const entry = (n: number): QueueEntry => ({
  work_order_id: `w${n}`,
  number: `OT-20261201-0000${n}`,
  quotation_number: `COT-20261201-0000${n}`,
  created_at: "2026-12-01T15:00:00Z",
  enqueued_at: "2026-12-01T15:00:00Z",
  customer_tax_id: "900123456-8",
  customer_name: "Colegio Prueba S.A.S.",
  items: [{ product_code: "SIL-501", description: "Silla escolar", unit_of_measure: "Unidad", quantity: 40 }],
  agreed_delivery_date: "2026-12-18",
});

const batch: ExportBatch = {
  id: "b1",
  file_name: "IMSI-Odoo-20261201-100000.xlsx",
  created_at: "2026-12-01T15:00:00Z",
  created_by_name: "Ana Prueba",
  work_orders: [
    { work_order_id: "w1", number: "OT-20261201-00001", customer_name: "Colegio Prueba S.A.S.", status: "REGISTERED_IN_ACCOUNTING", cancelled_after_export: false },
    { work_order_id: "w2", number: "OT-20261201-00002", customer_name: "Colegio Prueba S.A.S.", status: "CANCELLED", cancelled_after_export: true },
  ],
};

const xlsx = () =>
  new HttpResponse("xlsx", { headers: { "Content-Disposition": `attachment; filename="${batch.file_name}"` } });

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => "blob:test");
  URL.revokeObjectURL = vi.fn();
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
});

describe("ExportQueuePage: export work orders to Odoo (5c, 5d)", () => {
  it("selects work orders, confirms, generates the file and downloads it", async () => {
    signIn("OPERATOR");
    let exported: unknown = null;
    server.use(
      http.get("/api/accounting-export/queue/", () => HttpResponse.json(page([entry(1), entry(2), entry(3)]))),
      http.post("/api/accounting-export/batches/", async ({ request }) => {
        exported = await request.json();
        return HttpResponse.json(batch, { status: 201 });
      }),
      http.get("/api/accounting-export/batches/b1/file/", xlsx),
    );
    const { user } = renderPage(<ExportQueuePage />);
    expect(await screen.findByText("Ninguna orden seleccionada.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generar archivo para Odoo" })).toBeDisabled();

    await user.click(screen.getByLabelText("Seleccionar todas las de esta página"));
    await user.click(screen.getByLabelText("Seleccionar OT-20261201-00003"));
    expect(screen.getByText(/2 órdenes seleccionadas: OT-20261201-00001, OT-20261201-00002/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Generar archivo para Odoo" }));
    const dialog = screen.getByRole("dialog");
    // Regression: the plural was written "ordenes" (without the accent).
    expect(dialog).toHaveTextContent("Se generará un archivo con 2 órdenes de trabajo");
    expect(dialog).toHaveTextContent("Quedarán como «Registrada en Odoo»");
    await user.click(within(dialog).getByRole("button", { name: "Generar y descargar" }));

    expect(await screen.findByRole("status")).toHaveTextContent(
      `Se generó ${batch.file_name} con 2 orden(es); ya están «Registrada en Odoo».`,
    );
    expect(exported).toEqual({ work_order_ids: ["w1", "w2"] });
    expect(HTMLAnchorElement.prototype.click).toHaveBeenCalled();
  });

  it("explains a 409 when another user exported or annulled one of them", async () => {
    signIn("OPERATOR");
    server.use(
      http.get("/api/accounting-export/queue/", () => HttpResponse.json(page([entry(1)]))),
      http.post("/api/accounting-export/batches/", () =>
        HttpResponse.json(
          { detail: "Estas órdenes ya no están pendientes: OT-20261201-00001.", errors: {}, code: "WORK_ORDERS_NOT_PENDING" },
          { status: 409 },
        ),
      ),
    );
    const { user } = renderPage(<ExportQueuePage />);
    await user.click(await screen.findByLabelText("Seleccionar OT-20261201-00001"));
    expect(screen.getByText("1 orden seleccionada: OT-20261201-00001")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Generar archivo para Odoo" }));
    expect(screen.getByRole("dialog")).toHaveTextContent("Se generará un archivo con 1 orden de trabajo");
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Generar y descargar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Estas órdenes ya no están pendientes: OT-20261201-00001.");
  });

  it("says when the file was generated but could not be downloaded", async () => {
    signIn("OPERATOR");
    server.use(
      http.get("/api/accounting-export/queue/", () => HttpResponse.json(page([entry(1)]))),
      http.post("/api/accounting-export/batches/", () => HttpResponse.json(batch, { status: 201 })),
      http.get("/api/accounting-export/batches/b1/file/", () => HttpResponse.json({ detail: "x", errors: {} }, { status: 500 })),
    );
    const { user } = renderPage(<ExportQueuePage />);
    await user.click(await screen.findByLabelText("Seleccionar OT-20261201-00001"));
    await user.click(screen.getByRole("button", { name: "Generar archivo para Odoo" }));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Generar y descargar" }));
    expect(await screen.findByRole("status")).toHaveTextContent("pero no se pudo descargar");
  });

  it("lists exported batches, flags annulled O.T.s and warns before downloading again", async () => {
    signIn("OPERATOR");
    let downloads = 0;
    server.use(
      http.get("/api/accounting-export/queue/", () => HttpResponse.json(page([]))),
      http.get("/api/accounting-export/batches/", () => HttpResponse.json(page([batch]))),
      http.get("/api/accounting-export/batches/b1/file/", () => {
        downloads += 1;
        return xlsx();
      }),
    );
    const { user } = renderPage(<ExportQueuePage />);
    await user.click(screen.getByRole("tab", { name: "Lotes exportados" }));
    expect(await screen.findByText(batch.file_name)).toBeInTheDocument();
    expect(screen.getByText("Anulada después de exportar: anúlela también en Odoo")).toBeInTheDocument();
    expect(screen.getByText("Registrada en Odoo")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^Descargar de nuevo/ }));
    expect(screen.getByRole("dialog")).toHaveTextContent("duplicará los pedidos de venta");
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Descargar" }));
    await vi.waitFor(() => expect(downloads).toBe(1));
  });
});
