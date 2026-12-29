import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, type Page, request, test } from "@playwright/test";

import { SELECTIONS } from "../lib/evidence";
import { openAll } from "../tests/evidence-expect";

/**
 * MOCK API: the six prepared answers read as they did before the short statements of 25 December 2026, character by
 * character. tests/fixtures/prepared-answers.json holds the text a reader sees of each on the built page of commit cb954a80,
 * every closed part opened, the answer's ID taken out (docs/evidence/2026-12-25-short-answers/scripts/page_text.mjs). ONLY A
 * NEW JUDGEMENT OF ERHAN'S CHANGES THIS RECORDING, as his of 27 December 2026 did for the pair 4700.00 with 1368.00: where a rule would change one of the six, the answer wins and the rule gives
 * way. The lines around the answer (the search way, the order, what has not been measured) are not in it. The JSON of the same
 * answers is held byte for byte by tools/commentary_rag/test_short_answers.py.
 */
const RECORDED: Record<string, string> = JSON.parse(readFileSync(path.join(__dirname, "../tests/fixtures/prepared-answers.json"), "utf8"));
const MOCK = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}/api/v1`;

/** The first place at which two texts differ, with its line and a few words of both; null where they are the same. */
function firstDifference(was: string, now: string): string | null {
  let i = 0;
  while (i < was.length && was[i] === now[i]) i += 1;
  if (i === was.length && i === now.length) return null;
  const line = was.slice(0, i).split("\n").length;
  const around = (text: string) => JSON.stringify(text.slice(Math.max(0, i - 40), i + 60));
  return `character ${i + 1}, line ${line}: recorded ${around(was)}, shown ${around(now)}`;
}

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

/** The page, with the comparison chosen in which the recording was made: an earlier spec may have imported again, and the mock
 * then lists a newer one. */
async function open(page: Page) {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/change-analyst/alle-aenderungen");
  const comparison = /\nVergleich\n([0-9a-f]{64})\n/.exec(RECORDED["4700.00"])![1];
  await page.getByLabel("Vorbereiteter Vergleich").selectOption(comparison);
}

/** The text a reader sees of the answer to one of the six, every closed part opened. */
async function read(page: Page, id: string, positions: string[]): Promise<string> {
  await page.getByLabel("Frage").selectOption(id);
  await page.getByTestId("ask").click();
  const view = page.getByTestId("evidence-answer");
  await expect(view).toHaveAttribute("data-revision", "2");
  await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
  await expect(page.getByTestId("answer-positions")).toContainText([...positions].sort()[0]);
  await view.evaluate(openAll);
  return (await view.innerText()).replaceAll((await view.getAttribute("data-answer-id"))!, "<ID>");
}

test("the six prepared answers read as recorded, character by character", async ({ page }) => {
  await open(page);
  expect(SELECTIONS).toHaveLength(6);
  for (const { id, positions } of SELECTIONS) {
    expect.soft(firstDifference(RECORDED[[...positions].sort().join("+")], await read(page, id, positions)), id).toBeNull();
  }
});

/* The pair 4700.00 with 1368.00 closes the sentences on each position under six more headings. The line that opens each and the note
 * under it are all that may differ from what Erhan judged on 23 December 2026; he judged the pair with them on 27 December. */
const PAIR = "1368.00+4700.00";
/** SHA-256 of the pair's recorded text before those lines. */
const PAIR_BEFORE = "e88baf5e37dc5030a2f4d3bfaeef71da80d2458486d6ffb6f6ce8b10de809f86";
const NOTE = "Auch Vorbehalte des BAG können hier stehen.";
const HEADINGS = [
  "Grund der Änderung (3 Sätze)", "Inkrafttreten (1 Satz)", "Folge und weiteres Vorgehen laut Kommentar (1 Satz)", // 1368.00
  "Grund der Änderung (4 Sätze)", "Inkrafttreten (1 Satz)", "Folge und weiteres Vorgehen laut Kommentar (4 Sätze)", // 4700.00
];

/** The text without the six headings, in their order, and the note under each: what is left, and how many lines went. */
function withoutHeadings(text: string): { rest: string; gone: number } {
  const lines = text.split("\n");
  let [from, gone] = [0, 0];
  for (const heading of HEADINGS) {
    const at = lines.indexOf(heading, from);
    if (at < 0 || lines[at + 1] !== NOTE) continue;
    lines.splice(at, 2);
    [from, gone] = [at, gone + 2];
  }
  return { rest: lines.join("\n"), gone };
}

test("the pair 4700.00 with 1368.00 differs from its text before by the twelve lines that open its closed parts, and by nothing else", async ({ page }) => {
  await open(page);
  const shown = withoutHeadings(await read(page, "pair-a", ["4700.00", "1368.00"]));
  expect(shown.gone).toBe(12);
  expect(firstDifference(withoutHeadings(RECORDED[PAIR]).rest, shown.rest)).toBeNull();
  expect(createHash("sha256").update(shown.rest).digest("hex")).toBe(PAIR_BEFORE);
});

test("a single changed character is noticed and its place named", () => {
  const was = RECORDED["1012.00"];
  const at = was.indexOf("01.02.2022");
  expect(firstDifference(was, was)).toBeNull();
  expect(firstDifference(was, was.slice(0, at) + "0" + was.slice(at))).toMatch(/^character \d+, line \d+: recorded .*01\.02\.2022/);
  expect(firstDifference(was, was + " ")).not.toBeNull();
});
