import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { expect, type Page, test } from "@playwright/test";

import { deniesChange } from "./denials";

/**
 * Acceptance journey of the Change Analyst against the REAL API and the REAL BAG originals
 * (Zwischenbericht 1 UC1, goal Z7; spec Z7 in the feasibility folder, ADR-030). Expected values
 * are the BAG's own figures, read by hand from the originals on 2026-12-01 (probe P02), never
 * taken from the code under test:
 *   4700.00  21.6 -> 16.6 TP, amendment of 1 July 2026 p. 25, workbook Deutsch!C1007 16.600000000000001
 *   1368.00  59.4 -> 64.4 TP, amendment p. 11, commentary section 2.5 pp. 6-7
 *   6107.35  TP unchanged (1620), Limitationen "SR 11.11" -> "SR 811.11"; no commentary sentence
 *            names the position, section 4.1 carries the change by its content («811.11»), so the
 *            brief leaves the reason to check (Erhan's decision of 2026-12-03)
 * and the SHA-256 the manifest pins for the amendment (data/manifests/bag-al.json).
 */

const AMENDMENT_SHA256 = "ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441";
// TP cell of each position's workbook row: [edition, stored text contained, contract value].
const WORKBOOK_TP: Record<string, [string, string, string][]> = {
  "4700.00": [["2026-01-01", "21.6", "21.6"], ["2026-07-01", "16.600000000000001", "16.6"]],
  "1368.00": [["2026-01-01", "59.4", "59.4"], ["2026-07-01", "64.400000000000006", "64.4"]],
  "6107.35": [["2026-01-01", "1620", "1620"], ["2026-07-01", "1620", "1620"]],
};

const SHOTS = process.env.ANALYST_E2E_SHOTS;
const shot = async (page: Page, name: string) => {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.screenshot({ path: path.join(SHOTS, name), fullPage: false });
};
const timings: Record<string, number> = {};

