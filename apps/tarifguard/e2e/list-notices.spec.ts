import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, type Page, request, test } from "@playwright/test";

import { controlsWithoutName, sideways } from "../tests/page-checks";

/**
 * MOCK API: where the BAG's Excel file and its PDF of the July list do not say the same, below the answer, and the one general
 * change below the list of positions, at a desktop's and a phone's width. The responses are recorded from the real API
 * (tests/fixtures/list-check.json). The same on the real API, for all 174 positions and both pairs:
 * docs/evidence/2026-12-25-list-notices/scripts/look.mjs.
 */
const MOCK = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}/api/v1`;
const RECORDED = JSON.parse(readFileSync(path.join(__dirname, "../tests/fixtures/list-check.json"), "utf8"));
const LIST_CHECK = /\/api\/analyst\/comparisons\/[0-9a-f]{64}\/list-check\?position=/;
const HEADING = "Excel-Datei und PDF sind hier nicht wortgleich";
const FAILED = (position: string) => `Excel-Datei und PDF der Position ${position} konnten nicht verglichen werden.`;

test.beforeAll(async () => {
  const api = await request.newContext();
  if (!(await (await api.get(MOCK + "/comparisons")).json()).length) {
    expect((await api.post(MOCK + "/imports")).status()).toBe(202);
    await api.get(MOCK + "/imports/latest");
    await api.get(MOCK + "/imports/latest");
  }
  expect((await api.put(MOCK + "/mock/evidence-case", { data: { variant: "real" } })).status()).toBe(204);
  await api.dispose();
});
test.afterAll(async () => {
  const api = await request.newContext();
  await api.put(MOCK + "/mock/evidence-case", { data: { variant: null } });
  await api.dispose();
});

/** The question asked through the page, its answer shown, and the comparison of the two files answered. */
async function ask(page: Page, question: string) {
  if (question.startsWith("pair-")) await page.getByLabel("Frage").selectOption(question);
  else {
    await page.getByTestId("picker-search").fill(question);
    await page.getByTestId("picker-search").press("Enter");
  }
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("evidence-answer")).toHaveAttribute("data-revision", "2");
  await expect(page.getByTestId("list-check-phase")).toHaveAttribute("data-phase", "done");
}

/** Nothing scrolls sideways and every control has a name, with every closed part of the page's own notices open as well. */
async function sound(page: Page) {
  for (const open of [false, true]) {
    if (open) await page.locator('[data-testid="list-whole"], [data-testid="general-change"]').evaluateAll((all) => all.forEach((d) => ((d as HTMLDetailsElement).open = true)));
    expect(await page.evaluate(sideways)).toEqual([]);
    expect(await page.evaluate(controlsWithoutName)).toEqual([]);
  }
}

for (const width of [1280, 390]) {
  test.describe(`at ${width} px`, () => {
    test.beforeEach(async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto("/change-analyst/alle-aenderungen");
      await expect(page.getByTestId("picker-list")).toBeVisible();
    });

    test("one column: both wordings below each other outside the answer, and each opens its original with the mark", async ({ page }) => {
      await ask(page, "1779.00");
      const notice = page.getByRole("region", { name: HEADING });
      await expect(notice).toBeVisible();
      await expect(page.getByTestId("evidence-answer").getByTestId("list-notices")).toHaveCount(0);
      const places = notice.getByTestId("list-place");
      await expect(places.getByTestId("list-where")).toHaveText(["Excel-Datei, Zelle E555", "PDF, Seite 622"]);
      await expect(places.getByTestId("list-excerpt")).toHaveText(["Immunoassay", "Immunassay"]);
      const [above, below] = [(await places.nth(0).boundingBox())!, (await places.nth(1).boundingBox())!];
      expect([above.x, above.y + above.height <= below.y]).toEqual([below.x, true]);
      const mark = notice.locator("mark").first();
      expect(await mark.evaluate((m) => [getComputedStyle(m).textDecorationLine, Number(getComputedStyle(m).fontWeight) >= 600])).toEqual(["underline", true]);

      await notice.getByRole("button", { name: "Analysenliste (Arbeitsmappe), 1. Juli 2026, Zelle E555" }).click();
      await expect(page.getByTestId("viewer").getByTestId("cell-E555")).toHaveAttribute("data-marked", "true");
      await page.getByRole("button", { name: "Schliessen" }).click();
      await notice.getByRole("button", { name: "Analysenliste (PDF), 1. Juli 2026, S. 622" }).click();
      await expect(page.getByTestId("viewer").getByTestId("viewer-page")).toHaveText(/^Seite 622/);
      await expect(page.getByTestId("viewer").getByTestId("viewer-mark").first()).toBeVisible();
      await page.getByRole("button", { name: "Schliessen" }).click();
      await sound(page);
    });

    test("two columns of one position, and both whole texts opened with the keyboard", async ({ page }) => {
      await ask(page, "6299.61");
      const columns = page.getByTestId("list-column");
      await expect(columns).toHaveCount(2);
      for (const [i, column] of ["Bezeichnung", "Bemerkungen"].entries()) {
        await expect(columns.nth(i).getByRole("heading")).toHaveText(HEADING);
        await expect(columns.nth(i)).toContainText(`der Wortlaut der Spalte «${column}» in der Excel-Datei und im PDF nicht gleich.`);
        const whole = columns.nth(i).getByTestId("list-whole");
        await expect(whole.getByTestId("list-text").first()).toBeHidden();
        await whole.locator("summary").focus();
        await page.keyboard.press("Enter");
        const { workbook, pdf } = RECORDED.positions["6299.61"].columns[i];
        expect(await whole.getByTestId("list-text").evaluateAll((all) => all.map((t) => t.textContent))).toEqual([workbook.text, pdf.text]);
        await expect(whole.getByTestId("list-text").first()).toBeVisible();
      }
      await sound(page);
    });

    test("no notice at a prepared question and at a pair that say the same", async ({ page }) => {
      for (const question of ["1368.00", "pair-a", "pair-b", "6203.56"]) {
        await ask(page, question);
        await expect(page.getByTestId("list-notices")).toHaveCount(0);
      }
      await sound(page);
    });

    test("a pair: each notice stands under its position, also the one that was not compared", async ({ page }) => {
      await page.route(LIST_CHECK, (route) => {
        const url = new URL(route.request().url());
        const [one, other] = url.searchParams.getAll("position");
        const differs = JSON.parse(JSON.stringify(RECORDED.positions["1779.00"]).replaceAll('"position":"1779.00"', `"position":"${one}"`));
        const positions = [differs, { position: other, state: "nicht verglichen", columns: [] }];
        return route.fulfill({ json: { ...RECORDED.body, comparison_key: url.pathname.split("/").at(-2), positions } });
      });
      await ask(page, "pair-a");
      const held = page.getByTestId("list-position");
      await expect(held).toHaveCount(2);
      await expect(held.nth(0).getByRole("heading")).toHaveText(["1368.00", HEADING]);
      await expect(held.nth(1)).toHaveText(FAILED("4700.00"));
      await sound(page);
    });

    test("the general change stands closed outside the picker and opens with the keyboard, each place at its original", async ({ page }) => {
      const general = page.getByTestId("general-change");
      await expect(page.getByTestId("picker").getByTestId("general-change")).toHaveCount(0);
      const line = general.getByText("Auch geändert: ein Verweis in den Einleitenden Bemerkungen der Liste");
      await expect(line).toBeVisible();
      await expect(general.getByTestId("general-place").first()).toBeHidden();
      expect((await general.boundingBox())!.y).toBeGreaterThan((await page.getByTestId("picker").boundingBox())!.y);
      await general.locator("summary").focus();
      await page.keyboard.press("Enter");
      await expect(general.getByText("Dieser Verweis gehört zu keiner Position und zählt darum nicht zu den 174 geänderten Positionen.")).toBeVisible();
      const places = general.getByTestId("general-place");
      await expect(places).toHaveCount(3);
      for (const [i, page_] of [4, 4, 8].entries()) {
        await places.nth(i).getByTestId("source").click();
        await expect(page.getByTestId("viewer").getByTestId("viewer-page")).toHaveText(new RegExp(`^Seite ${page_} `));
        await expect(page.getByTestId("viewer").getByTestId("viewer-mark").first()).toBeVisible();
        await page.getByRole("button", { name: "Schliessen" }).click();
      }
      await expect(page.getByTestId("evidence-answer")).toHaveCount(0); // opening it asks no question
      await sound(page);
      await general.locator("summary").focus();
      await page.keyboard.press("Enter");
      await expect(places.first()).toBeHidden();
    });

    for (const [what, answer] of [
      ["is refused", { status: 503, contentType: "application/problem+json", body: "{}" }],
      ["cannot be read", { status: 200, contentType: "application/json", body: '{"schema":"list-check/1"}' }],
      ["does not arrive", null],
    ] as const) {
      test(`a request that ${what} says so below a whole answer`, async ({ page }) => {
        await page.route(LIST_CHECK, (route) => (answer ? route.fulfill(answer) : route.abort()));
        await ask(page, "1779.00");
        await expect(page.getByTestId("list-notices")).toHaveText(FAILED("1779.00"));
        await expect(page.getByRole("heading", { name: HEADING })).toHaveCount(0);
        await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
        await expect(page.getByTestId("search-failure")).toHaveCount(0);
        await sound(page);
      });
    }

    test("the answer does not wait for the comparison of the two files", async ({ page }) => {
      let release = () => undefined as void;
      const held = new Promise<void>((resolve) => (release = resolve));
      await page.route(LIST_CHECK, async (route) => {
        await held;
        await route.continue();
      });
      await page.getByTestId("picker-search").fill("1779.00");
      await page.getByTestId("picker-search").press("Enter");
      await page.getByTestId("ask").click();
      await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
      const before = await page.getByTestId("evidence-answer").evaluate((a) => a.outerHTML);
      await expect(page.getByTestId("list-notices")).toHaveCount(0);
      release();
      await expect(page.getByTestId("list-notices")).toBeVisible();
      expect(await page.getByTestId("evidence-answer").evaluate((a) => a.outerHTML)).toBe(before);
    });
  });
}
