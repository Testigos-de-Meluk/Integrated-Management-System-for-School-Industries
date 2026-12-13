import { readFileSync } from "node:fs";

import { expect, test } from "@playwright/test";

import { bogotaDate, newAccount, newCustomer, newProduct, openMenu, signIn, uniqueId, waitForEmail } from "./support.ts";

test("from the public quotation to the reconciled work order, with three people", async ({ page, browser }) => {
  test.setTimeout(180_000);
  const product = await newProduct();
  const customer = await newCustomer();
  const administrator = await newAccount("ADMIN");
  const operator = await newAccount("OPERATOR");
  const requester = `solicitante.${uniqueId().toLowerCase()}@example.com`;
  let quotation = "";
  let workOrder = "";

  await test.step("The customer requests a quotation without an account", async () => {
    await page.goto("/cotizar");
    await page.getByLabel("Nombre completo *").fill("Solicitante Sintético");
    await page.getByLabel("Correo electrónico *").fill(requester);
    await page.getByLabel("Teléfono celular *").fill("300 000 0000");
    await page.getByLabel("NIT (opcional)").fill(customer.tax_id);
    await page.getByRole("checkbox").check();
    await page.getByRole("button", { name: "Continuar a productos" }).click();

    await page.getByLabel("Buscar producto").fill(product.name);
    const card = page.getByRole("listitem").filter({ hasText: product.code });
    await card.getByLabel("Cantidad").fill("40");
    await card.getByRole("button", { name: "Agregar" }).click();
    await expect(page.getByText(`40 × ${product.name}`)).toBeVisible();
    await page.getByRole("button", { name: "Generar cotización" }).click();

    await expect(page.getByRole("heading", { name: "Tu cotización preliminar está lista" })).toBeVisible();
    quotation = /COT-\d{8}-\d{5}/.exec(await page.locator("body").innerText())![0];

    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: "Descargar PDF preliminar" }).click();
    const file = await (await download).path();
    expect(readFileSync(file).subarray(0, 4).toString()).toBe("%PDF");
    await page.getByRole("button", { name: "Recibir por correo" }).click();
    await expect(page.getByText(`Enviamos la cotización a ${requester}.`)).toBeVisible();
    expect((await waitForEmail(`Cotización preliminar ${quotation}`)).to).toEqual([requester]);
  });

  await test.step("The administrator links the customer and approves", async () => {
    const context = await browser.newContext();
    const admin = await context.newPage();
    await signIn(admin, administrator);
    await openMenu(admin, "Cotizaciones");
    await admin.getByRole("row").filter({ hasText: quotation }).getByRole("link").first().click();
    await expect(admin.getByRole("heading", { name: new RegExp(quotation) })).toBeVisible();

    await expect(admin.getByText(/El NIT coincide con/)).toBeVisible();
    await admin.getByRole("button", { name: "Vincular" }).click();
    await expect(admin.getByRole("link", { name: customer.name })).toBeVisible();

    await admin.getByLabel(`Precio final de ${product.name}`).fill("150000");
    await admin.getByLabel("Fecha de despacho").fill(bogotaDate(20));
    await admin.getByRole("button", { name: "Aprobar", exact: true }).click();
    const dialog = admin.getByRole("dialog");
    await expect(dialog).toContainText("$6.000.000");
    await dialog.getByRole("button", { name: "Aprobar y enviar" }).click();
    await expect(admin.getByText("Aprobada", { exact: true })).toBeVisible();

    const email = await waitForEmail(`Cotización ${quotation} aprobada`);
    expect(email.to).toEqual([requester]);
    expect(email.attachments).toEqual([expect.stringMatching(/\.pdf$/)]);
    await context.close();
  });

  await test.step("The operator generates the work order, exports it to Odoo and reconciles it", async () => {
    const context = await browser.newContext();
    const plant = await context.newPage();
    await signIn(plant, operator);
    await openMenu(plant, "Órdenes de trabajo");
    await plant.getByRole("button", { name: "Generar O.T." }).click();
    const dialog = plant.getByRole("dialog");
    await dialog.getByLabel("Buscar cotización").fill(quotation);
    await dialog.getByRole("button", { name: new RegExp(quotation) }).click();
    await expect(dialog).toContainText(customer.name);
    await dialog.getByRole("button", { name: "Generar O.T." }).click();
    await expect(plant).toHaveURL(/\/ordenes-trabajo\/[0-9a-f-]{36}$/);
    const detailUrl = plant.url();
    // The address changes before the detail replaces the list.
    const heading = plant.getByRole("heading", { level: 1, name: /OT-\d{8}-\d{5}/ });
    await expect(heading).toBeVisible();
    workOrder = /OT-\d{8}-\d{5}/.exec(await heading.innerText())![0];
    await expect(plant.getByText("Pendiente", { exact: true })).toBeVisible();

    await openMenu(plant, "Exportación a Odoo");
    await plant.getByLabel(`Seleccionar ${workOrder}`).check();
    await plant.getByRole("button", { name: "Generar archivo para Odoo" }).click();
    const download = plant.waitForEvent("download");
    await plant.getByRole("dialog").getByRole("button", { name: "Generar y descargar" }).click();
    const file = await download;
    expect(file.suggestedFilename()).toMatch(/^IMSI-Odoo-\d{8}-\d{6}\.xlsx$/);
    expect(readFileSync(await file.path()).subarray(0, 2).toString()).toBe("PK");
    await expect(plant.getByRole("status")).toContainText("ya están «Registrada en Odoo»");
    await expect(plant.getByLabel(`Seleccionar ${workOrder}`)).toHaveCount(0);

    await plant.goto(detailUrl);
    await expect(plant.getByText("Registrada en Odoo", { exact: true })).toBeVisible();
    await plant.getByRole("button", { name: "Marcar como Conciliada" }).click();
    await plant.getByRole("dialog").getByRole("button", { name: "Marcar como Conciliada" }).click();
    await expect(plant.getByText("Orden de trabajo conciliada.")).toBeVisible();

    // The customer's 360° profile now has the order.
    await plant.goto(`/clientes/${customer.tax_id}`);
    await plant.getByRole("tab", { name: "Órdenes de trabajo" }).click();
    await expect(plant.getByText(workOrder)).toBeVisible();
    await context.close();
  });
});
