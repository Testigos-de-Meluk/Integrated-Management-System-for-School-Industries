import { expect, test } from "@playwright/test";

import { newAccount, newNit, newPassword, openMenu, signIn, uniqueId, waitForEmail, type Account } from "./support.ts";

const DENIED = "No tiene permisos para realizar esta acción.";

test("the Operador sees only what their role allows", async ({ page }) => {
  await signIn(page, await newAccount("OPERATOR"));
  const menu = page.getByRole("navigation").getByRole("link");
  // Grouped menu: Operación (Inicio, O.T., Odoo), then Datos maestros (Catálogo, Clientes).
  await expect(menu).toHaveText(["Inicio", "Órdenes de trabajo", "Exportación a Odoo", "Catálogo", "Clientes"]);
  await expect(page.getByText("Actividad reciente")).toHaveCount(0);

  // Writing the address does not skip the permission.
  for (const path of ["/cotizaciones", "/historial-precios", "/respaldos", "/bitacora", "/cuentas", "/informe-semanal"]) {
    await page.goto(path);
    await expect(page.getByText(DENIED), path).toBeVisible();
  }
  await page.goto("/catalogo");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("button", { name: "Nuevo producto" })).toHaveCount(0);
});

test("the Administrador creates an account, a product and a customer, and the log records it", async ({ page, browser }) => {
  const administrator = await newAccount("ADMIN");
  await signIn(page, administrator);
  const id = uniqueId();
  const created: Account = {
    name: `Persona Nueva ${id}`,
    email: `persona.${id.toLowerCase()}@example.com`,
    password: newPassword(),
  };

  await test.step("Account: the new person receives an email and can sign in", async () => {
    await openMenu(page, "Cuentas y permisos");
    await page.getByRole("button", { name: "Crear cuenta" }).click();
    const form = page.getByRole("dialog");
    await form.getByLabel("Nombre completo *").fill(created.name);
    await form.getByLabel("Correo electrónico *").fill(created.email);
    await form.getByLabel("Cargo *").fill("Operario");
    await form.getByLabel("Rol *").selectOption({ label: "Operador" });
    await form.getByLabel("Ingresarla manualmente").check();
    await form.getByLabel("Contraseña", { exact: true }).fill(created.password);
    await form.getByRole("button", { name: "Crear cuenta" }).click();
    await expect(form).toBeHidden();
    expect((await waitForEmail("Tu cuenta de acceso", created.email)).to).toEqual([created.email]);

    const context = await browser.newContext();
    const newPerson = await context.newPage();
    await signIn(newPerson, created);
    await expect(newPerson.getByText("Operador", { exact: true })).toBeVisible();
    await context.close();
  });

  await test.step("Product", async () => {
    await openMenu(page, "Catálogo");
    await page.getByRole("button", { name: "Nuevo producto" }).click();
    const form = page.getByRole("dialog");
    await form.getByLabel("Código *").fill(`NVO-${id}`);
    await form.getByLabel("Descripción o nombre *").fill(`Mesa nueva ${id}`);
    await form.getByRole("button", { name: "Registrar producto" }).click();
    await expect(form).toBeHidden();
    await page.getByLabel("Código", { exact: true }).fill(`NVO-${id}`);
    await page.getByRole("button", { name: "Buscar" }).click();
    await expect(page.getByRole("cell", { name: `Mesa nueva ${id}` })).toBeVisible();
  });

  await test.step("Customer", async () => {
    const taxId = newNit();
    await openMenu(page, "Clientes");
    await page.getByRole("button", { name: "Registrar cliente" }).click();
    const form = page.getByRole("dialog");
    await form.getByLabel("NIT *").fill(taxId);
    await form.getByLabel("Razón social *").fill(`Colegio Nuevo ${id}`);
    await form.getByLabel("Dirección (fiscal o de domicilio) *").fill("Calle 1 # 2-3");
    await form.getByLabel("Teléfono principal *").fill("6010000000");
    await form.getByLabel("Correo electrónico *").fill("compras@example.com");
    await form.getByRole("button", { name: "Registrar cliente" }).click();
    await expect(form).toBeHidden();
    await page.goto(`/clientes/${taxId}`);
    await expect(page.getByRole("heading", { name: `Colegio Nuevo ${id}` })).toBeVisible();
  });

  await test.step("Activity log", async () => {
    await openMenu(page, "Bitácora");
    await page.locator("form.filter-bar").getByLabel(/^Actor/).selectOption({ label: administrator.name });
    await page.getByRole("button", { name: "Buscar" }).click();
    const table = page.getByRole("table");
    await expect(table).toContainText(`NVO-${id}`);
    await expect(table).toContainText(administrator.name);
    expect(await page.locator("body").innerText()).not.toContain(created.password);
  });
});

test("a backup is generated and its integrity verified", async ({ page }) => {
  await signIn(page, await newAccount("ADMIN"));
  await openMenu(page, "Respaldos");
  await page.getByRole("button", { name: "Respaldar ahora" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Generar respaldo" }).click();

  const notice = page.getByText(/^Respaldo generado: IMSI-respaldo-.*\.enc\.$/);
  await expect(notice).toBeVisible({ timeout: 60_000 });
  const file = /IMSI-respaldo-\S+\.enc/.exec(await notice.innerText())![0];
  const row = page.getByRole("row").filter({ has: page.getByText(file, { exact: true }) });
  await expect(row).toContainText("Íntegro");
  // Verifying and restoring live in the row menu (⋮), apart from the safe download.
  await row.getByRole("button", { name: /^Más acciones/ }).click();
  await page.getByRole("menuitem", { name: "Verificar integridad ahora" }).click();
  await expect(page.getByText(`${file}: verificación exitosa, el respaldo está íntegro.`)).toBeVisible();

  const download = page.waitForEvent("download");
  await row.getByRole("button", { name: "Descargar" }).click();
  expect((await download).suggestedFilename()).toBe(file);
});
