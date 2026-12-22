import { expect, type Locator, type Page, request, test } from "@playwright/test";

/**
 * MOCK API, both cards that name their frozen records: a line may break between the date text and its
 * chips, never inside either, and nothing of the records runs out of the card. Measured in the
 * browser's own layout at the widths of two phones, a tablet and a desktop.
 */
const MOCK = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}/api/v1`;
const WIDTHS = [320, 390, 768, 1280]; // the position card is wide enough at 390 px, not at 320 px

test.beforeAll(async () => {
  const api = await request.newContext();
  const listed = await (await api.get(MOCK + "/comparisons")).json();
  if (!Array.isArray(listed) || !listed.length) {
    expect((await api.post(MOCK + "/imports")).status()).toBe(202);
    await api.get(MOCK + "/imports/latest");
    await api.get(MOCK + "/imports/latest");
  }
  await api.dispose();
});

/** Per record of a card: the date text and how many lines it and its chips take; and what of the records
 * is wider than their row or runs out of the card. */
async function layout(card: Locator) {
  return card.evaluate((el) => {
    const lines = (rects: DOMRect[]) => new Set(rects.map((r) => Math.round(r.top + r.height / 2))).size;
    const box = el.getBoundingClientRect();
    const row = el.querySelector('[data-testid="frozen-records"]')!;
    const records = Array.from(row.children).map((record) => {
      const walker = document.createTreeWalker(record, NodeFilter.SHOW_TEXT);
      const dates: DOMRect[] = [];
      let text = "";
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        if (node.parentElement?.closest("[title]")) continue; // the chips have a title, the date text none
        const range = document.createRange();
        range.selectNodeContents(node);
        dates.push(...Array.from(range.getClientRects()).filter((r) => r.width > 0));
        text += node.textContent;
      }
      const chips = Array.from(record.querySelectorAll("[title]")).map((c) => c.getBoundingClientRect());
      return { text: text.replace(/\s+/g, " ").trim(), dateLines: lines(dates), chips: chips.length, chipLines: lines(chips) };
    });
    const outside = [row, ...Array.from(row.querySelectorAll("*"))].filter((c) => c.getBoundingClientRect().right > box.right);
    return { records, overflow: row.scrollWidth - row.clientWidth, outside: outside.length };
  });
}

const WHOLE = {
  records: ["eingefroren 1. Januar 2026:", "eingefroren 1. Juli 2026:"].map((text) => ({ text, dateLines: 1, chips: 2, chipLines: 1 })),
  overflow: 0,
  outside: 0,
};

async function evidenceAnswer(page: Page): Promise<Locator> {
  await page.goto("/change-analyst");
  await expect(page.getByTestId("ask")).toBeEnabled();
  await page.getByLabel("Frage").selectOption("pair-a");
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done", { timeout: 15_000 });
  return page.locator('[data-kind="value"]');
}

async function positionCard(page: Page): Promise<Locator> {
  await page.goto("/change-analyst/vergleichsarm");
  const comparison = page.getByTestId("comparison");
  await comparison.getByLabel("Position suchen").fill("4700.00");
  await comparison.getByTestId("row-4700.00").click();
  return page.getByTestId("position-4700.00");
}

for (const width of WIDTHS) {
  test(`at ${width} px no date text and no chips of a frozen record break`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    for (const [open, cards] of [[evidenceAnswer, 2], [positionCard, 1]] as const) {
      const found = await open(page);
      await expect(found).toHaveCount(cards);
      for (let i = 0; i < cards; i++) {
        await expect(found.nth(i).getByTestId("frozen-records")).toBeVisible();
        expect(await layout(found.nth(i))).toEqual(WHOLE);
      }
    }
  });
}
