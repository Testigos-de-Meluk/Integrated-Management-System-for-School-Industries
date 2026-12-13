import { defineConfig, devices } from "@playwright/test";

// Local debugging only: E2E_DEBUG=1 keeps a screenshot of each failure in reports/debug/. They can
// show a QR code or a password, so CI never sets it and never publishes that folder.
const debug = process.env.E2E_DEBUG === "1";
const viewport = { width: 1366, height: 768 }; // smallest supported screen (NFR-03-01)

export default defineConfig({
  testDir: "./tests",
  globalSetup: "./tests/global-setup.ts",
  outputDir: debug ? "/reports/debug" : "/tmp/test-results",
  // One worker: the tests share one database (e.g. only one backup can run at a time).
  workers: 1,
  // A test that only passes the second time hides a problem.
  retries: 0,
  forbidOnly: true,
  timeout: 90_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["junit", { outputFile: "/reports/playwright-junit.xml" }]],
  use: {
    baseURL: "http://localhost:8080",
    locale: "es-CO",
    timezoneId: "America/Bogota",
    screenshot: debug ? "only-on-failure" : "off",
    trace: "off",
    video: "off",
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"], viewport } },
    { name: "firefox", use: { ...devices["Desktop Firefox"], viewport } },
    { name: "webkit", use: { ...devices["Desktop Safari"], viewport, deviceScaleFactor: 1 } },
  ],
});
