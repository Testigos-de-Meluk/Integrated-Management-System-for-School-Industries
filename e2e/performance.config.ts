import { defineConfig, devices } from "@playwright/test";

/** Only for load/run.py --screens: measures the screens while Locust loads the system. */
export default defineConfig({
  testDir: "./performance",
  globalSetup: "./tests/global-setup.ts",
  outputDir: "/tmp/test-results",
  workers: 1,
  retries: 0,
  forbidOnly: true,
  timeout: 15 * 60_000,
  reporter: [["list"]],
  use: {
    ...devices["Desktop Chrome"],
    viewport: { width: 1366, height: 768 },
    baseURL: "http://localhost:8080",
    locale: "es-CO",
    timezoneId: "America/Bogota",
    screenshot: "off",
    trace: "off",
    video: "off",
  },
});
