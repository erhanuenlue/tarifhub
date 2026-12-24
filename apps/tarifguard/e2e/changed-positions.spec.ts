import { expect, type Page, request, test } from "@playwright/test";

import { evidenceFixtures, expectedCards, mismatches, openAll, readCards } from "../tests/evidence-expect";
import { controlsWithoutName, sideways } from "../tests/page-checks";

/**
 * MOCK API: any changed position asked from the list below the six questions, at a desktop's and a phone's
 * width. The answers are recorded from the real API with the approvals in effect (tests/fixtures/evidence/
 * changed-*.json, one position of each kind, and the two pairs in real-*.json): each shows its cards in the
 * server's order with the sources the fixture names, nothing scrolls sideways, and every control has a name. The
 * same against the real API is e2e-live/evidence-answer.spec.ts.
 */
const MOCK = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}/api/v1`;
const FIXTURES = evidenceFixtures();
const KINDS = Object.keys(FIXTURES).filter((n) => n.startsWith("changed-")).map((n) => n.slice("changed-".length));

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

async function answered(page: Page, name: string) {
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("evidence-answer")).toHaveAttribute("data-revision", "2");
  await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
  expect(mismatches(await page.getByTestId("evidence-answer").evaluate(readCards), expectedCards(FIXTURES[name][1]))).toEqual([]);
  expect(await page.evaluate(sideways), `${name}, closed`).toEqual([]);
  await page.getByTestId("evidence-answer").evaluate(openAll);
  expect(await page.evaluate(sideways), `${name}, open`).toEqual([]);
  expect(await page.evaluate(controlsWithoutName), name).toEqual([]);
}

for (const width of [1280, 390]) {
  test.describe(`at ${width} px`, () => {
    test.beforeEach(async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto("/change-analyst");
      await expect(page.getByTestId("picker-list")).toBeVisible();
    });

    test("one position of each kind is found by its number with the keyboard and answered", async ({ page }) => {
      expect(KINDS).toHaveLength(12);
      for (const position of KINDS) {
        await page.getByTestId("picker-search").fill(position);
        await expect(page.getByTestId("picker-count")).toHaveText("1 von 174 Positionen");
        await page.keyboard.press("Enter");
        await expect(page.getByLabel("Frage")).toHaveValue(position);
        await expect(page.getByTestId("not-measured")).toBeVisible();
        await answered(page, "changed-" + position);
      }
    });

    test("the two pairs repeat no sentence of «Beide Positionen»", async ({ page }) => {
      for (const [id, lines] of [["pair-a", 5], ["pair-b", 2]] as const) {
        await page.getByLabel("Frage").selectOption(id);
        await answered(page, "real-" + id);
        await expect(page.getByTestId("commentary-line")).toHaveCount(lines);
      }
    });

    test("the search for 6299.50 shows why it is not in the list, and each file at its place", async ({ page }) => {
      await page.getByTestId("picker-search").fill("6299.50");
      await expect(page.getByTestId("picker-list")).toHaveCount(0);
      const note = page.getByTestId("picker-note");
      await expect(note).toContainText("Im PDF der Liste wurde zusätzlich die Position 6299.50 korrigiert: SR 11.11 zu SR 811.11.");
      await note.getByTestId("source").first().click();
      await expect(page.getByTestId("viewer").getByTestId("viewer-page")).toHaveText(/^Seite 874/);
      await expect(page.getByTestId("viewer").getByTestId("viewer-mark").first()).toBeVisible();
      await page.getByRole("button", { name: "Schliessen" }).click();
      expect(await page.evaluate(sideways)).toEqual([]);
    });
  });
}

test("the list is used with the keyboard alone", async ({ page }) => {
  await page.goto("/change-analyst");
  await expect(page.getByTestId("picker-list")).toHaveValue(""); // nothing is chosen yet
  await page.getByTestId("picker-search").focus();
  await page.keyboard.type("placental growth factor (plgf)");
  await expect(page.getByTestId("picker-count")).toHaveText("1 von 174 Positionen");
  await page.keyboard.press("Tab");
  await expect(page.getByTestId("picker-list")).toBeFocused();
  await page.keyboard.press("ArrowDown"); // the first position of the list, the one a browser would show as chosen
  await expect(page.getByLabel("Frage")).toHaveValue("1779.00");
});
