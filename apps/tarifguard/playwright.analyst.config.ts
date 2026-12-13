import { defineConfig, devices } from "@playwright/test";

/**
 * The LIVE browser test of the Change Analyst (ADR-030): runs against a console that is already
 * running and connected to the real Analyst API with the real BAG originals: the TarifGuard dev
 * server of the native start (docs/agents/change-analyst.md). It is not part of npm test (CI
 * runs the mocked smoke in e2e/); run it with
 *
 *   ANALYST_E2E_URL=http://127.0.0.1:3000 npx playwright test -c playwright.analyst.config.ts
 *
 * ANALYST_E2E_SHOTS names a folder for the evidence screenshots (none are written without it).
 */
export default defineConfig({
  testDir: "./e2e-live",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 300_000,
  reporter: [["list"], ["json", { outputFile: process.env.ANALYST_E2E_REPORT ?? "test-results/analyst-live.json" }]],
  use: {
    baseURL: process.env.ANALYST_E2E_URL ?? "http://127.0.0.1:3000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    viewport: { width: 1280, height: 900 },
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 900 } } }],
});