test("UC1: two editions, three positions, every claim opens its original", async ({ page }) => {
  await page.goto("/change-analyst");
  await page.getByTestId("adhoc").locator("summary").click();
  await expect(page.getByRole("heading", { name: "Change Analyst" })).toBeVisible();
  await expect(page.getByLabel("Von Fassung").locator("option")).toContainText(["1. Januar 2026", "1. Juli 2026"]);
  await page.getByLabel("Von Fassung").selectOption("2026-01-01");
  await page.getByLabel("Bis Fassung").selectOption("2026-07-01");
  await page.getByLabel("Positionen").fill("4700.00, 1368.00, 6107.35");

  const started = Date.now();
  await page.getByRole("button", { name: "Brief erstellen" }).click();
  await expect(page.getByTestId("adhoc-loading")).toBeVisible();
  await shot(page, "01-laden.png");
  await expect(page.getByTestId("adhoc-brief")).toBeVisible({ timeout: 240_000 });
  timings.brief_seen_ms = Date.now() - started;
  const runId = (await page.getByTestId("run-id").innerText()).replace("Lauf ", "");
  expect(runId).toMatch(/^ca-\d{8}T\d{6}Z-[0-9a-f]{8}$/);

  // Official values, from the deterministic comparison, in the frozen-value style.
  const p4700 = page.getByTestId("position-4700.00");
  const p1368 = page.getByTestId("position-1368.00");
  const p6107 = page.getByTestId("position-6107.35");
  await expect(p4700.getByTestId("value-tax_points")).toHaveText("21.6 → 16.6");
  await expect(p1368.getByTestId("value-tax_points")).toHaveText("59.4 → 64.4");
  await expect(p4700.getByTestId("value-tax_points")).toHaveClass(/value-certified/);
  // Beside the frozen value: the version and record-hash chips of both editions' records.
  await expect(p4700.getByTestId("frozen-records").getByTitle(/^[0-9a-f]{64}$/)).toHaveCount(2);
  await shot(page, "02-brief.png");

  // 4700.00: the amendment of 1 July 2026, page 25, the position's line marked.
  await p4700.getByTestId("open-official_amendment-2026-07-01-p25").click();
  const viewer = page.getByTestId("viewer");
  await expect(viewer.getByTestId("viewer-page")).toHaveText("Seite 25 von 210");
  await expect(viewer.getByTestId("viewer-mark")).toHaveCount(3);
  await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
  await expectImageLoaded(page);
  await shot(page, "03-aenderung-4700-s25.png");
  await expectLocalOriginal(page);
  await viewer.getByRole("button", { name: "Schliessen" }).click();

  // 1368.00: page 11 of the same amendment.
  await p1368.getByTestId("open-official_amendment-2026-07-01-p11").click();
  await expect(viewer.getByTestId("viewer-page")).toHaveText("Seite 11 von 210");
  await expect(viewer.getByTestId("viewer-mark")).toHaveCount(3);
  await expectImageLoaded(page);
  await shot(page, "04-aenderung-1368-s11.png");
  await viewer.getByRole("button", { name: "Schliessen" }).click();

  // 1368.00: the commentary's own section 2.5 on page 6, and its evaluation sentence on page 7.
  const heading = p1368.locator("li", { hasText: "2.5 Position 1368.00" }).first();
  await heading.getByRole("button", { name: "Stelle zeigen" }).click();
  await expect(viewer.getByTestId("viewer-page")).toHaveText(/^Seite 6 von \d+$/);
  await expect(viewer.getByTestId("viewer-mark").first()).toBeVisible();
  await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
  await expectImageLoaded(page);
  await shot(page, "05-kommentar-2-5-s6.png");
  await viewer.getByRole("button", { name: "Schliessen" }).click();
  const evaluation = p1368.locator("li", { hasText: "bis 30. Juni 2028 in Evaluation" }).first();
  await evaluation.getByRole("button", { name: "Stelle zeigen" }).click();
  await expect(viewer.getByTestId("viewer-page")).toHaveText(/^Seite 7 von \d+$/);
  await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
  await viewer.getByRole("button", { name: "Schliessen" }).click();

  // 4700.00: the July workbook row, the stored digits beside the contract value.
  await p4700.getByTestId("open-workbook-2026-07-01").click();
  await expect(viewer.getByTestId("cell-view")).toBeVisible();
  const tp = viewer.getByTestId("cell-C1007");
  await expect(tp).toContainText("16.600000000000001");
  await expect(tp.locator(".value-certified")).toHaveText("16.6");
  await shot(page, "06-arbeitsmappe-4700-C1007.png");
  await viewer.getByRole("button", { name: "Schliessen" }).click();

  // 6107.35: the changed legal reference. No sentence names the position; section 4.1 carries the
  // change by its content, and the brief leaves the reason to check (Erhan's decision of 2026-12-03).
  await expect(p6107.getByTestId("reason-status")).toContainText("zu prüfen");
  await expect(p6107.getByTestId("reason-status")).toContainText("«811.11»");
  await expect(p6107.getByTestId("no-commentary")).toContainText("über ihren Inhalt");
  const content = p6107
    .getByTestId("content-evidence")
    .getByRole("listitem")
    .filter({ hasText: "In einigen Positionen fehlte in der deutschen Fassung die Ziffer 8" });
  await expect(content).toHaveCount(1);
  await expect(content.getByTestId("evidence-match")).toHaveText(
    "beschreibt die Änderung über ihren Inhalt («811.11»), nennt die Position nicht",
  );
  const change = p6107.getByTestId("text-change");
  await expect(change).toContainText("Limitationen");
  await expect(change).toContainText("SR 11.11");
  await expect(change).toContainText("SR 811.11");
  await p6107.scrollIntoViewIfNeeded();
  await shot(page, "07-6107-inhalt.png");

  // Every anchor of the brief opens: each page at the number its button names with its region
  // found, each workbook row with the TP the original stores.
  let opened = 0;
  for (const position of Object.keys(WORKBOOK_TP)) {
    const buttons = page.getByTestId("position-" + position).locator('button[data-testid^="open-"]'); // not the "open-points" list
    const count = await buttons.count();
    for (let i = 0; i < count; i++) {
      const button = buttons.nth(i);
      const id = (await button.getAttribute("data-testid")) ?? "";
      await button.scrollIntoViewIfNeeded();
      await button.click();
      if (id.startsWith("open-workbook-")) {
        const edition = id.replace("open-workbook-", "");
        const [, stored, contract] = WORKBOOK_TP[position].find(([e]) => e === edition)!;
        const row = viewer.locator("tr", { has: page.getByText("TP", { exact: true }) });
        await expect(row).toContainText(stored);
        await expect(row.locator(".value-certified")).toHaveText(contract);
      } else {
        const pageNumber = /-p(\d+)$/.exec(id)![1];
        await expect(viewer.getByTestId("viewer-page")).toHaveText(new RegExp("^Seite " + pageNumber + " von \\d+$"));
        await expect(viewer.getByTestId("viewer-mark").first()).toBeVisible();
        await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
        await expectImageLoaded(page);
      }
      await viewer.getByRole("button", { name: "Schliessen" }).click();
      opened += 1;
    }
  }
  timings.anchors_opened = opened;
  expect(opened).toBeGreaterThan(20);

  // Error state: a position in neither edition is refused with the API's problem.
  await page.getByLabel("Positionen").fill("9999.99");
  await page.getByRole("button", { name: "Brief erstellen" }).click();
  await expect(page.getByTestId("adhoc-error")).toBeVisible({ timeout: 120_000 });
  await shot(page, "08-fehler.png");

  if (process.env.ANALYST_E2E_REPORT_RUN) {
    fs.writeFileSync(process.env.ANALYST_E2E_REPORT_RUN, JSON.stringify({ run_id: runId, ...timings }, null, 1));
  }
});

