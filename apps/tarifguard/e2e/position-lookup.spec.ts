import { expect, type Page, request, test } from "@playwright/test";

import { controlsWithoutName, sideways } from "../tests/page-checks";

/**
 * MOCK API: a position number that is not among the changed ones, typed into the search field, and the reading notes below an
 * answer, at a desktop's and a phone's width. The responses are recorded from the real API (tests/fixtures/position-lookup.json,
 * reading-notes.json). The same on the real API: docs/evidence/2026-12-25-position-lookup/scripts/look.mjs.
 */
const MOCK = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}/api/v1`;
const LOOK_UP = /\/api\/analyst\/comparisons\/[0-9a-f]{64}\/list-check\?position=/;
const NOTES = /\/api\/analyst\/comparisons\/[0-9a-f]{64}\/reading-notes\?position=/;
const DATES = "vom 1. Januar 2026 und vom 1. Juli 2026";
const SCOPE = "Verglichen wurden die ganze Zeile der Excel-Datei und der ganze Eintrag im PDF, in beiden Fassungen.";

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

async function sound(page: Page) {
  expect(await page.evaluate(sideways)).toEqual([]);
  expect(await page.evaluate(controlsWithoutName)).toEqual([]);
}

/** Every link of the part opens its original with a mark. */
async function openAll(page: Page, testId: string, links: string[]) {
  const sources = page.getByTestId(testId).getByTestId("source");
  await expect(sources).toHaveText(links);
  for (let i = 0; i < links.length; i += 1) {
    const cells = (await sources.nth(i).getAttribute("data-mode")) === "cells";
    await sources.nth(i).click();
    await expect(page.getByTestId("viewer").locator(cells ? 'tr[data-marked="true"]' : '[data-testid="viewer-mark"]').first()).toBeVisible();
    await page.getByRole("button", { name: "Schliessen" }).click();
  }
}

async function ask(page: Page, question: string) {
  if (question.startsWith("pair-")) await page.getByLabel("Frage").selectOption(question);
  else {
    await page.getByTestId("picker-search").fill(question);
    await page.getByTestId("picker-search").press("Enter");
  }
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("evidence-answer")).toHaveAttribute("data-revision", "2");
  await expect(page.getByTestId("reading-notes-phase")).toHaveAttribute("data-phase", "done");
}

for (const width of [1280, 390]) {
  test.describe(`at ${width} px`, () => {
    test.beforeEach(async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto("/change-analyst/alle-aenderungen");
      await expect(page.getByTestId("picker-list")).toBeVisible();
    });

    test("an unchanged number says so with its tariff, and opens all four files at their marks", async ({ page }) => {
      const asked = new Set<string>(); // the development server draws every part twice and so asks twice
      page.on("request", (r) => LOOK_UP.test(r.url()) && asked.add(new URL(r.url()).search));
      await page.getByTestId("picker-search").pressSequentially("1021.00");
      const status = page.getByTestId("list-status");
      await expect(status.getByRole("status")).toHaveText(`1021.00 Albumin: keine Änderung zwischen den Fassungen ${DATES}. Der Tarif beträgt in beiden 2.3 Taxpunkte.`);
      await expect(status.getByText(SCOPE)).toBeVisible();
      expect([...asked]).toEqual(["?position=1021.00"]); // nothing before the number was complete
      await expect(page.getByTestId("picker-count")).toHaveText("0 von 174 Positionen");
      const [count, below] = [(await page.getByTestId("picker-count").boundingBox())!, (await status.boundingBox())!];
      expect(below.y).toBeGreaterThan(count.y);
      expect(below.y).toBeLessThan((await page.getByTestId("picker-empty").boundingBox())!.y);
      await openAll(page, "list-status", [
        "Analysenliste (Arbeitsmappe), 1. Januar 2026, Zellen C13, D13", "Analysenliste (PDF), 1. Januar 2026, S. 76",
        "Analysenliste (Arbeitsmappe), 1. Juli 2026, Zellen C13, D13", "Analysenliste (PDF), 1. Juli 2026, S. 76",
      ]);
      await expect(page.getByTestId("evidence-answer")).toHaveCount(0);
      await sound(page);
    });

    test("an unchanged number whose two files of July differ has the notice with it", async ({ page }) => {
      await page.getByTestId("picker-search").fill("3451.00");
      const status = page.getByTestId("list-status");
      await expect(status).toContainText("Der Tarif beträgt in beiden 42.3 Taxpunkte.");
      await expect(status.getByRole("heading")).toHaveText("Excel-Datei und PDF sind hier nicht wortgleich");
      await expect(status.getByTestId("list-excerpt")).toHaveText(["1 pro Antibiotikum, maximal 5", "1 pro Antibiotikum"]);
      await sound(page);
    });

    test("a number of no file is said to be in none; a changed one, the noted one and an incomplete one have no such text", async ({ page }) => {
      const search = page.getByTestId("picker-search");
      await search.fill("1999.00");
      await expect(page.getByTestId("list-status")).toHaveText("1999.00 steht in keiner der beiden Fassungen der Analysenliste (1. Januar 2026 und 1. Juli 2026). Bitte prüfe die Nummer.");
      await sound(page);
      for (const [number, seen] of [["6299.50", "picker-note"], ["4700.00", "picker-list"], ["1779.00", "picker-list"], ["1021", "picker-empty"]]) {
        await search.fill(number);
        await expect(page.getByTestId(seen)).toBeVisible();
        await expect(page.getByTestId("list-status")).toHaveCount(0);
      }
    });

    test("a number that a file prints without its being a position says where, and opens each place", async ({ page }) => {
      const none = (number: string) => `${number} ist in keiner der beiden Fassungen der Analysenliste (1. Januar 2026 und 1. Juli 2026) eine Position.`;
      const pdf = (n: number, of: string) => `Analysenliste (PDF), 1. ${of} 2026, S. ${n}`;
      const cell = (ref: string, of: string) => `Analysenliste (Arbeitsmappe), 1. ${of} 2026, Zelle ${ref}`;
      for (const [number, says, links] of [
        ["2520.00", "Im PDF steht «2520.00» als Taxpunkte bei 6400.66 und 6401.66.", [pdf(909, "Januar"), pdf(917, "Januar"), pdf(916, "Juli"), pdf(924, "Juli")]],
        ["2610.00", "Im PDF steht «2610.00» als Taxpunkte bei 6230.60.", [pdf(715, "Januar"), pdf(716, "Juli")]],
        ["6225.56", "In der Excel-Datei steht «6225.56» in der Spalte «Limitationen» von 6225.60, im PDF nicht.", [cell("I1083", "Januar"), cell("I1084", "Juli")]],
        ["6230.61", "In der Excel-Datei steht «6230.61» in der Spalte «Kumulierbarkeit» von 6232.56, im PDF nicht.", [cell("K1091", "Januar"), cell("K1092", "Juli")]],
      ] as const) {
        await page.getByTestId("picker-search").fill(number);
        const status = page.getByTestId("list-status");
        await expect(status.getByRole("status")).toHaveText(`${none(number)} ${says}`);
        await expect(status).toHaveAttribute("data-state", "keine Position");
        await expect(status.getByText(SCOPE)).toHaveCount(0);
        await openAll(page, "list-status", [...links]);
        await sound(page);
      }
    });

    test("a look-up that fails or cannot be read says so, and the number typed again is asked again", async ({ page }) => {
      let release = () => undefined as void;
      const held = new Promise<void>((resolve) => (release = resolve));
      let answer: "fails" | "is unreadable" | "is right" = "fails";
      await page.route(LOOK_UP, async (route) => {
        await held;
        if (answer === "fails") await route.abort();
        else if (answer === "is unreadable") await route.fulfill({ status: 200, contentType: "application/json", body: '{"schema":"list-check/1"}' });
        else await route.fallback();
      });
      const [search, status] = [page.getByTestId("picker-search"), page.getByTestId("list-status")];
      await search.fill("1021.00");
      await expect(status).toHaveText("1021.00 wird in den amtlichen Dateien nachgeschlagen…");
      release();
      for (const next of ["is unreadable", "is right"] as const) {
        await expect(status).toHaveText("1021.00 konnte gerade nicht nachgeschlagen werden. Bitte gib die Nummer nochmals ein.");
        await expect(status.getByTestId("source")).toHaveCount(0);
        await expect(page.getByTestId("picker-empty")).toHaveText("Keine der 174 geänderten Positionen passt zu «1021.00».");
        await sound(page);
        answer = next;
        await search.press("Backspace");
        await expect(status).toHaveCount(0);
        await search.press("0");
      }
      await expect(status).toContainText("1021.00 Albumin: keine Änderung zwischen den Fassungen");
    });

    test("the notes stand between the answer and the notice, with the quote as a quote, and open their places", async ({ page }) => {
      await ask(page, "1374.00");
      const notes = page.getByRole("region", { name: "Lesehilfe" });
      await expect(notes).toBeVisible();
      await expect(notes.getByTestId("reading-note")).toHaveCount(2);
      await expect(notes.getByTestId("reading-quote")).toHaveText(/^In diesem Zusammenhang empfiehlt der Runde Tisch Kostendämpfung, .* führt\.$/);
      await expect(notes.getByRole("heading")).toHaveText(["Lesehilfe"]);
      expect(await page.getByTestId("evidence-answer").evaluate((a) => a.nextElementSibling?.getAttribute("data-testid"))).toBe("reading-notes");
      await openAll(page, "reading-notes", ["Kommentar des BAG (PDF), 1. Juli 2026, S. 4", "Kommentar des BAG (PDF), 1. Juli 2026, S. 4", "Kommentar des BAG (PDF), 1. Juli 2026, S. 5"]);
      await sound(page);
    });

    test("each question has its own notes, the pair the one of 4700.00, and others none", async ({ page }) => {
      for (const [question, wanted] of [["4707.10", ["monitoring"]], ["6500.56", ["fehler"]], ["pair-a", ["monitoring"]], ["pair-b", []], ["6500.53", []]] as const) {
        await ask(page, question);
        expect(await page.getByTestId("reading-note").evaluateAll((all) => all.map((n) => (n as HTMLElement).dataset.note))).toEqual(wanted);
        if (question === "pair-a") await expect(page.getByTestId("reading-notes")).toContainText("nicht 4700.00 allein.");
      }
      await page.getByTestId("way-agent").check(); // whatever search way was chosen
      await ask(page, "6500.56");
      await expect(page.getByTestId("reading-note")).toHaveCount(1);
      await sound(page);
    });

    test("a request for the notes that fails, or is slow, leaves the answer as it is", async ({ page }) => {
      let release = () => undefined as void;
      const held = new Promise<void>((resolve) => (release = resolve));
      await page.route(NOTES, async (route) => {
        await held;
        await route.fulfill({ status: 503, contentType: "application/problem+json", body: "{}" });
      });
      await page.getByTestId("picker-search").fill("1374.00");
      await page.getByTestId("picker-search").press("Enter");
      await page.getByTestId("ask").click();
      await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
      const before = await page.getByTestId("evidence-answer").evaluate((a) => a.outerHTML);
      await expect(page.getByTestId("reading-notes-phase")).toHaveAttribute("data-phase", "open");
      release();
      await expect(page.getByTestId("reading-notes-phase")).toHaveAttribute("data-phase", "done");
      await expect(page.getByTestId("reading-notes")).toHaveCount(0);
      expect(await page.getByTestId("evidence-answer").evaluate((a) => a.outerHTML)).toBe(before);
      await sound(page);
    });
  });
}

test("a stored run has no reading notes", async ({ page }) => {
  const asked: string[] = [];
  page.on("request", (r) => /reading-notes/.test(r.url()) && asked.push(r.url()));
  await page.goto("/change-analyst/gespeichert/P04");
  await expect(page.getByTestId("evidence-answer")).toBeVisible();
  await expect(page.getByTestId("reading-notes")).toHaveCount(0);
  expect(asked).toEqual([]);
});
