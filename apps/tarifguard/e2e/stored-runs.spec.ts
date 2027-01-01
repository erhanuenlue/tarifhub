import { expect, type Request, test } from "@playwright/test";

import { comparisonUnits, expectLabel, expectProductOfItsDay, MANIFEST, pageAndWay, ROUTE_LABELS, saved } from "./stored-runs";

/**
 * The stored runs of 20 December 2026 in the offline console: the mock serves the real API's own
 * responses (tests/fixtures/stored-runs, held to the API by test_stored_runs.py), the list of all
 * twelve and three runs to open: P04 (pair A, Claude, the way "Agent"), P05 (pair B, local, the
 * simple search) and V01 (pair A, local, the comparison page). The journey starts on the product
 * page, opens each run from the list, holds its label to manifest.json and its units to what the
 * page showed that day (answers/<cell>.json), and asks for no fresh answer on the way.
 */
const cell = (id: string) => MANIFEST.cells.find((c) => c.id === id)!;
const FRESH = ["/api/analyst/agent-runs", "/api/analyst/evidence-answers"];

test("from the product page to the list and into a run of pair A, one of pair B and a comparison run", async ({ page }) => {
  const fresh: string[] = [];
  page.on("request", (req: Request) => {
    if (FRESH.some((p) => new URL(req.url()).pathname.startsWith(p))) fresh.push(req.url());
  });

  await page.goto("/change-analyst/alle-aenderungen");
  await expect(page.getByTestId("page-origin")).toHaveText("Projektarbeit");
  await page.getByTestId("stored-link").getByRole("link", { name: "Gespeicherte Läufe" }).click();
  await expect(page).toHaveURL(/\/change-analyst\/gespeichert$/);
  await expect(page.getByRole("heading", { name: "Gespeicherte Vergleichsläufe vom 20. Dezember 2026" })).toBeVisible();

  const rows = page.getByTestId("stored-row");
  await expect(rows).toHaveCount(12);
  for (const [i, c] of MANIFEST.cells.entries()) {
    const row = rows.nth(i);
    await expect(row).toHaveAttribute("data-cell", c.id);
    await expect(row.getByTestId("stored-row-way")).toHaveText(pageAndWay(c)); // the opened run says the same (expectLabel)
    await expect(row.getByTestId("stored-row-route")).toHaveText(ROUTE_LABELS[c.route]);
    await expect(row.getByTestId("stored-row-model")).toHaveText(MANIFEST.routes[c.route].model);
    await expect(row.getByTestId("stored-row-pair")).toContainText(MANIFEST.pairs[c.pair].join(" und "));
    await expect(row.getByTestId("stored-open")).toBeVisible();
  }
  await expect(page.locator('[data-cell="P04"]').getByTestId("stored-row-tokens")).toHaveText("18566 / 870");
  await expect(page.locator('[data-cell="P04"]').getByTestId("stored-row-searches")).toHaveText("2 / 2");
  await expect(page.locator('[data-cell="V02"]').getByTestId("stored-row-cost")).toContainText("Prüfmodelle USD 0.603644");

  // pair A, Claude, Agent: the evidence answer, its order and the stored search facts
  await page.locator('[data-cell="P04"]').getByTestId("stored-open").click();
  await expect(page).toHaveURL(/\/change-analyst\/gespeichert\/P04$/);
  await expectLabel(page, cell("P04"));
  await expect(page.getByTestId("stored-notice")).toContainText("kein Modell, kein Anbieter und keine Prüfung");
  await expectProductOfItsDay(page, cell("P04"));
  await expect(page.getByTestId("order-facts")).toHaveAttribute("data-status", "ordered");
  const facts = page.getByTestId("agent-facts");
  await expect(facts.getByTestId("agent-searched-again")).toContainText("ja, 2 Nachsuchen ausgeführt");
  await expect(facts).toContainText("Hier arbeitet ein Sprachmodell (KI). Es entscheidet, ob und mit welchen Suchwörtern");
  await expect(page.getByTestId("mock-values")).toHaveCount(0); // a real run, even in the mock console
  await page.getByTestId("evidence-answer").getByTestId("source").first().click();
  await expect(page.getByTestId("viewer")).toBeVisible();
  await page.getByTestId("viewer").getByRole("button", { name: "Schliessen" }).click();

  // pair B, local, the simple search
  await page.getByTestId("stored-back").click();
  await page.locator('[data-cell="P05"]').getByTestId("stored-open").click();
  await expectLabel(page, cell("P05"));
  await expectProductOfItsDay(page, cell("P05"));
  await expect(page.getByTestId("agent-facts")).toHaveCount(0);
  await expect(page.getByTestId("order-facts")).toHaveAttribute("data-status", "nothing_to_order");

  // the comparison page's run: the agent's panel, labelled stored, its statements on the AI surface
  await page.getByTestId("stored-back").click();
  await page.locator('[data-cell="V01"]').getByTestId("stored-open").click();
  await expect(page).toHaveURL(/\/change-analyst\/vergleichsarm\/gespeichert\/V01$/);
  await expectLabel(page, cell("V01"));
  const run = page.getByTestId("agent-run");
  await expect(run.getByTestId("run-label")).toHaveAttribute("data-origin", "GESPEICHERT");
  await expect(run.getByTestId("run-label-id")).toHaveText(saved("V01").runId);
  await expect(run.getByTestId("agent-origin")).toHaveText("gespeicherte Antwort (Wiedergabe)");
  await expect(run).not.toContainText("neu erzeugt");
  await expect(page.getByTestId("agent-start")).toHaveCount(0);
  await expect(page.getByTestId("stored-later")).toHaveCount(0);
  expect(await comparisonUnits(page)).toEqual(saved("V01").units);
  for (const claim of await run.getByTestId("agent-claim").all()) {
    expect(await claim.evaluate((e) => !!e.closest(".ai-content"))).toBe(true);
  }

  await expect(page.getByTestId("mock-notice")).toBeVisible(); // the mock stays the mock
  expect(fresh).toEqual([]);
});

