import fs from "node:fs";
import path from "node:path";

import { expect, test } from "@playwright/test";

import { AMENDMENT_SHA256 } from "./original-page";

/**
 * Issue #199, the date half, REAL, through the console: no mock, no replay. One question on 1012.00
 * and 1745.00, whose remarks change while their tax points stay. Whatever the model wrote and
 * whatever the checks decided, the official line of each names the edition's date, and its button
 * opens the amendment at the position's page, where the original page view finds the position.
 *
 * Paid like claude-route.live.spec.ts (the judges, and Claude on route B), with the same variables:
 *
 *   ANALYST_E2E_ROUTE=claude ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=<folder> \
 *     npx playwright test -c playwright.analyst.config.ts e2e-live/official-date.live.spec.ts
 */
const SHOTS = process.env.ANALYST_E2E_SHOTS;
const ROUTE = process.env.ANALYST_E2E_ROUTE ?? "";
const PAGES: Record<string, number> = { "1012.00": 5, "1745.00": 19 };

test.skip(!["local", "claude"].includes(ROUTE), "a paid run: set ANALYST_E2E_ROUTE=local or claude");

test(`LIVE ${ROUTE || "(no route)"}: the official lines of 1012.00 and 1745.00 name the edition's date`, async ({ page }) => {
  test.setTimeout(30 * 60_000);
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-07-01")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByTestId("mock-notice")).toHaveCount(0);
  await page.getByTestId("adhoc").locator("summary").click();
  await page.getByLabel("Von Fassung").selectOption("2026-01-01");
  await page.getByLabel("Bis Fassung").selectOption("2026-07-01");
  await page.getByLabel("Positionen").fill("1012.00, 1745.00");
  await page.getByRole("button", { name: "Brief erstellen" }).click();
  await expect(page.getByTestId("adhoc-brief")).toBeVisible({ timeout: 240_000 });

  const answered = page.waitForResponse(
    (r) => r.url().endsWith("/api/analyst/agent-runs") && r.request().method() === "POST",
    { timeout: 15 * 60_000 },
  );
  await page.getByTestId("agent-start").click();
  const response = await answered;
  expect(response.status()).toBe(200);
  const body = await response.json();
  expect([body.mock, body.replay]).toEqual([undefined, undefined]);
  const run = page.getByTestId("agent-run");
  await expect(run).toBeVisible({ timeout: 60_000 });
  const lines = await run.locator("[data-testid^='official-line-']").allTextContents();
  console.log(JSON.stringify({ run_id: body.run_id, provider: body.provider, lines }));
  const file = (name: string) => path.join(SHOTS ?? "", `live-${ROUTE}-1012-1745${name}`);
  if (SHOTS) {
    fs.mkdirSync(SHOTS, { recursive: true });
    await page.getByTestId("agent-panel").screenshot({ path: file(".png") });
  }

  await expect(run.getByTestId("agent-origin")).toHaveText("neu erzeugt");
  await expect(run.getByTestId("agent-provider")).toHaveText(ROUTE === "claude" ? /^Claude: / : /^lokal: /);
  await expect(run.locator(":scope > *").first()).toHaveAttribute("data-testid", "agent-official");
  for (const [code, number] of Object.entries(PAGES)) {
    const line = run.getByTestId("official-line-" + code);
    await expect(line).toHaveText(
      `Position ${code}:Taxpunkte unverändert; veröffentlichter Text geändert (Bemerkungen), Wortlaut vorher und nachher im Brief oben; gültig ab 1. Juli 2026 (Stichtag der Fassung)Änderungsdokument S. ${number} öffnen`,
    );
    const viewed = page.waitForResponse((r) => new RegExp(`/sources/${AMENDMENT_SHA256}/pages/${number}(\\?|$)`).test(r.url()));
    await line.getByRole("button").click();
    expect(await (await viewed).json()).toMatchObject({ page: number, pages: 210, found: true });
    const viewer = page.getByTestId("viewer");
    await expect(viewer.getByTestId("viewer-page")).toHaveText(`Seite ${number} von 210`);
    await expect(viewer.getByTestId("viewer-mark").first()).toBeVisible();
    await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
    if (SHOTS) await page.screenshot({ path: file(`-page-${number}.png`) });
    await viewer.getByRole("button", { name: "Schliessen" }).click();
  }
});
