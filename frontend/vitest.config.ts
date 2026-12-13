// Unit and component tests (Vitest + React Testing Library + MSW). Run with:  npm test
import { defineConfig, mergeConfig } from "vitest/config";

import viteConfig from "./vite.config";

export default mergeConfig(
  viteConfig,
  defineConfig({
    test: {
      environment: "jsdom",
      // The longest tests type a whole form key by key; with coverage they pass 5 s on slower machines.
      testTimeout: 15_000,
      setupFiles: ["./src/test/setup.ts"],
      include: ["src/**/*.test.{ts,tsx}"],
      // Dates in Bogotá, as in production (the screens format with America/Bogota).
      env: { TZ: "America/Bogota" },
      reporters: ["default", "junit"],
      outputFile: { junit: "reports/junit.xml" },
      coverage: {
        provider: "v8",
        // Gate (team decision, phase 2): 70 % of lines on the shared code and the client logic.
        // Screens are covered by their component tests and, end to end, by Playwright (phase 4).
        include: [
          "src/shared/**",
          "src/app/guards.tsx",
          "src/features/**/api.ts",
          "src/features/**/format.ts",
          "src/features/users/passwordRules.ts",
        ],
        reporter: ["text-summary", "json-summary", "html", "cobertura"],
        reportsDirectory: "reports/coverage",
        thresholds: { lines: 70 },
      },
    },
  }),
);
