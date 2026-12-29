import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, type Locator, type Page, request, test } from "@playwright/test";

/**
 * MOCK API, the Change Analyst's cards at the widths of two phones, a tablet and a desktop, measured in
 * the browser's own layout. Both cards that name their frozen records: a line may break between the
 * date text and its chips, never inside either. A quote with a long web address of the BAG: it stays
 * inside its card and inside the view of the original, character for character the brief's text, and
 * the address breaks only where a line is too narrow for it. Nothing runs out of a card.
 */
const MOCK = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}/api/v1`;
const WIDTHS = [320, 390, 768, 1280]; // the date in the position card fits at 390 px, not at 320 px
const { item, anchors } = JSON.parse(
  readFileSync(path.join(__dirname, "../tests/fixtures/analyst-comparison.json"), "utf8"),
).positions["4700.00"];
const ADDRESS = "https://www.bag.admin.ch/de/newnsb/RxNnIGfBiQIRMoqCkJP-B";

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

/** Per record of a card: the date text and how many lines it and its chips take; and by how much the
 * card's content is wider than the card. */
async function layout(card: Locator) {
  return card.evaluate((el) => {
    const lines = (rects: DOMRect[]) => new Set(rects.map((r) => Math.round(r.top + r.height / 2))).size;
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
    return { records, overflow: el.scrollWidth - el.clientWidth };
  });
}

const WHOLE = {
  records: ["eingefroren 1. Januar 2026:", "eingefroren 1. Juli 2026:"].map((text) => ({ text, dateLines: 1, chips: 2, chipLines: 1 })),
  overflow: 0,
};

async function evidenceAnswer(page: Page): Promise<Locator> {
  await page.goto("/change-analyst/alle-aenderungen");
  await expect(page.getByTestId("ask")).toBeEnabled();
  await page.getByLabel("Frage").selectOption("pair-a");
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done", { timeout: 15_000 });
  const values = page.locator('[data-kind="value"]');
  for (const value of await values.all()) await value.getByTestId("overview-sources").locator("summary").click();
  return values;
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

/** How far the quote's text runs past its box, and on how many lines the address stands. */
async function quoted(quote: Locator) {
  return quote.evaluate((el, address) => {
    const node = document.createTreeWalker(el, NodeFilter.SHOW_TEXT).nextNode()!;
    const range = document.createRange();
    range.selectNodeContents(node);
    const right = Math.max(...Array.from(range.getClientRects()).map((r) => r.right));
    const at = node.textContent!.indexOf(address);
    range.setStart(node, at);
    range.setEnd(node, at + address.length);
    const lines = new Set(Array.from(range.getClientRects()).map((r) => Math.round(r.top))).size;
    return { past: Math.max(0, Math.round(right - el.getBoundingClientRect().right)), broken: lines > 1 };
  }, ADDRESS);
}

for (const width of WIDTHS) {
  test(`at ${width} px a quote with a long web address stays in its card and in the view of the original`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const card = await positionCard(page);
    const expected = { past: 0, broken: width < 768 }; // where the line is wide enough, the address stays whole
    const entry = card.locator("li").filter({ hasText: ADDRESS });
    await expect(entry).toHaveCount(1);
    expect(await quoted(entry.locator("blockquote"))).toEqual(expected);
    expect(await entry.locator("blockquote").textContent()).toBe(
      item.commentary.find((c: { text: string }) => c.text.includes(ADDRESS)).text,
    );

    await entry.getByRole("button", { name: "Stelle zeigen" }).click();
    const shown = page.getByTestId("viewer").locator("blockquote");
    await expect(shown).toBeVisible();
    expect(await quoted(shown)).toEqual(expected);
    expect(await shown.textContent()).toBe(anchors.find((a: { text: string | null }) => a.text?.includes(ADDRESS)).text);
  });
}