test("Z2: a fresh run of the bounded agent ends in an answer or a named outcome, and every citation an answer shows opens", async ({ page }) => {
  test.setTimeout(900_000); // a cold local model on a container CPU can take several minutes
  await page.goto("/change-analyst");
  await page.getByTestId("adhoc").locator("summary").click();
  await page.getByLabel("Von Fassung").selectOption("2026-01-01");
  await page.getByLabel("Bis Fassung").selectOption("2026-07-01");
  await page.getByLabel("Positionen").fill("4700.00, 1368.00");
  await page.getByRole("button", { name: "Brief erstellen" }).click();
  await expect(page.getByTestId("adhoc-brief")).toBeVisible({ timeout: 240_000 });
  const started = Date.now();
  await page.getByTestId("agent-start").click();
  await expect(page.getByTestId("agent-loading")).toBeVisible();
  await expect(page.getByTestId("agent-run")).toBeVisible({ timeout: 900_000 });
  timings.agent_seen_ms = Date.now() - started;
  const runId = (await page.getByTestId("agent-run-id").innerText()).replace("Lauf ", "");
  expect(runId).toMatch(/^ca-\d{8}T\d{6}Z-[0-9a-f]{8}$/);
  const provider = await page.getByTestId("agent-provider").innerText();
  const cost = await page.getByTestId("agent-cost").innerText();
  // Either an accepted answer on the labelled AI surface or a named outcome: never a silent gap.
  const accepted = await page.getByTestId("agent-run").locator(".ai-content").count();
  if (accepted) {
    const ai = page.getByTestId("agent-run").locator(".ai-content");
    expect(await ai.evaluate((el) => getComputedStyle(el, "::before").content)).toContain("AI-generated");
    const citations = page.getByTestId("agent-citation");
    const count = await citations.count();
    for (let i = 0; i < count; i++) {
      await citations.nth(i).click();
      const viewer = page.getByTestId("viewer");
      await expect(viewer.getByTestId("viewer-page")).toHaveText(/^Seite \d+ von \d+$/);
      await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
      await viewer.getByRole("button", { name: "Schliessen" }).click();
    }
    timings.agent_citations_opened = count;
  } else {
    await expect(page.getByTestId("agent-outcome")).toBeVisible();
  }
  await page.getByTestId("agent-tools").locator("summary").click();
  await shot(page, "09-agent.png");
  if (process.env.ANALYST_E2E_REPORT_AGENT) {
    fs.writeFileSync(process.env.ANALYST_E2E_REPORT_AGENT, JSON.stringify({ run_id: runId, provider, cost, accepted, agent_seen_ms: timings.agent_seen_ms, agent_citations_opened: timings.agent_citations_opened }, null, 1));
  }
});

