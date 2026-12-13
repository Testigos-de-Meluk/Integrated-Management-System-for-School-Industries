import { writeFileSync } from "node:fs";

import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

import { openScreen, screens } from "./screens.ts";
import { newAccount, newProduct, signIn, signOut } from "./support.ts";

type Finding = { screen: string; rule: string; impact: string; help: string; elements: string[] };

/** WCAG 2.1 A and AA. Only selectors are kept: the HTML of an element could contain its value. */
async function check(page: Page, screen: string, findings: Finding[]): Promise<void> {
  // Not in the middle of a color transition: axe would measure a color that does not stay.
  await page.evaluate(async () => {
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
    await Promise.allSettled(document.getAnimations().map((animation) => animation.finished));
  });
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  for (const violation of violations) {
    findings.push({
      screen,
      rule: violation.id,
      impact: violation.impact ?? "unknown",
      help: violation.help,
      elements: violation.nodes.map((node) => node.target.join(" ")),
    });
  }
}

/** Critical and serious problems fail the test; the others are only reported. */
function report(name: string, project: string, checked: string[], findings: Finding[]): void {
  const path = `/reports/accessibility-${project}-${name}.json`;
  writeFileSync(path, JSON.stringify({ standard: "WCAG 2.1 AA (axe)", checked, findings }, null, 2));
  const blocking = findings
    .filter((f) => ["critical", "serious"].includes(f.impact))
    .map((f) => `${f.screen}: ${f.rule} (${f.impact}) in ${f.elements.slice(0, 4).join(" | ")}`);
  expect(blocking).toEqual([]);
}

test("the public pages and every step of the login have no serious accessibility problems", async ({ page }, testInfo) => {
  const findings: Finding[] = [];
  const checked: string[] = [];
  const now = async (screen: string) => {
    checked.push(screen);
    await check(page, screen, findings);
  };
  const product = await newProduct();
  const account = await newAccount("ADMIN");

  await page.goto("/cotizar");
  await now("quote: contact data");
  await page.getByRole("button", { name: "Continuar a productos" }).click();
  await expect(page.getByText("Este campo es obligatorio.").first()).toBeVisible();
  await now("quote: contact data with errors");
  await page.getByLabel("Nombre completo *").fill("Solicitante Sintético");
  await page.getByLabel("Correo electrónico *").fill("solicitante@example.com");
  await page.getByLabel("Teléfono celular *").fill("300 000 0000");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Continuar a productos" }).click();
  await page.getByLabel("Buscar producto").fill(product.name);
  const card = page.getByRole("listitem").filter({ hasText: product.code });
  await card.getByRole("button", { name: "Agregar" }).click();
  await expect(page.getByText(`1 × ${product.name}`)).toBeVisible();
  await now("quote: products");
  await page.getByRole("button", { name: "Generar cotización" }).click();
  await expect(page.getByRole("heading", { name: "Tu cotización preliminar está lista" })).toBeVisible();
  await now("quote: summary");

  await page.goto("/login");
  await now("login: password");
  await page.getByLabel("Correo electrónico").fill(account.email);
  await page.getByLabel("Contraseña", { exact: true }).fill(account.password);
  await page.getByRole("button", { name: "Continuar" }).click();
  await expect(page.getByAltText(/Código QR/)).toBeVisible();
  await now("login: link the authenticator");
  await signIn(page, account);
  await signOut(page);
  await page.getByLabel("Correo electrónico").fill(account.email);
  await page.getByLabel("Contraseña", { exact: true }).fill(account.password);
  await page.getByRole("button", { name: "Continuar" }).click();
  await expect(page.getByRole("button", { name: "Verificar y entrar" })).toBeVisible();
  await now("login: code");

  report("public", testInfo.project.name, checked, findings);
});

test("the main screens and dialogs have no serious accessibility problems", async ({ page }, testInfo) => {
  test.setTimeout(180_000);
  const findings: Finding[] = [];
  const checked: string[] = [];
  const list = await screens();
  await signIn(page, await newAccount("ADMIN"));
  for (const screen of list) {
    await openScreen(page, screen);
    checked.push(screen.name);
    await check(page, screen.name, findings);
  }

  const review = list.find((s) => s.name === "quotation-review")!.path;
  for (const [path, button] of [
    ["/catalogo", "Nuevo producto"],
    ["/clientes", "Registrar cliente"],
    ["/cuentas", "Crear cuenta"],
    ["/respaldos", "Respaldar ahora"],
    ["/ordenes-trabajo", "Generar O.T."],
    [review, "Rechazar"],
  ]) {
    await page.goto(path);
    await page.getByRole("button", { name: button, exact: true }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    checked.push(`dialog: ${button}`);
    await check(page, `dialog: ${button}`, findings);
  }

  // The home is different for the Operador.
  await page.goto("/"); // closes the last dialog
  await signOut(page);
  await signIn(page, await newAccount("OPERATOR"));
  await openScreen(page, list[0]);
  checked.push("home (Operador)");
  await check(page, "home (Operador)", findings);
  await expect(page.getByRole("link", { name: /Revisión y aprobación/ })).toHaveCount(0);

  report("application", testInfo.project.name, checked, findings);
});