test("the comparison page links to the stored runs", async ({ page }) => {
  await page.goto("/change-analyst/vergleichsarm");
  await page.getByTestId("stored-link").getByRole("link", { name: "Gespeicherte Läufe" }).click();
  await expect(page).toHaveURL(/\/change-analyst\/gespeichert$/);
  await expect(page.getByTestId("stored-row")).toHaveCount(12);
});

test("a product run is neither asked for nor opened under the comparison page, nor a comparison run under the product page", async ({ page }) => {
  const asked: string[] = [];
  page.on("request", (req: Request) => {
    const { pathname } = new URL(req.url());
    if (pathname.startsWith("/api/analyst/stored-runs/")) asked.push(pathname);
  });
  await page.goto("/change-analyst/gespeichert/V01");
  await expect(page.getByTestId("stored-failure")).toHaveText("Gespeicherter Lauf nicht lesbar: er wird nicht gezeigt");
  await expect(page.getByTestId("agent-panel")).toHaveCount(0);
  await page.waitForLoadState("networkidle");
  expect(asked, "the product page asks for no comparison run").toEqual([]);
  await page.goto("/change-analyst/vergleichsarm/gespeichert/P04");
  await expect(page.getByTestId("stored-failure")).toHaveText("Gespeicherter Lauf nicht lesbar: er wird nicht gezeigt");
  await expect(page.getByTestId("evidence-answer")).toHaveCount(0);
  await page.waitForLoadState("networkidle");
  expect(asked, "the comparison page asks for no product run").toEqual([]);
  // the watch sees the request of a page that may ask
  await page.goto("/change-analyst/gespeichert/P04");
  await expect(page.getByTestId("evidence-answer")).toBeVisible();
  expect(new Set(asked)).toEqual(new Set(["/api/analyst/stored-runs/P04"]));
});
