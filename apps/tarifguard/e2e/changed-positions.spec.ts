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
      await page.goto("/change-analyst/alle-aenderungen");
      await expect(page.getByTestId("picker-list")).toBeVisible();
    });

    test("one position of each kind is found by its number with the keyboard and answered", async ({ page }) => {
      expect(KINDS).toHaveLength(19);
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

    // each statement or sentence and what it may not stand without: one element, all of it on screen
    const UNITS: [string, string, string[]][] = [
      ["1474.10", '[data-kind="commentary"]:has([data-testid="list-text"])', [
        "Die Position 1474.10 kann nicht mehr für PlGF zu Lasten der OKP verrechnet werden.",
        "Genauer steht es in der Analysenliste, Spalte «Limitationen»:",
        "Nicht zur Bestimmung des Placental Growth Factors (PlGF) zum Screening auf Präeklampsie im ersten Trimester bei asymptomatischen Schwangeren.",
      ]],
      ["1779.00", '[data-kind="commentary"]:has-text("Sie ist auch nicht mit der Position 1474.10")', [
        "Die Position 1779.00 ist nicht kumulierbar mit der Position 1777.00", "Sie ist auch nicht mit der Position 1474.10",
      ]],
      ["1653.00", '[data-role="redaktionell"]', ["Sie wurde vereinheitlicht.", "Diese Anpassung betrifft nur das Inhaltsverzeichnis im PDF der Liste."]],
      ["6206.56", '[data-form="reference_edition"]', ["für die Hochdurchsatz-Sequenzierung ab dem 1. Juli 2026", "Dezember 2014", "Version 2 vom Januar 2026, Kapitel 4 bis 8"]],
      ["6299.61", '[data-form="sr_number"]', ["SR 811.11 statt SR 11.11.", "Das Änderungsdokument des BAG druckt hier noch die alte Angabe SR 11.11."]],
    ];
    for (const [search, order] of [["einfach", "fest"], ["agent", "fest"], ["einfach", "modell"]] as const) {
      test(`what restricts a statement is in sight with it (${search}, ${order})`, async ({ page }) => {
        await page.getByTestId("way-" + search).check();
        await page.getByTestId("order-" + order).check();
        for (const [position, selector, parts] of UNITS) {
          await page.getByTestId("picker-search").fill(position);
          await page.getByTestId("picker-search").press("Enter");
          await page.getByTestId("ask").click();
          await expect(page.getByTestId("answer-positions")).toContainText(position);
          await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
          await expect(page.getByTestId("search-failure")).toHaveCount(0);
          await expect(page.getByTestId("order-failure")).toHaveCount(0);
          const unit = page.getByTestId("evidence-answer").locator(selector);
          await expect(unit).toHaveCount(1);
          for (const state of ["closed", "open"]) {
            for (const part of parts) await expect(unit.getByText(part).first(), `${position}, ${state}`).toBeVisible();
            await page.getByTestId("evidence-answer").evaluate(openAll);
          }
        }
      });
    }

    // Erhan's second round (25 December 2026): footnote 1 lists 6500.56 and not 6500.53, and both have a quote of section 4.1
    test("the sentences of section 2.3 stand at 6500.56 in the order of the original and not at 6500.53", async ({ page }) => {
      const five = [
        "Die aktualisierten Abschnitte legen erhöhte Qualitätsstandards, strengere Dokumentationspflichten, verbesserte Validierungsprozesse und einen verstärkten Datenschutz fest.",
        "Neu sind unter anderem klarere Vorgaben zu gesetzlichen Rahmenbedingungen, Labororganisation, Qualitätssicherung sowie einheitliche Berichtsformate mit strengeren Anforderungen an Rückverfolgbarkeit und Transparenz.",
        "Patienten und Patientinnen erhalten auf Wunsch Einsicht in die Befunde, welche sie gemäss Einverständniserklärung erfahren möchten.",
        "Auch der Umgang mit Varianten von unklarer klinischer Bedeutung und die Anforderungen an Datenspeicherung, -löschung und -schutz wurden präzisiert und an geltende Datenschutzgesetze angepasst.",
        "In der AL wird die Referenzierung in den entsprechenden Positionen angepasst.",
      ];
      const corrected = "Der Fehler wird im PDF- und im Excel-Format der AL behoben.";
      const described = page.locator('[data-role="beschreibung"]').getByTestId("commentary-text");
      for (const [position, texts] of [["6500.56", [...five, corrected]], ["6500.53", [corrected]]] as const) {
        await page.getByTestId("picker-search").fill(position);
        await page.getByTestId("picker-search").press("Enter");
        await answered(page, "changed-" + position);
        await expect(described).toHaveText(texts);
        await expect(page.getByTestId("evidence-answer").getByText("das Wort «und» zweimal.").first()).toBeVisible();
      }
    });

    test("footnote 3 stands in the quote of its sentence, and each of the two opens at its own place", async ({ page }) => {
      await page.getByTestId("picker-search").fill("1374.00");
      await page.getByTestId("picker-search").press("Enter");
      await answered(page, "changed-1374.00");
      const quote = page.locator('[data-kind="commentary"]').filter({ hasText: "2019 wird als Basisjahr verwendet" });
      await expect(quote).toHaveCount(1);
      const links = quote.locator(':scope > [data-testid="sources"]').getByTestId("source");
      await expect(links).toHaveText(["Kommentar des BAG (PDF), 1. Juli 2026, S. 5", "Kommentar des BAG (PDF), 1. Juli 2026, S. 5, mit Fussnote 3"]);
      for (const [i, begin] of ["Von 2019 bis 2023", "2019 wird als Basisjahr"].entries()) {
        await expect(links.nth(i)).toHaveAttribute("data-find", new RegExp(`^\\["${begin}`));
      }
      await expect(page.getByText("Fussnote 3", { exact: false })).toHaveCount(1);
    });

    test("a cell of the new position's row opens in the workbook with its mark", async ({ page }) => {
      await page.getByTestId("picker-search").fill("1779.00");
      await page.getByTestId("picker-search").press("Enter");
      await answered(page, "changed-1779.00");
      await page.getByTestId("row-cells").getByRole("button", { name: /^Analysentechnik: / }).click();
      await expect(page.getByTestId("viewer").getByTestId("cell-E555")).toHaveAttribute("data-marked", "true");
      await expect(page.getByTestId("viewer").getByTestId("cell-E555")).toContainText("Immunoassay");
      await page.getByRole("button", { name: "Schliessen" }).click();
    });

    test("the search for 6299.50 shows why it is not in the list, and each file at its place", async ({ page }) => {
      await page.getByTestId("picker-search").fill("6299.50");
      await expect(page.getByTestId("picker-list")).toHaveCount(0);
      const note = page.getByTestId("picker-note");
      await expect(note).toContainText(
        "6299.50 ist nicht unter den 174 Änderungen, weil in beiden Excel-Dateien schon SR 811.11 steht (Zellen I1227 und I1228). " +
          "Korrigiert wurde nur das PDF der Liste: im Januar SR 11.11 (Seite 874), im Juli SR 811.11 (Seite 881).",
      );
      await note.getByTestId("source").first().click();
      await expect(page.getByTestId("viewer").getByTestId("viewer-page")).toHaveText(/^Seite 874/);
      await expect(page.getByTestId("viewer").getByTestId("viewer-mark").first()).toBeVisible();
      await page.getByRole("button", { name: "Schliessen" }).click();
      expect(await page.evaluate(sideways)).toEqual([]);
    });
  });
}

test("the list is used with the keyboard alone", async ({ page }) => {
  await page.goto("/change-analyst/alle-aenderungen");
  await expect(page.getByTestId("picker-list")).toHaveValue(""); // nothing is chosen yet
  await page.getByTestId("picker-search").focus();
  await page.keyboard.type("placental growth factor (plgf)");
  await expect(page.getByTestId("picker-count")).toHaveText("1 von 174 Positionen");
  await page.keyboard.press("Tab");
  await expect(page.getByTestId("picker-list")).toBeFocused();
  await page.keyboard.press("ArrowDown"); // the first position of the list, the one a browser would show as chosen
  await expect(page.getByLabel("Frage")).toHaveValue("1779.00");
});
