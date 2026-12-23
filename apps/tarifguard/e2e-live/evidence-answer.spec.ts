import fs from "node:fs";
import path from "node:path";

import { expect, type Page, type Response, test } from "@playwright/test";

import { SELECTIONS } from "../lib/evidence";
import { expectedCards, type ExpectedSource, mismatches, openAll, readCards, type RecordedAnswer } from "../tests/evidence-expect";

/**
 * The evidence answer (Belegantwort) on a REAL installation: the product page /change-analyst of
 * a console connected to the real Analyst API and the BAG originals (the native start of
 * docs/agents/change-analyst.md). Each of the six questions is asked once in the stored current
 * comparison: the view must show every card of the API's own answer in its order with its sources
 * (tests/evidence-expect.ts, derived from the answer the browser received), carry the API's mode and
 * «ohne Modell», send no request to the agent or a provider, and every source button must open its
 * original with the place marked, those in the closed parts included (a page: a mark and no «nicht gefunden»; a workbook row: the listed
 * cells marked). No model runs on this path, so the run costs nothing.
 *
 *   ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=<folder> \
 *     npx playwright test -c playwright.analyst.config.ts e2e-live/evidence-answer.spec.ts
 *
 * ANALYST_E2E_SHOTS names a folder: a screenshot of each final view and of each opened source, and
 * per question a JSON with answer_id, revision, mode, and the times from the click to the last base
 * card and to revision 2 (nothing is written without it).
 */
const SHOTS = process.env.ANALYST_E2E_SHOTS;

function save(name: string, data: unknown) {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  fs.writeFileSync(path.join(SHOTS, name), JSON.stringify(data, null, 1) + "\n");
}

async function shot(page: Page, name: string, fullPage = true) {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.screenshot({ path: path.join(SHOTS, name), fullPage });
}

const isAnswer = (r: Response) => r.request().method() === "POST" && new URL(r.url()).pathname === "/api/analyst/evidence-answers";
const isSearch = (r: Response) => r.request().method() === "POST" && /^\/api\/analyst\/evidence-answers\/ea-[0-9a-f]{16}\/search$/.test(new URL(r.url()).pathname);

for (const selection of SELECTIONS) {
  test(`LIVE evidence answer: ${selection.label}`, async ({ page }) => {
    const urls: string[] = [];
    page.on("request", (r) => urls.push(new URL(r.url()).pathname));
    await page.goto("/change-analyst");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Change Analyst");
    await expect(page.getByTestId("ask")).toBeEnabled({ timeout: 30_000 });
    await page.getByLabel("Frage").selectOption(selection.id);

    const firstResponse = page.waitForResponse(isAnswer);
    // registered before the click: the page starts the search as soon as revision 1 arrives, and a
    // fast search can answer before the base cards are checked; read only if the search was pending
    const searched = page.waitForResponse(isSearch, { timeout: 280_000 });
    searched.catch(() => undefined);
    const started = Date.now();
    await page.getByTestId("ask").click();
    const first = (await (await firstResponse).json()) as RecordedAnswer;
    const view = page.getByTestId("evidence-answer");
    const cards = view.getByTestId("card");
    const base = expectedCards(first);
    await expect(cards).toHaveCount(base.length, { timeout: 60_000 });
    await expect(cards.nth(base.length - 1)).toBeVisible(); // never a closed one: the history stands before the check
    const baseMs = Date.now() - started;

    let answer = first;
    let revisionMs: number | null = null;
    if (first.search.state === "ausstehend") {
      const second = (await (await searched).json()) as RecordedAnswer;
      await expect(view).toHaveAttribute("data-revision", String(second.revision), { timeout: 30_000 });
      revisionMs = Date.now() - started;
      answer = second;
    }
    await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done", { timeout: 30_000 });
    console.log(`[evidence-answer LIVE] ${selection.label}: click to last base card ${baseMs} ms, to revision 2 ${revisionMs} ms`);

    expect(mismatches(await view.evaluate(readCards), expectedCards(answer))).toEqual([]);
    await expect(page.getByTestId("answer-mode")).toHaveText(String(answer.mode));
    await expect(page.getByTestId("answer-model")).toHaveText("ohne Modell");
    save(`${selection.id}.json`, {
      selection: selection.label,
      answer_id: answer.answer_id,
      revision: answer.revision,
      mode: answer.mode,
      search: answer.search.state,
      click_to_last_base_card_ms: baseMs,
      click_to_revision_2_ms: revisionMs,
    });
    await shot(page, `${selection.id}-answer.png`);

    const sources: ExpectedSource[] = expectedCards(answer).flatMap((c) => c.sources);
    const buttons = view.getByTestId("source");
    await view.evaluate(openAll);
    await expect(buttons).toHaveCount(sources.length);
    const viewer = page.getByTestId("viewer");
    for (const [i, source] of sources.entries()) {
      const asked = source.cells
        ? null
        : page.waitForRequest((req) => req.url().includes("/api/analyst/sources/" + source.sha + "/pages/" + source.page + "?"));
      await buttons.nth(i).click();
      if (asked) {
        const query = new URL((await asked).url()).searchParams;
        expect(query.getAll("find")).toEqual(source.find);
        expect(query.get("occurrence")).toBe(source.mode === "text" && source.occurrence !== null ? String(source.occurrence) : null);
      }
      await expect(viewer).toBeVisible();
      await expect(viewer.getByText("SHA-256 " + source.sha.slice(0, 16) + "…")).toBeVisible();
      await expect(viewer.getByTestId("viewer-error")).toHaveCount(0);
      if (source.cells) {
        await expect(viewer.getByTestId("cell-view")).toBeVisible({ timeout: 30_000 });
        for (const cell of source.cells.split(" ")) {
          await expect(viewer.getByTestId("cell-" + cell)).toHaveAttribute("data-marked", "true");
        }
      } else {
        await expect(viewer.getByTestId("viewer-page")).toHaveText(new RegExp("^Seite " + source.page + " von \\d+$"), { timeout: 60_000 });
        const image = viewer.getByTestId("viewer-image").locator("img");
        await expect(image).toBeVisible();
        // drawn, not only placed: the page image has loaded its pixels
        await expect.poll(() => image.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0), {
          timeout: 60_000,
        }).toBe(true);
        await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
        await expect(viewer.getByTestId("viewer-mark").first()).toBeVisible();
        await viewer.getByTestId("viewer-mark").first().scrollIntoViewIfNeeded(); // the shot shows the mark
      }
      await expect(viewer.getByTestId("viewer-error")).toHaveCount(0);
      await shot(page, `${selection.id}-source-${String(i + 1).padStart(2, "0")}.png`, false);
      await viewer.getByRole("button", { name: "Schliessen" }).click();
      await expect(viewer).toHaveCount(0);
    }

    expect(urls.filter((u) => /agent-runs|provider|ollama|anthropic|claude|openai/i.test(u))).toEqual([]);
  });
}
