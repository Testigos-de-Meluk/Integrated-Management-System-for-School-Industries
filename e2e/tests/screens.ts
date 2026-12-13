/**
 * The main screens, filled with long synthetic texts: empty tables would hide layout and
 * accessibility problems. Used by accessibility.spec.ts and layout.spec.ts.
 */
import { expect, type Page } from "@playwright/test";

import { approve, newCustomer, newProduct, newQuotation, newWorkOrder, prepare } from "./support.ts";

export type Screen = {
  name: string;
  path: string;
  /**
   * Something that only appears when the data has loaded. Without it: the first row of the table
   * (a given record may be on another page, because all the tests share one database).
   */
  ready?: string;
  /** Opens the part of the screen to check (a tab, a batch…). */
  open?: (page: Page) => Promise<void>;
};

// They sort first in their lists (product code "A-…", customer "Academia…"), so the long texts are
// always on the first page.
const LONG_PRODUCT = "Mesa bipersonal para preescolar con superficie laminada y estructura metálica reforzada";
const LONG_NAME = "Academia Institucional Departamental Rural Nuestra Señora del Rosario Sede Principal";

async function build(): Promise<Screen[]> {
  const products = [await newProduct(LONG_PRODUCT, "A"), await newProduct("Silla"), await newProduct("Tablero acrílico")];
  const customer = await newCustomer(LONG_NAME);
  const [approved, queued, exported] = [
    await newQuotation(products, LONG_NAME),
    await newQuotation(products, LONG_NAME),
    await newQuotation(products, LONG_NAME),
  ];
  for (const quotation of [approved, queued, exported]) await approve(quotation);
  // Requested after the approvals, so its prices already come from the history.
  const pending = await newQuotation(products, LONG_NAME);
  const queuedOrder = await newWorkOrder(queued, customer);
  const exportedOrder = await newWorkOrder(exported, customer);
  await prepare("POST", "/accounting-export/batches/", { work_order_ids: [exportedOrder.id] });
  await prepare("POST", `/customers/${customer.id}/notes/`, { content: "Prefiere entregas en la mañana." });
  const backups = await prepare<{ count: number }>("GET", "/backups/");
  if (backups.count === 0) await prepare("POST", "/backups/");

  return [
    { name: "home", path: "/", ready: "Flujo de pedidos" },
    { name: "weekly-report", path: "/informe-semanal", ready: "Solicitudes recibidas" },
    { name: "catalog", path: "/catalogo" },
    { name: "customers", path: "/clientes" },
    { name: "customer-profile", path: `/clientes/${customer.tax_id}`, ready: "Prefiere entregas en la mañana." },
    { name: "quotations", path: "/cotizaciones" },
    { name: "quotation-review", path: `/cotizaciones/${pending.id}`, ready: "Según su historial" },
    { name: "quotation-approved", path: `/cotizaciones/${approved.id}`, ready: "$18.000.000" },
    { name: "work-orders", path: "/ordenes-trabajo" },
    { name: "work-order-edit", path: `/ordenes-trabajo/${queuedOrder.id}`, ready: "Guardar cambios" },
    { name: "work-order-exported", path: `/ordenes-trabajo/${exportedOrder.id}`, ready: "Registrada en Odoo" },
    { name: "export-queue", path: "/exportacion-odoo" },
    {
      name: "export-batches",
      path: "/exportacion-odoo",
      ready: exportedOrder.number,
      open: (page) => page.getByRole("tab", { name: "Lotes exportados" }).click(),
    },
    {
      name: "price-history",
      path: "/historial-precios",
      ready: "Mesa trapezoidal para preescolar con bandeja",
      open: async (page) => {
        // The review is a page of its own, opened from the row's link.
        await page.getByRole("row", { name: /chat-sintetico/ }).getByRole("link").click();
      },
    },
    { name: "backups", path: "/respaldos" },
    { name: "activity-log", path: "/bitacora" },
    { name: "accounts", path: "/cuentas" },
  ];
}

let cached: Promise<Screen[]> | null = null;
/** Built once per worker. */
export const screens = () => (cached ??= build());

export async function openScreen(page: Page, screen: Screen): Promise<void> {
  await page.goto(screen.path);
  await screen.open?.(page);
  // While it loads (or is empty), a table only has one cell per row.
  const loaded = screen.ready ? page.getByText(screen.ready) : page.locator("tbody td:nth-child(2)");
  await expect(loaded.first(), screen.name).toBeVisible();
}