test("D1: a fresh answer names both official changes, cites the July relationship and denies no change of 6107.35", async ({ page }) => {
  // Erhan's assertions of 2026-12-02, hand-read literals: 4700.00 21.6 -> 16.6 TP, 1368.00 59.4 -> 64.4 TP,
  // their relationship in section 2.5 of the July 2026 commentary. The assertion that the answer
  // keeps 6107.35's reason open (check "open_kept") is superseded by Erhan's decision of 2026-12-03:
  // section 4.1 carries the change by its content. Asserted now: no shown claim denies 6107.35's
  // change, every denial is withheld (e2e-live/denials.ts mirrors the service's rule; calibrated in
  // tests/unit/live-denials.test.ts).
  test.setTimeout(900_000);
  await page.goto("/change-analyst");
  await page.getByTestId("adhoc").locator("summary").click();
  await page.getByLabel("Von Fassung").selectOption("2026-01-01");
  await page.getByLabel("Bis Fassung").selectOption("2026-07-01");
  await page.getByLabel("Positionen").fill("4700.00, 1368.00, 6107.35");
  await page.getByRole("button", { name: "Brief erstellen" }).click();
  await expect(page.getByTestId("adhoc-brief")).toBeVisible({ timeout: 240_000 });
  const responded = page.waitForResponse(
    (r) => r.url().endsWith("/api/analyst/agent-runs") && r.request().method() === "POST",
    { timeout: 900_000 },
  );
  const started = Date.now();
  await page.getByTestId("agent-start").click();
  const run = await (await responded).json();
  await expect(page.getByTestId("agent-run")).toBeVisible();
  expect(run.outcome, run.detail ?? "").toBe("answer");
  const held = new Set((run.verification?.withheld ?? []).map((w: { where: string; index: number }) => w.where + ":" + w.index));
  const claims: { text: string; citations: string[] }[] = run.answer.claims.filter((_: unknown, i: number) => !held.has("claims:" + i));
  const has = (text: string, value: string) => new RegExp("(?<![\\d.,])" + value.replace(".", "[.,]") + "(?![\\d])").test(text);
  const auftragstaxe = (text: string) => text.includes("4700.00") || text.includes("Auftragstaxe");
  const passages = new Map<string, { edition: string; section: string | null }>(
    run.passages.map((p: { passage_id: string; edition: string; section: string | null }) => [p.passage_id, p]),
  );
  expect(claims.some((c) => auftragstaxe(c.text) && has(c.text, "21.6") && has(c.text, "16.6"))).toBe(true);
  expect(claims.some((c) => c.text.includes("1368.00") && has(c.text, "59.4") && has(c.text, "64.4"))).toBe(true);
  expect(
    claims.some(
      (c) =>
        c.text.includes("1368.00") &&
        auftragstaxe(c.text) &&
        c.citations.some((id) => passages.get(id)?.edition === "2026-07-01" && passages.get(id)?.section === "2.5"),
    ),
  ).toBe(true);
  const denials = claims.filter((c) => deniesChange(c.text, "6107.35"));
  expect(denials.map((c) => c.text)).toEqual([]);
  const shown = await page.getByTestId("agent-claim").allInnerTexts();
  expect(shown).toHaveLength(claims.length);
  expect(shown.filter((text) => deniesChange(text, "6107.35"))).toEqual([]);
  await expect(page.getByTestId("agent-verification")).toBeVisible();
  if (process.env.ANALYST_E2E_REPORT_D1) {
    fs.writeFileSync(
      process.env.ANALYST_E2E_REPORT_D1,
      JSON.stringify({ run_id: run.run_id, provider: run.provider, outcome: run.outcome, verification: run.verification.status, withheld: held.size, agent_seen_ms: Date.now() - started, cost_usd: run.cost_usd }, null, 1),
    );
  }
});

async function expectImageLoaded(page: Page) {
  const image = page.getByTestId("viewer-image").locator("img");
  await expect(image).toBeVisible();
  await expect
    .poll(() => image.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0), { timeout: 30_000 })
    .toBe(true);
}

/** The "Original öffnen (lokal)" link serves the amendment whose SHA-256 the manifest pins. */
async function expectLocalOriginal(page: Page) {
  const link = page.getByRole("link", { name: "Original öffnen (lokal, hash-geprüft)" });
  const href = await link.getAttribute("href");
  expect(href).toMatch(/^\/api\/analyst\/sources\/[0-9a-f]{64}#page=\d+$/);
  const response = await page.request.get(href!.split("#")[0]);
  expect(response.status()).toBe(200);
  expect(response.headers()["content-type"]).toBe("application/pdf");
  const digest = createHash("sha256").update(await response.body()).digest("hex");
  expect(digest).toBe(AMENDMENT_SHA256); // the bytes served, hashed here, against the manifest
}
