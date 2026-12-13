import { expect, test, type Page } from "@playwright/test";

import { openScreen, screens } from "./screens.ts";
import { newAccount, signIn } from "./support.ts";

/**
 * NFR-03-01: from 1366 × 768 px, without horizontal scrolling or hidden actions. What a web page
 * really gets on those screens is smaller: Windows' scroll bar takes 17 px, and the taskbar and
 * the browser's own bars take about 135 px of the height. (Test browsers hide the scroll bar.)
 */
const SMALL = { width: 1366 - 17, height: 768 - 135 };
const LARGE = { width: 1920 - 17, height: 1080 - 135 };

/**
 * Everything that forces the user to scroll sideways, that is cut off or out of the screen, or that
 * sticks out of its own box (form, card, cell…).
 */
function problems(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const found: string[] = [];
    const root = document.documentElement;
    if (root.scrollWidth > root.clientWidth + 1) {
      found.push(`the page is ${root.scrollWidth} px wide (available: ${root.clientWidth})`);
    }
    for (const element of document.querySelectorAll<HTMLElement>("body *")) {
      const style = getComputedStyle(element);
      const box = element.getBoundingClientRect();
      if (box.width <= 1 || box.height <= 1 || style.visibility === "hidden") continue; // e.g. sr-only
      const label = `<${element.tagName.toLowerCase()}> "${(element.innerText ?? "").trim().replace(/\s+/g, " ").slice(0, 40)}"`;
      const field = ["INPUT", "SELECT", "TEXTAREA"].includes(element.tagName);
      if (!field && style.overflowX !== "visible" && element.scrollWidth > element.clientWidth + 1) {
        found.push(`${label}: content of ${element.scrollWidth} px in ${element.clientWidth} px (${style.overflowX})`);
      }
      if (!field && !["BUTTON", "A"].includes(element.tagName)) continue;
      if (box.right > root.clientWidth + 1 || box.left < -1) {
        found.push(`${label}: out of the screen (${Math.round(box.left)}–${Math.round(box.right)} px)`);
      }
      const container = element.parentElement?.closest("form, section, aside, dialog, td, th, li");
      if (container) {
        // Its content area: a control over the padding already looks wrong.
        const limit = container.getBoundingClientRect();
        const right = limit.right - parseFloat(getComputedStyle(container).paddingRight);
        if (box.right > right + 1) found.push(`${label}: sticks out of its box by ${Math.round(box.right - right)} px`);
      }
    }
    return found;
  });
}

test("the check itself finds each kind of problem", async ({ page }) => {
  await page.setViewportSize(SMALL);
  await page.setContent("<main><form style='width:300px'><button>Bien</button></form></main>");
  expect(await problems(page)).toEqual([]);

  await page.setContent("<div style='width:1500px'>Página ancha</div>");
  expect((await problems(page)).join()).toContain("the page is");
  await page.setContent("<div style='width:300px;overflow-x:auto'><table style='width:900px'><tr><td>x</table></div>");
  expect((await problems(page)).join()).toContain("content of 900 px in 300 px (auto)");
  await page.setContent("<div style='width:100px;overflow:hidden;white-space:nowrap'>Información que queda oculta</div>");
  expect((await problems(page)).join()).toContain("(hidden)");
  await page.setContent("<form style='width:100px'><button style='width:200px'>Limpiar</button></form>");
  expect((await problems(page)).join()).toContain("sticks out of its box");
  await page.setContent("<button style='position:fixed;left:1300px;width:100px'>Guardar</button>");
  expect((await problems(page)).join()).toContain("out of the screen");
});

for (const [size, viewport] of Object.entries({ "1366x768": SMALL, "1920x1080": LARGE })) {
  test(`every main screen fits at ${size} without horizontal scrolling`, async ({ page }, testInfo) => {
    test.setTimeout(180_000);
    const list = await screens();
    await page.setViewportSize(viewport);
    await signIn(page, await newAccount("ADMIN"));
    for (const screen of list) {
      await openScreen(page, screen);
      expect.soft(await problems(page), `${screen.name} at ${size}`).toEqual([]);
      // Evidence: synthetic data only, and no screen here shows passwords, codes or keys.
      if (testInfo.project.name === "chromium") {
        await page.screenshot({ path: `/reports/screens/${size}-${screen.name}.png` });
      }
    }
  });
}

test("the public pages fit at 1366x768", async ({ page }) => {
  await page.setViewportSize(SMALL);
  for (const path of ["/login", "/cotizar"]) {
    await page.goto(path);
    await expect(page.getByRole("textbox").first()).toBeVisible();
    expect.soft(await problems(page), path).toEqual([]);
  }
});

test("the layout adapts when the window is resized, without reloading", async ({ page }) => {
  const list = await screens();
  await page.setViewportSize(LARGE);
  await signIn(page, await newAccount("ADMIN"));
  for (const screen of list.filter((s) => ["home", "quotation-review", "backups"].includes(s.name))) {
    await openScreen(page, screen);
    await page.evaluate(() => Object.assign(window, { notReloaded: true }));
    for (const viewport of [SMALL, LARGE, SMALL]) {
      await page.setViewportSize(viewport);
      // The browser applies the new width in the next frames.
      await expect.poll(() => page.evaluate(() => window.innerWidth)).toBe(viewport.width);
      await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
      expect.soft(await problems(page), `${screen.name} resized to ${viewport.width} px`).toEqual([]);
    }
    expect(await page.evaluate(() => "notReloaded" in window)).toBe(true);
  }
});

test("the buttons of the longest dialog can be reached at 1366x768", async ({ page }) => {
  await page.setViewportSize(SMALL);
  await signIn(page, await newAccount("ADMIN"));
  for (const [path, button, submit] of [
    ["/clientes", "Registrar cliente", "Registrar cliente"],
    ["/cuentas", "Crear cuenta", "Crear cuenta"],
  ]) {
    await page.goto(path);
    await page.getByRole("button", { name: button }).click();
    const dialog = page.getByRole("dialog");
    const action = dialog.getByRole("button", { name: submit });
    await action.scrollIntoViewIfNeeded();
    await expect(action).toBeInViewport({ ratio: 1 });
    await expect(dialog.getByRole("button", { name: "Cancelar" })).toBeInViewport({ ratio: 1 });
    expect.soft(await problems(page), path).toEqual([]);
  }
});
