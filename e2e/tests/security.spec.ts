import { expect, test } from "@playwright/test";

import { openScreen, screens } from "./screens.ts";
import { newAccount, newProduct, signIn } from "./support.ts";

/** Security headers (phase 4b): they must protect without breaking any screen. */
test("every page sends the security headers and hides the server's version", async ({ request }) => {
  const home = await (await request.get("/")).text();
  const script = /src="(\/assets\/[^"]+\.js)"/.exec(home)![1];
  for (const path of ["/", "/login", "/cotizar", "/any/route", script]) {
    const headers = (await request.get(path)).headers();
    expect(headers["content-security-policy"], path).toContain("default-src 'self'");
    expect(headers["content-security-policy"], path).not.toContain("unsafe");
    expect(headers["content-security-policy"], path).toContain("frame-ancestors 'none'");
    expect(headers["x-frame-options"], path).toBe("DENY");
    expect(headers["x-content-type-options"], path).toBe("nosniff");
    expect(headers["referrer-policy"], path).toBe("same-origin");
    expect(headers["server"], path).toBe("nginx");
  }
  const api = (await request.get("/api/health/")).headers();
  expect(api).toMatchObject({ "x-content-type-options": "nosniff", "x-frame-options": "DENY", server: "nginx" });
});

test("text with HTML saved in the system is shown as text and never runs", async ({ page }) => {
  // "A" goes first in the catalog; the public portal finds it by its code.
  const attack = await newProduct("<img src=x onerror=window.attacked=1><script>window.attacked=1</script>", "A0");
  await page.goto("/cotizar");
  await page.getByLabel("Nombre completo *").fill("Solicitante Sintético");
  await page.getByLabel("Correo electrónico *").fill("solicitante@example.com");
  await page.getByLabel("Teléfono celular *").fill("3000000000");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Continuar a productos" }).click();
  await page.getByLabel("Buscar producto").fill(attack.code);
  await expect(page.getByText(attack.name)).toBeVisible();
  expect(await page.evaluate(() => "attacked" in window)).toBe(false);

  await signIn(page, await newAccount("ADMIN"), "/login");
  await page.goto("/catalogo");
  await page.getByLabel("Código", { exact: true }).fill(attack.code);
  await page.getByRole("button", { name: "Buscar" }).click();
  await expect(page.getByRole("cell", { name: attack.name })).toBeVisible();
  expect(await page.evaluate(() => "attacked" in window)).toBe(false);
});

test("the policy blocks an injected script, and no screen breaks it", async ({ page }) => {
  test.setTimeout(180_000);
  const violations: string[] = [];
  await page.exposeFunction("reportViolation", (text: string) => violations.push(text));
  await page.addInitScript(() => {
    document.addEventListener("securitypolicyviolation", (event) => {
      const report = (window as unknown as { reportViolation: (text: string) => void }).reportViolation;
      report(`${location.pathname}: ${event.effectiveDirective} ${event.blockedURI}`);
    });
  });

  const list = await screens();
  await page.goto("/cotizar");
  await expect(page.getByRole("textbox").first()).toBeVisible();
  await signIn(page, await newAccount("ADMIN")); // includes the QR code
  for (const screen of list) await openScreen(page, screen);

  // A file made in the browser (blob:) can still be downloaded.
  await page.goto("/informe-semanal");
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Descargar PDF" }).click();
  expect((await download).suggestedFilename()).toMatch(/\.pdf$/);
  expect(violations).toEqual([]);

  // What an attacker would try. It also proves that the list above would not stay empty.
  await page.evaluate(() => {
    const script = document.createElement("script");
    script.textContent = "window.injected = true";
    document.body.append(script);
  });
  await expect.poll(() => violations.join()).toContain("script-src");
  expect(await page.evaluate(() => "injected" in window)).toBe(false);
});
