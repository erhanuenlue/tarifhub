import fs from "node:fs";
import path from "node:path";

import { expect, type Page } from "@playwright/test";

/**
 * Shared by the offline journey (e2e/stored-runs.spec.ts) and the one on a real stack
 * (e2e-live/stored-runs.live.spec.ts): what the stored runs of 20 December 2026 hold, and how a
 * stored view is read. The units are read with the selectors and the normalisation of the drivers
 * that recorded the runs (docs/evidence/2026-12-20-agent-live/scripts/live/product-page.cjs and
 * comparison-page.cjs), so a stored view can be held to what the page showed that day.
 */
export const FOLDER = path.join(__dirname, "..", "..", "..", "docs", "evidence", "2026-12-20-agent-live");
const read = (file: string) => JSON.parse(fs.readFileSync(path.join(FOLDER, file), "utf8"));

export interface Cell {
  id: string;
  path: "produkt" | "vergleich";
  pair: "A" | "B";
  route: "claude" | "local";
  search_way: string;
  page: string;
}
export const MANIFEST = read("manifest.json") as {
  cells: Cell[];
  pairs: Record<string, string[]>;
  routes: Record<string, { model: string }>;
};
export const ROUTE_LABELS = { claude: "Claude API", local: "lokales Modell" } as const;

export interface Unit {
  kind: string | null;
  role?: string | null;
  position?: string | null;
  text: string;
}

/** What the page showed of a cell on 20 December, and its run ID. */
export function saved(cell: string): { units: Unit[]; runId: string } {
  const file = read(`answers/${cell}.json`);
  if (cell.startsWith("P")) {
    const answer = (Object.values(file.served) as { body: { answer_id?: string } }[])[0].body;
    return { units: file.state.units, runId: answer.answer_id as string };
  }
  return { units: file.units, runId: file.run_id };
}

/** The evidence answer's cards as product-page.cjs read them. */
export async function productUnits(page: Page): Promise<Unit[]> {
  return page.evaluate(() =>
    Array.from(document.querySelectorAll('[data-testid="evidence-answer"] [data-testid="card"]')).map((e) => ({
      kind: e.getAttribute("data-kind"),
      role: e.getAttribute("data-role"),
      position: e.getAttribute("data-position"),
      text: (e as HTMLElement).innerText.replace(/\n{2,}/g, "\n").trim(),
    })),
  );
}

/** The agent run's official lines, statements and notices as comparison-page.cjs read them. */
export async function comparisonUnits(page: Page): Promise<Unit[]> {
  return page.evaluate(() => {
    const run = document.querySelector('[data-testid="agent-run"]');
    if (!run) return [];
    const pick = (sel: string, kind: string) =>
      Array.from(run.querySelectorAll(sel)).map((e) => ({ kind, text: (e as HTMLElement).innerText.replace(/\n{2,}/g, "\n").trim() }));
    return [
      ...pick('[data-testid^="official-line-"]', "official"),
      ...pick('[data-testid="agent-claim"]', "statement"),
      ...pick('[data-testid="agent-nothing"], [data-testid="agent-notice"], [data-testid="agent-gate-notice"]', "notice"),
    ];
  });
}

/** Page and way of a run in the words of the list, from the manifest. */
const WAYS: Record<string, string> = { einfach: "Einfache Suche", agent: "Agent" };
export const pageAndWay = (cell: Cell) =>
  cell.path === "produkt" ? `Produktseite, Belegantwort, ${WAYS[cell.search_way]}` : "Vergleichsweg, Modell schreibt";

/** The head of the open run, held to the manifest: GESPEICHERT, route, model, date, ID, and below
 * them its page, way and pair. */
export async function expectLabel(page: Page, cell: Cell) {
  const label = page.getByTestId("stored-label");
  await expect(label).toHaveAttribute("data-origin", "GESPEICHERT");
  await expect(label.getByTestId("stored-origin")).toHaveText("GESPEICHERT");
  await expect(label.getByTestId("stored-route")).toHaveText(ROUTE_LABELS[cell.route]);
  await expect(label.getByTestId("stored-model")).toHaveText(MANIFEST.routes[cell.route].model);
  await expect(label.getByTestId("stored-date")).toHaveText("20. Dezember 2026");
  await expect(label.getByTestId("stored-id")).toHaveText(saved(cell.id).runId);
  await expect(page.getByTestId("stored-where")).toHaveText(
    `${pageAndWay(cell)}, Paar ${cell.pair} (${MANIFEST.pairs[cell.pair].join(" und ")})`,
  );
}

/** The open product run shows nothing of the checks or the wording's difference, and says so. */
export async function expectProductOfItsDay(page: Page, cell: Cell) {
  const answer = page.getByTestId("evidence-answer");
  await expect(answer).toBeVisible();
  await expect(answer.getByTestId("answer-mode")).toHaveText("Wiedergabe");
  await expect(answer.locator('[data-kind="check"]')).toHaveCount(0);
  await expect(answer.getByTestId("text-difference")).toHaveCount(0);
  await expect(answer.getByTestId("notice-check")).toHaveCount(0);
  await expect(answer).not.toContainText("Stand des Freigabebogens");
  await expect(answer).not.toContainText("Stand der Prüfung"); // its heading until 23 December
  await expect(answer).not.toContainText("Unterschied im Wortlaut");
  await expect(page.getByTestId("stored-later")).toContainText("«Stand des Freigabebogens» und «Unterschied im Wortlaut»");
  await expect(page.getByTestId("stored-approvals")).toHaveCount(cell.pair === "A" ? 1 : 0);
  expect(await productUnits(page)).toEqual(saved(cell.id).units);
}
