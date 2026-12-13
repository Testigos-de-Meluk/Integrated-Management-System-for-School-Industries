import { expect, test, type Locator, type Page } from "@playwright/test";

import { bogotaDate, newAccount, newProduct, newQuotation, signIn } from "./support.ts";

/**
 * Contrast of the focus indicator with the background around the element (WCAG 1.4.11 asks for
 * 3:1; axe does not measure it). The browser's own outline is accepted as it is.
 */
function focusContrast(target: Locator): Promise<number> {
  return target.evaluate((element) => {
    const context = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;
    /** Any CSS color (oklch included) over white, as sRGB. */
    const rgb = (color: string) => {
      context.fillStyle = "#fff";
      context.fillRect(0, 0, 1, 1);
      context.fillStyle = color;
      context.fillRect(0, 0, 1, 1);
      return [...context.getImageData(0, 0, 1, 1).data].slice(0, 3);
    };
    const luminance = (color: string) => {
      const [r, g, b] = rgb(color).map((value) => {
        const channel = value / 255;
        return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };

    let parent = element.parentElement;
    while (parent && /^(transparent|rgba\(0, 0, 0, 0\))$/.test(getComputedStyle(parent).backgroundColor)) {
      parent = parent.parentElement;
    }
    const background = luminance(parent ? getComputedStyle(parent).backgroundColor : "#fff");
    const contrast = (color: string) => {
      const value = luminance(color);
      return (Math.max(value, background) + 0.05) / (Math.min(value, background) + 0.05);
    };

    const style = getComputedStyle(element);
    if (style.outlineStyle === "auto") return 21;
    const found = [0];
    if (style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0) found.push(contrast(style.outlineColor));
    // "<color> 0px 0px 0px 2px, …": only the rings that are drawn (spread of 1 px or more).
    for (const [, color, spread] of style.boxShadow.matchAll(/((?:[a-z]+\([^)]*\))|#\w+) 0px 0px 0px ([\d.]+)px/g)) {
      if (parseFloat(spread) >= 1) found.push(contrast(color));
    }
    return Math.max(...found);
  });
}

/** Presses Tab until ``target`` has the focus, and checks that the focus can be seen. */
async function tabTo(page: Page, target: Locator): Promise<void> {
  await expect(target).toBeVisible();
  for (let i = 0; i < 80; i++) {
    if (await target.evaluate((element) => element === document.activeElement)) {
      // Polled: the color can be in the middle of a transition.
      await expect.poll(() => focusContrast(target), `focus contrast of ${target}`).toBeGreaterThanOrEqual(3);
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

test("the focus border of a field has enough contrast, also with an error, and the check finds a light one", async ({ page }) => {
  await page.goto("/cotizar");
  const name = page.getByLabel("Nombre completo *");
  await name.focus();
  await expect.poll(() => focusContrast(name)).toBeGreaterThanOrEqual(3);
  await page.getByRole("button", { name: "Continuar a productos" }).click();
  await expect(page.getByText("Este campo es obligatorio.").first()).toBeVisible();
  await name.focus();
  await expect.poll(() => focusContrast(name)).toBeGreaterThanOrEqual(3);

  // The old border (slate-200, about 1.2:1) and no border at all.
  await name.evaluate((element) => (element.style.boxShadow = "0 0 0 2px oklch(0.929 0.013 255.508)"));
  expect(await focusContrast(name)).toBeLessThan(1.5);
  await name.evaluate((element) => (element.style.boxShadow = "none"));
  expect(await focusContrast(name)).toBe(0);
});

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
  await press(page, page.getByRole("button", { name: "Generar cotización" }));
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
