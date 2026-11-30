import { expect, test, type Locator, type Page } from "@playwright/test";

import { bogotaDate, newAccount, newProduct, newQuotation, signIn } from "./support.ts";

/** Presses Tab until ``target`` has the focus, and checks that the focus can be seen. */
async function tabTo(page: Page, target: Locator): Promise<void> {
  await expect(target).toBeVisible();
  for (let i = 0; i < 80; i++) {
    if (await target.evaluate((element) => element === document.activeElement)) {
      const visible = await target.evaluate((element) => {
        const style = getComputedStyle(element);
        return (style.outlineStyle !== "none" && style.outlineWidth !== "0px") || style.boxShadow !== "none";
      });
      expect(visible, `the focus of ${target} can be seen`).toBe(true);
      return;
    }
    await page.keyboard.press("Tab");
  }
  throw new Error(`The keyboard never reached ${target}`);
}

async function typeIn(page: Page, target: Locator, text: string): Promise<void> {
  await tabTo(page, target);
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.type(text);
}

async function press(page: Page, target: Locator, key = "Enter"): Promise<void> {
  await tabTo(page, target);
  await page.keyboard.press(key);
}

test("a quotation can be requested using only the keyboard", async ({ page }) => {
  const product = await newProduct();
  await page.goto("/cotizar");
  await typeIn(page, page.getByLabel("Nombre completo *"), "Solicitante Sintético");
  await typeIn(page, page.getByLabel("Correo electrónico *"), "solicitante@example.com");
  await typeIn(page, page.getByLabel("Teléfono celular *"), "3000000000");
  await press(page, page.getByRole("checkbox"), "Space");
  await press(page, page.getByRole("button", { name: "Continuar a productos" }));

  await typeIn(page, page.getByLabel("Buscar producto"), product.code);
  const card = page.getByRole("listitem").filter({ hasText: product.code });
  await expect(page.getByRole("listitem").filter({ hasText: "E2E-" })).toHaveCount(1);
  await typeIn(page, card.getByLabel("Cantidad"), "40");
  await press(page, card.getByRole("button", { name: "Agregar" }));
  await press(page, page.getByRole("button", { name: "Revisar resumen" }));
  await expect(page.getByRole("heading", { name: "Tu cotización preliminar está lista" })).toBeVisible();
});

test("a quotation can be reviewed and approved using only the keyboard", async ({ page }) => {
  const product = await newProduct();
  const quotation = await newQuotation([product]);
  await signIn(page, await newAccount("ADMIN"));
  await page.goto(`/cotizaciones/${quotation.id}`);

  // Esc closes a dialog without doing anything, and the focus goes back to its button.
  const reject = page.getByRole("button", { name: "Rechazar" });
  await press(page, reject);
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(reject).toBeFocused();

  // The fields are before the buttons: start again from the top of the page.
  await page.reload();
  await typeIn(page, page.getByLabel(`Precio final de ${product.name}`), "150000");
  const date = page.getByLabel("Fecha de despacho");
  await tabTo(page, date);
  // The order of day, month and year when typing depends on the browser: the date is set directly.
  await date.fill(bogotaDate(20));
  await press(page, page.getByRole("button", { name: "Aprobar", exact: true }));
  const dialog = page.getByRole("dialog");
  await press(page, dialog.getByRole("button", { name: "Aprobar y enviar" }));
  await expect(page.getByText("Aprobada", { exact: true })).toBeVisible();
});
