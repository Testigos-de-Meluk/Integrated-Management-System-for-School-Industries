import { writeFileSync } from "node:fs";

import { expect, test, type Page } from "@playwright/test";

import { newAccount, signIn } from "../tests/support.ts";

/**
 * NFR-02-01: 95 % of the actions show their information in 2 s or less, "from the moment the user
 * executes the action until the information is visible on the screen", with 20 people working.
 * Locust is the 20 people (load/run.py); this is one more, with a real browser.
 *
 * The time is measured inside the page: from the click until the data is in it and the browser has
 * painted it. Nothing is cached: each round starts with a reload (not measured).
 */
const LIMIT_MS = 2000;
const SECONDS = 60 * Number(process.env.MINUTES ?? "1");
/** The simulated people are still arriving: they sign in and their first requests are slower. */
const ARRIVAL_SECONDS = 35;

const LIST = "tbody td:nth-child(2)"; // while it loads, a table only has one cell per row
const SCREENS: { name: string; menu: string; ready: string }[] = [
  { name: "home", menu: "Inicio", ready: "main ol li" },
  { name: "catalog", menu: "Catálogo", ready: LIST },
  { name: "customers", menu: "Clientes", ready: LIST },
  { name: "quotations", menu: "Cotizaciones", ready: LIST },
  { name: "work orders", menu: "Órdenes de trabajo", ready: LIST },
  { name: "export queue", menu: "Exportación a Odoo", ready: LIST },
  { name: "activity log", menu: "Bitácora", ready: LIST },
];

/** Clicks with ``action`` and returns the time until ``ready`` is painted on ``path``. */
async function measure(page: Page, ready: string, action: () => Promise<void>): Promise<number> {
  await page.evaluate((selector) => {
    const state = window as unknown as { measured?: Promise<number> };
    state.measured = new Promise<number>((resolve, reject) => {
      setTimeout(() => reject(new Error(`"${selector}" never appeared`)), 60_000);
      // Only the next click counts, from the event itself (not from Playwright's command).
      addEventListener(
        "click",
        (event) => {
          const start = event.timeStamp;
          const before = location.href;
          const check = () => {
            const element = location.href !== before ? document.querySelector(selector) : null;
            if (element && element.getBoundingClientRect().height > 0) {
              // Two frames later it has been painted.
              requestAnimationFrame(() => requestAnimationFrame(() => resolve(performance.now() - start)));
            } else requestAnimationFrame(check);
          };
          // After React has had the chance to remove the previous screen.
          requestAnimationFrame(() => requestAnimationFrame(check));
        },
        { capture: true, once: true },
      );
    });
  }, ready);
  await action();
  return page.evaluate(() => (window as unknown as { measured: Promise<number> }).measured);
}

type Sample = { name: string; ms: number };

/** Every screen once. Each one starts without cached data. */
async function visitAll(page: Page): Promise<Sample[]> {
  const samples: Sample[] = [];
  await page.goto("/informe-semanal"); // the reload empties the cache of the application
  await expect(page.getByText("Solicitudes recibidas")).toBeVisible();
  for (const screen of SCREENS) {
    const link = page.getByRole("navigation").getByRole("link", { name: screen.menu, exact: true });
    samples.push({ name: screen.name, ms: await measure(page, screen.ready, () => link.click()) });
    if (screen.name === "quotations") {
      const open = page.getByRole("row").nth(1).getByRole("link").first();
      // The titles of its sections: the list has none, and they are there whatever its status is
      // (a simulated employee may have approved it).
      const ready = "main h2";
      samples.push({ name: "quotation", ms: await measure(page, ready, () => open.click()) });
    }
    await page.waitForTimeout(300);
  }
  return samples;
}

test("the measurement notices a slow system in every screen", async ({ page }) => {
  // Otherwise it could be seeing the data of the previous screen, and any system would look fast.
  const delay = 1500;
  await signIn(page, await newAccount("ADMIN"));
  await page.route("**/api/**", async (route) => {
    await new Promise((done) => setTimeout(done, delay));
    await route.continue();
  });
  const samples = await visitAll(page);
  console.log(`With the API ${delay} ms slower: ${samples.map((s) => `${s.name} ${Math.round(s.ms)}`).join(", ")}`);
  expect(samples.filter((sample) => sample.ms < delay)).toEqual([]);
});

test("time until the information of each screen is visible", async ({ page }) => {
  const samples: Sample[] = [];
  await signIn(page, await newAccount("ADMIN"));
  await page.waitForTimeout(Math.max(0, ARRIVAL_SECONDS - performance.now() / 1000) * 1000);

  const end = Date.now() + SECONDS * 1000 * 0.7; // before Locust finishes
  let rounds = 0;
  while (Date.now() < end) {
    samples.push(...(await visitAll(page)));
    rounds += 1;
  }

  const describe = (values: number[]) => {
    const sorted = [...values].sort((a, b) => a - b);
    const percentile = (p: number) => Math.round(sorted[Math.ceil((sorted.length * p) / 100) - 1]);
    return {
      samples: sorted.length,
      p50_ms: percentile(50),
      p95_ms: percentile(95),
      p99_ms: percentile(99),
      max_ms: percentile(100),
      within_limit_percent: Math.round((10_000 * sorted.filter((v) => v <= LIMIT_MS).length) / sorted.length) / 100,
    };
  };
  const result = {
    rounds,
    ...describe(samples.map((s) => s.ms)),
    by_screen: Object.fromEntries(
      [...new Set(samples.map((s) => s.name))].map((name) => [
        name,
        describe(samples.filter((s) => s.name === name).map((s) => s.ms)),
      ]),
    ),
  };
  writeFileSync("/reports/screens.json", JSON.stringify(result, null, 2));
  console.log(JSON.stringify(result, null, 2));
  // Too few rounds would not prove anything.
  expect(rounds).toBeGreaterThanOrEqual(3);
});
