import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, type Page, request, test } from "@playwright/test";

/**
 * MOCK API: the sentence on the reasons Erhan confirmed, under the totals of the comparison page and
 * in the reason panel, and what he found beside each judged sentence of 4700.00, at the widths of a
 * phone and a desktop. The API decides from a stored
 * comparison's content whether it holds the judged reading (tools/commentary_rag/
 * test_judged_reading.py); here its answer is set, and the numbers are read from the committed result.
 */
const MOCK = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}/api/v1`;
const { reasons, tasks } = JSON.parse(
  readFileSync(path.join(__dirname, "../../../docs/evidence/2026-12-24-section-reader/result.json"), "utf8"),
).part_a;
const COUNT =
  `Geprüft am 24. Dezember 2026: Bei ${tasks.length} Änderungen dieses Vergleichs hat der Autor ` +
  `${reasons.confirmed} der ${reasons.shown} als Grund gezeigten Sätze bestätigt. ` +
  `Die anderen ${reasons.shown - reasons.confirmed} betreffen 13 Positionen und sind dort gekennzeichnet.`;
const MARKS = ["Vom Autor geprüft: nicht der Grund dieser Änderung", "Vom Autor für diese Position nicht freigegeben"];

test.beforeAll(async () => {
  const api = await request.newContext();
  const listed = await (await api.get(MOCK + "/comparisons")).json();
  if (!listed.length) {
    expect((await api.post(MOCK + "/imports")).status()).toBe(202);
    await api.get(MOCK + "/imports/latest");
    await api.get(MOCK + "/imports/latest");
  }
  await api.dispose();
});

/** The API's answer for the stored comparison, set to `judged` on its way to the page. */
async function answerJudged(page: Page, judged: boolean) {
  await page.route(/\/api\/analyst\/comparisons\/[0-9a-f]{64}(\/|$)/, async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    expect(body.reading_judged).toBe(false); // the mock's own reading is another one
    await route.fulfill({ response, json: { ...body, reading_judged: judged } });
  });
}

for (const width of [390, 1280]) {
  for (const [judged, text] of [[true, COUNT], [false, "Für diesen Vergleich nicht geprüft."]] as const) {
    test(`at ${width} px, ${judged ? "the judged" : "another"} reading: both places say so and nothing scrolls sideways`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await answerJudged(page, judged);
      await page.goto("/change-analyst/vergleichsarm");
      const totals = page.getByTestId("reason-totals");
      await expect(totals.getByTestId("reading-judged")).toHaveText(text);
      await page.getByTestId("example-4700.00").click();
      const panel = page.getByTestId("reason-panel");
      await expect(panel.getByTestId("reading-judged")).toHaveText(text);
      await expect(panel.getByTestId("role-reasons")).toContainText("Grund laut Modell");
      await expect(panel.getByTestId("reason-mark")).toHaveText(judged ? MARKS : []);
      const lines = [totals.getByTestId("reading-judged"), panel.getByTestId("reading-judged"), ...(await panel.getByTestId("reason-mark").all())];
      for (const line of lines) {
        expect(await line.evaluate((el) => el.closest(".ai-content") !== null)).toBe(true);
        expect(await line.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(0);
        const box = (await line.boundingBox())!;
        expect(box.x).toBeGreaterThanOrEqual(0);
        expect(box.x + box.width).toBeLessThanOrEqual(width);
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0);
      if (process.env.READING_SHOTS) {
        await totals.screenshot({ path: `${process.env.READING_SHOTS}/totals-${width}-${judged}.png` });
        await panel.screenshot({ path: `${process.env.READING_SHOTS}/panel-${width}-${judged}.png` });
        await page.screenshot({ path: `${process.env.READING_SHOTS}/page-${width}-${judged}.png` });
      }
    });
  }
}
