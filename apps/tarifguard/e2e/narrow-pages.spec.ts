import { type APIRequestContext, expect, type Page, request, test } from "@playwright/test";

/**
 * MOCK API, the pages of the console at the widths of two phones, the breakpoint sm and a desktop: no
 * page is wider than the window, so nothing of it scrolls sideways. What is wide by nature, a table or
 * a list of records, scrolls inside its own box. The comparison page is measured in its three states with
 * every <details> open: with the card of 4700.00, after a second import (its select names two stored
 * comparisons), and with an ad-hoc brief for 6107.35 and its agent run.
 */
const MOCK = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}/api/v1`;
const WIDTHS = [320, 390, 640, 1280];

/** One import on the mock, asked for until it is over. */
async function importOnce(api: APIRequestContext) {
  expect((await api.post(MOCK + "/imports")).status()).toBe(202);
  await api.get(MOCK + "/imports/latest");
  expect((await (await api.get(MOCK + "/imports/latest")).json()).status).toBe("done");
}

/** The mock with this many imports behind it: the other journeys find it as this one found it. */
async function withImports(count: number) {
  const api = await request.newContext();
  expect((await api.delete(MOCK + "/imports")).status()).toBe(204);
  for (let n = 0; n < count; n++) await importOnce(api);
  await api.dispose();
}

let found = 0;
test.beforeAll(async () => {
  const api = await request.newContext();
  found = (await (await api.get(MOCK + "/imports")).json()).length;
  await api.dispose();
});
test.afterAll(() => withImports(found));

/** The page's width against the window's, and what stands past the right edge outside a box that scrolls. */
async function measured(page: Page) {
  return page.evaluate(() => {
    const window_ = document.documentElement.clientWidth;
    const scrolls = (el: Element | null): boolean =>
      el !== null && el !== document.body && el !== document.documentElement &&
      (["auto", "scroll", "hidden"].includes(getComputedStyle(el).overflowX) || scrolls(el.parentElement));
    const past = Array.from(document.querySelectorAll("body *"))
      .filter((el) => el.getBoundingClientRect().right > window_ + 0.5 && !scrolls(el.parentElement))
      .map((el) => {
        const named = el.closest("[data-testid]")?.getAttribute("data-testid") ?? "";
        return `${el.tagName.toLowerCase()} in «${named}» to ${Math.round(el.getBoundingClientRect().right)} px`;
      });
    return { width: document.documentElement.scrollWidth, past: past.slice(0, 5) };
  });
}

async function expectNoWiderThanTheWindow(page: Page, what: string, width: number) {
  await page.evaluate(() => document.fonts.ready);
  expect.soft(await measured(page), `${what} at ${width} px`).toEqual({ width, past: [] });
}

/** Every <details> of the page opened, also those that only appear inside an opened one. */
async function openDetails(page: Page) {
  const closed = page.locator("details:not([open])");
  while (await closed.count()) await closed.first().evaluate((el) => ((el as HTMLDetailsElement).open = true));
}

for (const width of WIDTHS) {
  test.describe(`at ${width} px`, () => {
    test.beforeEach(({ page }) => page.setViewportSize({ width, height: 900 }));

    test("the pages of the inherited base are no wider than the window", async ({ page }) => {
      const shown: [string, () => Promise<void>][] = [
        ["/", () => expect(page.getByRole("heading", { name: "TarifGuard Console" })).toBeVisible()],
        ["/search", () => expect(page.getByText("AA.00.0010").first()).toBeVisible()],
        ["/review", () => expect(page.getByRole("button", { name: /Approve proposal/ })).toBeVisible()], // its form
        ["/explain", () => expect(page.getByRole("button", { name: "Explain" })).toBeVisible()],
        ["/coding-check", () => expect(page.getByRole("main").getByRole("button").first()).toBeVisible()],
      ];
      for (const [address, ready] of shown) {
        await page.goto(address);
        await ready();
        await expectNoWiderThanTheWindow(page, address, width);
      }
    });

    test("the evidence answer and the stored runs are no wider than the window", async ({ page }) => {
      await withImports(1);
      await page.goto("/change-analyst/alle-aenderungen");
      await expect(page.getByTestId("ask")).toBeEnabled();
      await page.getByLabel("Frage").selectOption("pair-a");
      await page.getByTestId("ask").click();
      await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done", { timeout: 15_000 });
      await expect(page.locator('[data-kind="check"]')).toHaveCount(3);
      await expectNoWiderThanTheWindow(page, "/change-analyst/alle-aenderungen with the answer to pair-a", width);

      await page.goto("/change-analyst/gespeichert");
      await expect(page.getByText("P01").first()).toBeVisible();
      await expectNoWiderThanTheWindow(page, "/change-analyst/gespeichert", width);

      // the stored run with an agent's search: its table of model steps is the widest thing on it
      await page.goto("/change-analyst/gespeichert/P04");
      await expect(page.getByTestId("evidence-answer")).toBeVisible();
      await openDetails(page);
      await expect(page.getByTestId("agent-steps").getByRole("table")).toBeVisible();
      await expectNoWiderThanTheWindow(page, "/change-analyst/gespeichert/P04", width);
    });

    test("the comparison page is no wider than the window, whatever it shows", async ({ page }) => {
      await withImports(1);
      await page.goto("/change-analyst/vergleichsarm");
      const comparison = page.getByTestId("comparison");
      await comparison.getByTestId("example-4700.00").click();
      await expect(page.getByTestId("position-4700.00")).toBeVisible();
      await expect(page.getByTestId("step-reasons")).toBeVisible();
      await openDetails(page);
      await expectNoWiderThanTheWindow(page, "the comparison with the card of 4700.00", width);

      await withImports(2);
      await page.reload();
      await expect(page.getByLabel("Gespeicherter Vergleich")).toBeVisible();
      await comparison.getByTestId("example-4700.00").click();
      await expect(page.getByTestId("position-4700.00")).toBeVisible();
      await openDetails(page);
      await expectNoWiderThanTheWindow(page, "the comparison after a second import", width);

      await page.getByLabel("Positionen").fill("6107.35");
      await page.getByRole("button", { name: "Brief erstellen" }).click();
      const brief = page.getByTestId("adhoc-brief");
      await expect(brief.getByTestId("position-6107.35")).toBeVisible();
      await brief.getByTestId("agent-start").click();
      await expect(brief.getByTestId("agent-searches")).toBeVisible();
      await openDetails(page);
      await expectNoWiderThanTheWindow(page, "the ad-hoc brief for 6107.35 with its agent run", width);
    });
  });
}
