import { expect, test } from "@playwright/test";

import { newAccount, openMenu, signIn, signOut } from "./support.ts";

test.describe("Access (FR-01-01 … FR-01-06)", () => {
  test("first access links the authenticator; the next one asks for a code; logout closes the session", async ({ page }) => {
    const account = await newAccount("ADMIN");

    // A protected screen sends the visitor to the login, and back to it afterwards.
    await page.goto("/catalogo");
    await expect(page).toHaveURL(/\/login$/);

    await signIn(page, account);
    await expect(page.getByText(account.name, { exact: true })).toBeVisible(); // Home also has it in its activity

    // The refresh cookie keeps the session after a reload, and no token is left in the storage.
    await page.reload();
    await expect(page.getByText(account.name, { exact: true })).toBeVisible(); // Home also has it in its activity
    expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);
    const cookies = await page.context().cookies("http://localhost:8080/api/auth/");
    expect(cookies).toHaveLength(1);
    expect(cookies[0]).toMatchObject({ httpOnly: true, sameSite: "Strict", path: "/api/auth/" });

    await signOut(page);
    await page.goto("/catalogo");
    await expect(page).toHaveURL(/\/login$/);

    await signIn(page, account, "/catalogo");
    await expect(page).toHaveURL(/\/catalogo$/);
  });

  test("wrong credentials show a message and do not open the session", async ({ page }) => {
    const account = await newAccount("OPERATOR");
    await page.goto("/login");
    await page.getByLabel("Correo electrónico").fill(account.email);
    await page.getByLabel("Contraseña", { exact: true }).fill("Incorrecta#1");
    await page.getByRole("button", { name: "Continuar" }).click();
    await expect(page.getByText("Correo electrónico o contraseña incorrectos")).toBeVisible();
    await expect(page.getByLabel("Código de verificación")).toHaveCount(0);
  });

  test("one session per user: signing in on another computer closes the first one", async ({ page, browser }) => {
    const account = await newAccount("ADMIN");
    await signIn(page, account);

    const otherComputer = await browser.newContext();
    const otherPage = await otherComputer.newPage();
    await signIn(otherPage, account);

    await openMenu(page, "Catálogo");
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByText(/iniciado sesión|inició sesión|otro dispositivo/i)).toBeVisible();

    await openMenu(otherPage, "Catálogo");
    await expect(otherPage.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(otherPage).toHaveURL(/\/catalogo$/);
    await otherComputer.close();
  });
});
