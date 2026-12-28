import fs from "node:fs";
import path from "node:path";

import { expect, type Page, type Request, test } from "@playwright/test";

import { comparisonUnits, expectLabel, expectProductOfItsDay, MANIFEST, saved } from "../e2e/stored-runs";

/**
 * The stored runs of 20 December 2026 on a real stack: a console of the native start in front of the
 * real Analyst API (docs/agents/change-analyst.md), started with no key, the local route's Ollama at
 * a closed port and a fresh, empty store. It opens all twelve runs from the list, holds each label
 * (GESPEICHERT, route, model, date, ID) to manifest.json and each view's units to what the page
 * showed that day, opens every source of one product answer of pair A and one of pair B through the
 * existing source routes, and asks for no fresh answer. Nothing here costs anything.
 *
 *   ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=<folder outside the repository> \
 *     npx playwright test -c playwright.analyst.config.ts e2e-live/stored-runs.live.spec.ts
 *
 * ANALYST_E2E_SHOTS names a folder for one screenshot per run (none are written without it).
 */
const SHOTS = process.env.ANALYST_E2E_SHOTS;
const FRESH = ["/api/analyst/agent-runs", "/api/analyst/evidence-answers", "/api/analyst/imports"];
const SOURCES_OF = ["P04", "P07"]; // pair A (Claude, Agent) and pair B (Claude, simple search)

function watch(page: Page): { fresh: string[]; failed: string[] } {
  const seen = { fresh: [] as string[], failed: [] as string[] };
  page.on("request", (req: Request) => {
    const { pathname } = new URL(req.url());
    if (FRESH.some((p) => pathname.startsWith(p)) && req.method() === "POST") seen.fresh.push(pathname);
  });
  page.on("response", (res) => {
    const { pathname } = new URL(res.url());
    if (pathname.startsWith("/api/analyst/") && res.status() >= 400) seen.failed.push(`${res.status()} ${pathname}`);
  });
  return seen;
}

/** Opens every source of the open product answer and waits until its original is drawn. */
async function everySource(page: Page): Promise<number> {
  const buttons = page.getByTestId("evidence-answer").getByTestId("source");
  const count = await buttons.count();
  const viewer = page.getByTestId("viewer");
  for (let i = 0; i < count; i++) {
    await buttons.nth(i).click();
    await expect(viewer).toBeVisible();
    await expect(viewer.getByTestId("viewer-error")).toHaveCount(0);
    const mode = await buttons.nth(i).getAttribute("data-mode");
    if (mode === "cells") {
      await expect(viewer.getByTestId("cell-view")).toBeVisible({ timeout: 60_000 });
    } else {
      const image = viewer.getByTestId("viewer-image").locator("img");
      await expect(image).toBeVisible({ timeout: 60_000 });
      await expect.poll(() => image.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0), { timeout: 60_000 }).toBe(true);
    }
    await viewer.getByRole("button", { name: "Schliessen" }).click();
    await expect(viewer).toHaveCount(0);
  }
  return count;
}

test("all twelve stored runs open on the real stack, labelled stored, with no model reachable", async ({ page }) => {
  const seen = watch(page);
  await page.goto("/change-analyst/alle-aenderungen");
  await expect(page.getByTestId("mock-notice")).toHaveCount(0); // the real API, not the console's mock
  await page.getByTestId("stored-link").getByRole("link", { name: "Gespeicherte Läufe" }).click();
  await expect(page.getByTestId("stored-row")).toHaveCount(12);
  if (SHOTS) {
    fs.mkdirSync(SHOTS, { recursive: true });
    await page.screenshot({ path: path.join(SHOTS, "00-list.png"), fullPage: true });
  }
  const opened: Record<string, number> = {};
  for (const cell of MANIFEST.cells) {
    await page.goto("/change-analyst/gespeichert");
    const row = page.locator(`[data-testid="stored-row"][data-cell="${cell.id}"]`);
    await expect(row).toHaveAttribute("data-state", "shown");
    await row.getByTestId("stored-open").click();
    await expect(page).toHaveURL(new RegExp(cell.path === "produkt" ? `/change-analyst/gespeichert/${cell.id}$` : `/change-analyst/vergleichsarm/gespeichert/${cell.id}$`));
    await expectLabel(page, cell);
    if (cell.path === "produkt") {
      await expectProductOfItsDay(page, cell);
      if (cell.search_way === "agent") await expect(page.getByTestId("agent-facts")).toBeVisible();
      await expect(page.getByTestId("order-origin")).toBeVisible();
    } else {
      const run = page.getByTestId("agent-run");
      await expect(run.getByTestId("run-label")).toHaveAttribute("data-origin", "GESPEICHERT");
      await expect(run.getByTestId("agent-origin")).toHaveText("gespeicherte Antwort (Wiedergabe)");
      await expect(page.getByTestId("agent-start")).toHaveCount(0);
      expect(await comparisonUnits(page)).toEqual(saved(cell.id).units);
    }
    if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${cell.id}.png`), fullPage: true });
    if (SOURCES_OF.includes(cell.id)) opened[cell.id] = await everySource(page);
  }
  // as many as the page of 20 December opened: 28 in pair A, 17 in pair B (answers/<cell>.json)
  for (const id of SOURCES_OF) expect(opened[id]).toBe((JSON.parse(fs.readFileSync(path.join(__dirname, "../../../docs/evidence/2026-12-20-agent-live/answers", id + ".json"), "utf8")).opened as unknown[]).length);
  expect(seen.fresh).toEqual([]);
  expect(seen.failed).toEqual([]);
});
