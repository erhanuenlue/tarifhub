import { expect, type Locator, type Page, test } from "@playwright/test";

import { sideways } from "../tests/page-checks";

/**
 * MOCK API, real journey (issues #186, #189): the demo question on 4700.00 with the answer of live run
 * ca-20261215T232404Z-7a054e88 (Claude route) over the product's own passages. The answer and its
 * checks are written by the release gate (tools/commentary_rag/gate_replay.py fixture), the source
 * pages by the API's own page view (passage_replay.py console); both are compared with the code in
 * the Python tests. The mock sends a passage's page only for exactly that passage's text.
 */
const MOCK_API = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}`;
const GENETIC = /\b62\d{2}\.\d{2}\b/; // the positions of footnote 1 of section 2.3

async function ask(page: Page): Promise<Locator> {
  const res = await page.request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: "passages" } });
  expect(res.ok()).toBe(true);
  await page.goto("/change-analyst/vergleichsarm");
  const start = page.getByTestId("import-start");
  await expect(start.or(page.getByTestId("comparison")).first()).toBeVisible(); // alone, or after another spec
  if (await start.isVisible()) await start.click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  const comparison = page.getByTestId("comparison");
  await comparison.getByLabel("Position suchen").fill("4700.00");
  await comparison.getByTestId("row-4700.00").click();
  await page.getByTestId("agent-start").click();
  const run = page.getByTestId("agent-run");
  await expect(run).toBeVisible();
  return run;
}

test.describe("passages that match the original (MOCK API, gated live run)", () => {
  test.afterAll(async ({ request }) => {
    await request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: null } });
  });

  test("the run starts with the reasons after the page break and the date, and the date opens marked on page 5", async ({ page }) => {
    const run = await ask(page);
    await expect(run.locator(":scope > *").first()).toHaveAttribute("data-testid", "agent-official");
    await expect(run.getByTestId("official-line-4700.00")).toContainText("Taxpunkte 21.6 → 16.6, gültig ab 1. Juli 2026");
    await expect(run.getByTestId("agent-summary")).toHaveText("11 von 13 Aussagen des Modells geprüft und übernommen");
    await page.getByTestId("agent-panel").screenshot({ path: test.info().outputPath("mock-passages-4700.png") });

    await run.getByTestId("agent-tools").locator("summary").click();
    const start = run.getByTestId("agent-initial").locator("li");
    await expect(start).toHaveCount(5);
    await expect(start.nth(2)).toContainText("2026-07-01/p6/s2.5/5");
    await expect(start.nth(3)).toContainText(/2026-07-01\/p7\/s2\.5\/1.*Fortsetzung nach dem Seitenumbruch/);
    await expect(start.nth(4)).toContainText(/2026-07-01\/p5\/s2\.4\/3.*Gültigkeit der Änderung/);

    await start.nth(4).getByRole("button").click();
    const viewer = page.getByTestId("viewer");
    await expect(viewer.getByTestId("viewer-page")).toHaveText("Seite 5 von 8");
    await expect(viewer).toContainText("treten per 1. Juli 2026 in Kraft");
    expect(await viewer.getByTestId("viewer-mark").count()).toBeGreaterThan(80); // the passage's words
    await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
    await page.screenshot({ path: test.info().outputPath("mock-passages-date-p5.png") });
  });

  for (const width of [1440, 390, 320]) {
    test(`at ${width} px the line on the source stands on its own below the buttons, in the small print's colour, and nothing runs out`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      const run = await ask(page);
      const claims = run.getByTestId("agent-claim");
      await expect(claims).toHaveCount(11);
      await expect(run.getByTestId("agent-position-link")).toHaveCount(11);
      await expect(run.getByTestId("agent-position-link-note")).toHaveCount(1);
      const line = claims.nth(2).getByTestId("agent-position-link");
      await expect(line).toHaveText(
        "Zur Quelle, nicht zur Aussage: Abschnitt 2.4 (S. 4) nennt 4700.00 an der zitierten Stelle, mit dem Namen «Auftragstaxe».",
      );
      const [below, above] = [await line.boundingBox(), await claims.nth(2).getByTestId("agent-citation").last().boundingBox()];
      expect(below!.y).toBeGreaterThanOrEqual(above!.y + above!.height);
      const colour = (el: Element) => getComputedStyle(el).color;
      expect(await line.evaluate(colour)).toBe("rgb(148, 163, 184)"); // muted, as the note below the statements
      expect(await claims.nth(2).getByTestId("agent-mark").evaluate(colour)).not.toBe("rgb(148, 163, 184)");
      await page.evaluate(() => document.fonts.ready);
      expect(await page.evaluate(sideways)).toEqual([]);
      await page.getByTestId("agent-panel").screenshot({ path: test.info().outputPath(`mock-passages-lines-${width}.png`) });
    });
  }

  test("the sentence on 4707.10 and 4707.20 opens without the list of 62xx positions", async ({ page }) => {
    const run = await ask(page);
    const claim = run.getByTestId("agent-claim").filter({ hasText: "von 18 auf 13" });
    await expect(claim).toHaveCount(1);
    await claim.getByTestId("agent-citation").click();
    const viewer = page.getByTestId("viewer");
    await expect(viewer.getByTestId("viewer-page")).toHaveText("Seite 4 von 8");
    await expect(viewer).toContainText("von 18 auf 13 Taxpunkte (TP) pro Tag angepasst.");
    await expect(viewer).not.toContainText(GENETIC);
    await expect(viewer.getByTestId("viewer-mark")).toHaveCount(25); // the sentence and nothing below it
    await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
    await page.screenshot({ path: test.info().outputPath("mock-passages-cumulation-p4.png") });

    await viewer.getByRole("button", { name: "Schliessen" }).click();
    await run.getByTestId("agent-tools").locator("summary").click();
    await expect(run).not.toContainText(GENETIC);
  });
});
