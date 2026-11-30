/** Shared helpers: synthetic data through the API, and the real two-step login in the browser. */
import { createHmac, randomBytes, randomInt } from "node:crypto";
import { appendFileSync, readFileSync } from "node:fs";

import { expect, type Page } from "@playwright/test";

export const BASE_URL = "http://localhost:8080";
const MAILPIT_URL = "http://mailpit:8025";
export const TOKEN_FILE = "/tmp/e2e-preparation-token";

/** Every secret goes through here, so redact.mjs removes it from the public reports. */
export function secret<T extends string>(value: T): T {
  appendFileSync("/tmp/e2e-secrets.txt", `${value}\n`);
  return value;
}

// --- Authenticator app (RFC 6238) ----------------------------------------------------------------

const currentStep = () => Math.floor(Date.now() / 30_000);

export function totp(key: string, step = currentStep()): string {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...key].map((c) => alphabet.indexOf(c).toString(2).padStart(5, "0")).join("");
  const bytes = Buffer.from((bits.match(/.{8}/g) ?? []).map((b) => parseInt(b, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(step));
  const hash = createHmac("sha1", bytes).update(counter).digest();
  const offset = hash[hash.length - 1] & 0x0f;
  const code = (hash.readUInt32BE(offset) & 0x7fffffff) % 1_000_000;
  return secret(String(code).padStart(6, "0"));
}

// --- API (only to prepare data) --------------------------------------------------------------------

export async function call<T>(method: string, path: string, body?: unknown, token?: string): Promise<T> {
  const response = await fetch(`${BASE_URL}/api${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) throw new Error(`${method} ${path}: ${response.status} ${await response.text()}`);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

/** Calls the API as the account that prepares the data (signed in by global-setup.ts). */
export const prepare = <T>(method: string, path: string, body?: unknown) =>
  call<T>(method, path, body, readFileSync(TOKEN_FILE, "utf8"));

// --- Synthetic data --------------------------------------------------------------------------------

/** Unique in the run: the three browsers share one database. */
export const uniqueId = () => randomBytes(4).toString("hex").toUpperCase();

export const newPassword = () => secret(`Aa1#${randomBytes(9).toString("hex")}`);

/** A NIT with its DIAN check digit. */
export function newNit(): string {
  const digits = `9${randomInt(10_000_000, 99_999_999)}`;
  const weights = [3, 7, 13, 17, 19, 23, 29, 37, 41];
  const sum = [...digits].reverse().reduce((total, d, i) => total + Number(d) * weights[i], 0);
  const rest = sum % 11;
  return `${digits}-${rest < 2 ? rest : 11 - rest}`;
}

/** Date in Bogotá (YYYY-MM-DD), ``days`` from today. */
export const bogotaDate = (days = 0) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: "America/Bogota" }).format(Date.now() + days * 86_400_000);

export type Role = "ADMIN" | "OPERATOR";
export type Account = {
  name: string;
  email: string;
  password: string;
  /** Known after the first access. */
  key?: string;
  lastStep?: number;
};

export async function newAccount(role: Role): Promise<Account> {
  const id = uniqueId();
  const account = {
    name: `${role === "ADMIN" ? "Administradora" : "Operario"} ${id}`,
    email: `cuenta.${id.toLowerCase()}@example.com`,
    password: newPassword(),
  };
  await prepare("POST", "/users/", {
    full_name: account.name,
    email: account.email,
    job_title: "Cargo sintético",
    role,
    generate_password: false,
    password: account.password,
  });
  return account;
}

export type Product = { id: string; code: string; name: string };
export async function newProduct(name = "Silla sintética", prefix = "E2E"): Promise<Product> {
  const id = uniqueId();
  return prepare("POST", "/products/", { code: `${prefix}-${id}`, name: `${name} ${id}`, unit_of_measure: "Unidad" });
}

export type Customer = { id: string; tax_id: string; name: string };
export async function newCustomer(name = "Colegio Sintético"): Promise<Customer> {
  return prepare("POST", "/customers/", {
    customer_type: "LEGAL_ENTITY",
    tax_id: newNit(),
    name: `${name} ${uniqueId()}`,
    address: "Calle 1 # 2-3",
    primary_phone: "6010000000",
    email: "compras@example.com",
  });
}

export type Quotation = { id: string; number: string };
export async function newQuotation(products: Product[], institution = "Colegio Sintético"): Promise<Quotation> {
  return call("POST", "/chatbot/quotations/", {
    full_name: "Solicitante Sintético",
    email: "solicitante@example.com",
    phone: "300 000 0000",
    institution,
    data_consent: true,
    items: products.map((p) => ({ product_id: p.id, quantity: 40 })),
  });
}

export async function approve(quotation: Quotation): Promise<void> {
  const detail = await prepare<{ items: { id: string }[] }>("GET", `/quotations/${quotation.id}/`);
  await prepare("POST", `/quotations/${quotation.id}/approve/`, {
    prices: detail.items.map((i) => ({ item_id: i.id, final_unit_price: "150000" })),
    dispatch_date: bogotaDate(20),
  });
}

export async function newWorkOrder(quotation: Quotation, customer: Customer): Promise<{ id: string; number: string }> {
  return prepare("POST", "/work-orders/", { quotation_id: quotation.id, customer_id: customer.id });
}

// --- Browser ----------------------------------------------------------------------------------------

/** The real login. The first access links the authenticator; the next ones ask for a new code. */
export async function signIn(page: Page, account: Account, path = "/login"): Promise<void> {
  await page.goto(path);
  await page.getByLabel("Correo electrónico").fill(account.email);
  await page.getByLabel("Contraseña", { exact: true }).fill(account.password);
  await page.getByRole("button", { name: "Continuar" }).click();
  const code = page.getByLabel("Código de verificación");
  await expect(code).toBeVisible();

  if (!account.key) {
    const shown = page
      .locator("p", { hasText: "Clave para ingresarla manualmente" })
      .locator("xpath=following-sibling::p[1]");
    const text = secret((await shown.innerText()).trim());
    account.key = secret(text.replace(/\s/g, ""));
    account.lastStep = currentStep();
    await code.fill(totp(account.key, account.lastStep));
    await page.getByRole("button", { name: "Vincular autenticador" }).click();
  } else {
    // A code never works twice; the server accepts one step (30 s) of clock difference.
    account.lastStep = Math.max(currentStep(), (account.lastStep ?? 0) + 1);
    await code.fill(totp(account.key, account.lastStep));
    await page.getByRole("button", { name: "Verificar y entrar" }).click();
  }
  await expect(page.getByRole("button", { name: "Cerrar sesión" })).toBeVisible();
}

/** A link of the main menu (the home cards also link to the same screens). */
export const openMenu = (page: Page, name: string) =>
  page.getByRole("navigation").getByRole("link", { name, exact: true }).click();

export async function signOut(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Cerrar sesión" }).click();
  await expect(page.getByRole("button", { name: "Continuar" })).toBeVisible();
}

export type Email = { to: string[]; attachments: string[] };

/** Waits until the Celery worker has delivered the email whose subject contains ``subject``. */
export async function waitForEmail(subject: string, to?: string): Promise<Email> {
  const query = `subject:"${subject}"${to ? ` to:"${to}"` : ""}`;
  let found: Email | null = null;
  await expect
    .poll(
      async () => {
        const search = await fetch(`${MAILPIT_URL}/api/v1/search?query=${encodeURIComponent(query)}`);
        const [message] = ((await search.json()) as { messages: { ID: string }[] }).messages;
        if (!message) return false;
        const detail = (await (await fetch(`${MAILPIT_URL}/api/v1/message/${message.ID}`)).json()) as {
          To: { Address: string }[];
          Attachments: { FileName: string }[];
        };
        found = {
          to: detail.To.map((t) => t.Address),
          attachments: detail.Attachments.map((a) => a.FileName),
        };
        return true;
      },
      { message: `email "${subject}"`, timeout: 20_000 },
    )
    .toBe(true);
  return found!;
}
