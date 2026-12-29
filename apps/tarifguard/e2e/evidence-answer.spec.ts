import { readFileSync } from "node:fs";
import path from "node:path";

import { type APIRequestContext, expect, type Page, request as newRequest, test } from "@playwright/test";

import { SELECTIONS } from "../lib/evidence";
import {
  evidenceFixtures,
  expectedCards,
  type ExpectedSource,
  mismatches,
  openAll,
  readCards,
  type RecordedAnswer,
} from "../tests/evidence-expect";

/**
 * The product page of the Change Analyst answers with the evidence answer (Belegantwort), against
 * the MOCK Analyst API (tests/mock-analyst.mjs), which serves the answers recorded from the real
 * API (tests/fixtures/evidence) under mode "Mock". Checked here: all six questions with TEST
 * approvals and once with none, each card in the server's order with the sources the fixture names
 * (tests/evidence-expect.ts, from the fixture alone); every source of a pair answer opening its
 * original at the marked place; a stale comparison and a stale position; that the journey never
 * asks the agent or a provider, and that an agent route answering 503 changes nothing; that no
 * sentence a model wrote in the old agent runs is shown anywhere on the page, and that a problem of
 * the API shows only its fixed title. Each question's time from the click to its last base card is
 * logged and must stay under 2000 ms. The same journey against the real API is
 * e2e-live/evidence-answer.spec.ts.
 */
const MOCK = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}/api/v1`;
const FIXTURES = evidenceFixtures();
const LIMIT_MS = 2000;

// The statements the model wrote in the old answer path's runs (every claim of every recorded or
// hand-written agent run the mock serves). One of them is word for word a sentence of the BAG
// commentary that an approval releases; that one may stand on the page only as that quote.
const AGENT_FIXTURES = [
  "analyst-brief.json",
  "analyst-comparison.json",
  "analyst-dates.json",
  "analyst-search.json",
  "analyst-claude-cases.json",
  "analyst-gate.json",
  "analyst-demo.json",
];
function claimsOf(value: unknown, out: Set<string>): Set<string> {
  if (Array.isArray(value)) value.forEach((v) => claimsOf(v, out));
  else if (value && typeof value === "object") {
    const claims = (value as { claims?: unknown }).claims;
    if (Array.isArray(claims)) {
      for (const c of claims) if (c && typeof (c as { text?: unknown }).text === "string") out.add((c as { text: string }).text);
    }
    Object.values(value).forEach((v) => claimsOf(v, out));
  }
  return out;
}
const MODEL_SENTENCES = [
  ...AGENT_FIXTURES.reduce(
    (out, name) => claimsOf(JSON.parse(readFileSync(path.join(__dirname, "../tests/fixtures", name), "utf8")), out),
    new Set<string>(),
  ),
];

async function evidenceCase(body: Record<string, unknown>) {
  const api = await newRequest.newContext();
  const res = await api.put(MOCK + "/mock/evidence-case", { data: body });
  expect(res.status()).toBe(204);
  await api.dispose();
}

/** The mock holds a stored comparison only after an import: run one if none is stored yet. */
async function prepared(api: APIRequestContext) {
  const listed = await (await api.get(MOCK + "/comparisons")).json();
  if (Array.isArray(listed) && listed.length) return;
  expect((await api.post(MOCK + "/imports")).status()).toBe(202);
  await api.get(MOCK + "/imports/latest");
  await api.get(MOCK + "/imports/latest");
}

test.beforeAll(async () => {
  const api = await newRequest.newContext();
  await prepared(api);
  await api.dispose();
});
test.afterAll(async () => evidenceCase({ variant: null }));

/** Every request the page sends, recorded from the start of the test. */
function recorded(page: Page): string[] {
  const urls: string[] = [];
  page.on("request", (r) => urls.push(new URL(r.url()).pathname));
  return urls;
}

function noAgent(urls: string[]) {
  // /api/analyst/health is the layout's readiness and mock signal of the API (no provider in it)
  expect(urls.filter((u) => /agent-runs|provider|ollama|anthropic|claude|openai/i.test(u))).toEqual([]);
}

interface Timing {
  baseMs: number;
  revisionMs: number | null;
}

/** Asks one question; returns the time from the click to the last base card and to revision 2. */
async function ask(page: Page, id: string, recordedAnswer: RecordedAnswer[]): Promise<Timing> {
  const base = expectedCards(recordedAnswer[0]);
  await expect(page.getByTestId("ask")).toBeEnabled();
  await page.getByLabel("Frage").selectOption(id);
  const cards = page.getByTestId("evidence-answer").getByTestId("card");
  const started = Date.now();
  await page.getByTestId("ask").click();
  await expect(cards).toHaveCount(base.length);
  await expect(cards.nth(base.length - 1)).toBeVisible();
  const baseMs = Date.now() - started;
  let revisionMs: number | null = null;
  if (recordedAnswer[0].search.state === "ausstehend") {
    await expect(page.getByTestId("evidence-answer")).toHaveAttribute("data-revision", "2");
    revisionMs = Date.now() - started;
  }
  await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
  return { baseMs, revisionMs };
}

async function shownMatches(page: Page, answer: RecordedAnswer) {
  const shown = await page.getByTestId("evidence-answer").evaluate(readCards);
  expect(mismatches(shown, expectedCards(answer))).toEqual([]);
}

/** No model sentence in the page's text (details opened), in a title, label or alt text; the one
 * that is a released BAG sentence only inside a commentary quote. */
async function noModelSentence(page: Page) {
  const details = page.getByTestId("answer-details");
  if (await details.count()) {
    await details.locator("summary").click();
    await expect(details).toHaveAttribute("open", "");
  }
  const seen = await page.evaluate(() => {
    const body = document.body.cloneNode(true) as HTMLElement;
    const attributes = Array.from(document.querySelectorAll("[title],[aria-label],[alt]")).flatMap((el) =>
      ["title", "aria-label", "alt"].map((a) => el.getAttribute(a) ?? ""),
    );
    const full = document.body.innerText + "\n" + (document.body.textContent ?? "");
    body.querySelectorAll('[data-testid="commentary-text"]').forEach((q) => q.remove());
    return { full, outsideQuotes: body.textContent ?? "", attributes: attributes.join("\n") };
  });
  const quoted = MODEL_SENTENCES.filter((s) => seen.full.includes(s) && !seen.outsideQuotes.includes(s));
  for (const sentence of MODEL_SENTENCES) {
    expect(seen.outsideQuotes, sentence).not.toContain(sentence);
    expect(seen.attributes, sentence).not.toContain(sentence);
  }
  return quoted;
}

async function openPage(page: Page) {
  await page.goto("/change-analyst/alle-aenderungen");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Alle 174 Änderungen");
  await expect(page.getByLabel("Vorbereiteter Vergleich")).toBeEnabled();
}

test("the model sentences of the old agent runs are known to this test", () => {
  expect(MODEL_SENTENCES.length).toBeGreaterThan(20);
});

for (const variant of ["test", "empty"] as const) {
  for (const selection of SELECTIONS) {
    test(`${variant === "test" ? "TEST approvals" : "no approvals"}: ${selection.label}`, async ({ page }, info) => {
      await evidenceCase({ variant });
      const urls = recorded(page);
      await openPage(page);
      const fixture = FIXTURES[`${variant}-${selection.id}`];
      const timing = await ask(page, selection.id, fixture);
      console.log(`[evidence-answer] ${variant} ${selection.label}: click to last base card ${timing.baseMs} ms, to revision 2 ${timing.revisionMs} ms`);
      info.annotations.push({ type: "timing", description: `${variant} ${selection.label}: base ${timing.baseMs} ms, revision 2 ${timing.revisionMs} ms` });
      expect(timing.baseMs).toBeLessThan(LIMIT_MS);

      await shownMatches(page, fixture[fixture.length - 1]);
      await expect(page.getByTestId("answer-mode")).toHaveText("Mock");
      await expect(page.getByTestId("answer-model")).toHaveText("ohne Modell");
      await expect(page.getByTestId("detail-search-state")).toHaveText("ausgeführt");
      // the visual law: official values in navy mono; no model wrote anything, so no AI surface
      const value = page.locator('[data-kind="value"] .value-certified').first();
      await expect(value).toHaveCSS("color", "rgb(12, 74, 110)");
      await expect(value).toHaveCSS("font-family", /JetBrains Mono/);
      await expect(page.locator(".ai-content")).toHaveCount(0);
      if (variant === "empty") await expect(page.locator('[data-testid="card"][data-kind="commentary"]')).toHaveCount(0);
      await noModelSentence(page);
      noAgent(urls);
    });
  }
}

/** Opens each source of the answer on screen in the drawer and checks its marked place. */
async function everySource(page: Page, answer: RecordedAnswer) {
  const sources: ExpectedSource[] = expectedCards(answer).flatMap((c) => c.sources);
  const buttons = page.getByTestId("evidence-answer").getByTestId("source");
  await page.getByTestId("evidence-answer").evaluate(openAll);
  await expect(buttons).toHaveCount(sources.length);
  expect(sources.length).toBeGreaterThan(5);
  const viewer = page.getByTestId("viewer");
  for (const [i, source] of sources.entries()) {
    // what the drawer asks the original for: the same page with the same texts and the same printing
    // of them, so a source swapped with another of its page fails here (both open a valid mark)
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
    if (source.cells) {
      await expect(viewer.getByTestId("cell-view")).toBeVisible();
      for (const cell of source.cells.split(" ")) {
        await expect(viewer.getByTestId("cell-" + cell)).toHaveAttribute("data-marked", "true");
      }
      await expect(viewer.getByRole("link", { name: /Arbeitsmappe herunterladen/ })).toHaveAttribute("href", "/api/analyst/sources/" + source.sha);
    } else {
      await expect(viewer.getByTestId("viewer-page")).toHaveText(new RegExp("^Seite " + source.page + "( von \\d+)?$"));
      await expect(viewer.getByTestId("viewer-mark").first()).toBeVisible();
      await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
      await expect(viewer.getByRole("link", { name: /Original öffnen/ })).toHaveAttribute("href", `/api/analyst/sources/${source.sha}#page=${source.page}`);
    }
    await expect(viewer.getByTestId("viewer-error")).toHaveCount(0);
    await viewer.getByRole("button", { name: "Schliessen" }).click();
    await expect(viewer).toHaveCount(0);
  }
}

for (const id of ["pair-a", "pair-b"]) {
  test(`every source of the answer to ${id} opens its original at the marked place`, async ({ page }) => {
    await evidenceCase({ variant: "test" });
    const urls = recorded(page);
    await openPage(page);
    const fixture = FIXTURES["test-" + id];
    await ask(page, id, fixture);
    await everySource(page, fixture[1]);
    noAgent(urls);
  });
}

test("a stale comparison: only its notice, and no search", async ({ page }) => {
  await evidenceCase({ variant: "stale-comparison" });
  const urls = recorded(page);
  await openPage(page);
  const fixture = FIXTURES["stale-comparison"];
  await ask(page, "pair-a", fixture);
  await shownMatches(page, fixture[0]);
  const cards = page.getByTestId("evidence-answer").getByTestId("card");
  await expect(cards).toHaveCount(1);
  await expect(cards.first()).toHaveAttribute("data-code", "comparison_stale");
  await expect(page.getByTestId("block")).toHaveCount(0);
  await expect(page.getByTestId("detail-search-state")).toHaveText("nicht ermittelt");
  expect(urls.filter((u) => u.endsWith("/search"))).toEqual([]);
  noAgent(urls);
});

test("a stale position: the other position stays, the pair is withheld", async ({ page }) => {
  await evidenceCase({ variant: "stale-position" });
  const urls = recorded(page);
  await openPage(page);
  const fixture = FIXTURES["stale-position"];
  await ask(page, "pair-a", fixture);
  await shownMatches(page, fixture[1]);
  const stale = page.locator('[data-testid="block"][data-block="1368.00"]').getByTestId("card");
  await expect(stale).toHaveCount(1);
  await expect(stale.first()).toHaveAttribute("data-code", "position_stale");
  await expect(page.locator('[data-testid="overview"] [data-kind="value"][data-position="4700.00"]')).toHaveCount(1);
  const pair = page.locator('[data-testid="block"][data-block="pair"]').getByTestId("card");
  await expect(pair).toHaveCount(1);
  await expect(pair.first()).toHaveAttribute("data-code", "pair_withheld");
  await expect(page.getByTestId("detail-run")).toHaveCount(1);
  await expect(page.getByTestId("detail-run").first()).toHaveAttribute("data-position", "4700.00");
  noAgent(urls);
});

test("a missing position: the other position stays, the pair names the missing brief", async ({ page }) => {
  await evidenceCase({ variant: "missing-position" });
  const urls = recorded(page);
  await openPage(page);
  const fixture = FIXTURES["missing-position"];
  await ask(page, "pair-a", fixture);
  await shownMatches(page, fixture[1]);
  const missing = page.locator('[data-testid="block"][data-block="1368.00"]').getByTestId("card");
  await expect(missing).toHaveCount(1);
  await expect(missing.first()).toHaveAttribute("data-code", "position_missing");
  await expect(page.locator('[data-testid="overview"] [data-kind="value"][data-position="4700.00"]')).toHaveCount(1);
  const pair = page.locator('[data-testid="block"][data-block="pair"]').getByTestId("card");
  await expect(pair).toHaveCount(1);
  // the same true reason as the position block: missing, never "veraltet"
  await expect(pair.first()).toHaveAttribute("data-code", "pair_missing");
  await expect(pair.first()).toContainText("eine Position fehlt im Vergleich");
  await expect(page.getByTestId("evidence-answer")).not.toContainText("veraltet");
  noAgent(urls);
});

test("the agent route answering 503 changes nothing", async ({ page }) => {
  await evidenceCase({ variant: "test", agent_runs: 503 });
  const urls = recorded(page);
  await openPage(page);
  const fixture = FIXTURES["test-pair-a"];
  await ask(page, "pair-a", fixture);
  await shownMatches(page, fixture[1]);
  await expect(page.getByTestId("answer-failure")).toHaveCount(0);
  await expect(page.getByTestId("search-failure")).toHaveCount(0);
  noAgent(urls);
});

test("no model sentence of the old runs: a quote of the commentary stays a quote", async ({ page }) => {
  await evidenceCase({ variant: "test" });
  await openPage(page);
  await ask(page, "pair-a", FIXTURES["test-pair-a"]);
  // the one claim that is a released BAG sentence word for word stands only in its quote
  expect(await noModelSentence(page)).toEqual(["Diese Änderung tritt per 1. Juli 2026 in Kraft."]);
});

for (const on of ["answer", "search"] as const) {
  test(`a problem of the API's ${on} with a false sentence shows only the fixed title`, async ({ page }) => {
    const sentence = MODEL_SENTENCES.find((s) => s.includes("4700.00")) ?? MODEL_SENTENCES[0];
    await evidenceCase({ variant: "test", fail: { on, status: 503, title: sentence, detail: sentence } });
    const urls = recorded(page);
    await openPage(page);
    await expect(page.getByTestId("ask")).toBeEnabled();
    await page.getByLabel("Frage").selectOption("4700.00");
    await page.getByTestId("ask").click();
    if (on === "answer") {
      await expect(page.getByTestId("answer-failure")).toHaveText("Analyst-Dienst nicht bereit");
      await expect(page.getByTestId("evidence-answer")).toHaveCount(0);
    } else {
      await expect(page.getByTestId("search-failure")).toHaveText("Suche: Analyst-Dienst nicht bereit");
      await expect(page.getByTestId("evidence-answer")).toHaveAttribute("data-revision", "1");
    }
    await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
    const text = await page.evaluate(() => document.body.innerText + (document.body.textContent ?? ""));
    expect(text).not.toContain(sentence);
    await noModelSentence(page);
    noAgent(urls);
  });
}

test("the closed parts open by mouse and by keyboard, and the line of the history says what it holds while closed", async ({ page }) => {
  await evidenceCase({ variant: "test" });
  await openPage(page);
  await ask(page, "1368.00", FIXTURES["test-1368.00"]);
  const view = page.getByTestId("evidence-answer");
  const history = view.getByTestId("history");
  const line = history.locator("summary").first();
  await expect(line).toContainText("Vorgeschichte laut Kommentar, kein aktueller Entscheid (1 Satz)");
  await expect(history.getByTestId("history-note")).toHaveText("Eingeklappt. Auch Vorbehalte des BAG können hier stehen.");
  await expect(history.getByTestId("history-note")).toBeVisible();
  // the version codes of the value stand under its «Belege», one click away
  await expect(view.getByTestId("overview").getByTestId("frozen-record")).toHaveCount(2);
  await expect(view.getByTestId("overview").getByTestId("frozen-record").first()).toBeHidden();
  const value = view.locator('[data-kind="value"]');
  await value.getByTestId("overview-sources").locator("summary").click();
  await expect(value.getByTestId("frozen-record").first()).toBeVisible();
  await value.getByTestId("overview-sources").locator("summary").click();
  for (const [part, inside] of [
    [history, history.getByTestId("commentary-text")],
    [view.getByTestId("proof").first(), view.getByTestId("proof").first().getByTestId("commentary-found")],
    [view.getByTestId("overview-sources").first(), view.getByTestId("overview-sources").first().getByTestId("source").first()],
  ] as const) {
    const opener = part.locator("summary").first();
    await expect(inside).toBeHidden();
    await opener.click();
    await expect(inside).toBeVisible();
    await opener.click();
    await expect(inside).toBeHidden();
    await opener.focus();
    await page.keyboard.press("Enter");
    await expect(inside).toBeVisible();
    await page.keyboard.press("Space");
    await expect(inside).toBeHidden();
  }
  await line.click();
  await expect(history.getByTestId("history-note").getByText("Eingeklappt.")).toBeHidden(); // open, it no longer says so
});

test("a new question discards the answer, closes the drawer and drops the late search", async ({ page }) => {
  await evidenceCase({ variant: "test", search_delay_ms: 1500 });
  await openPage(page);
  await expect(page.getByTestId("ask")).toBeEnabled();
  await page.getByLabel("Frage").selectOption("pair-b");
  await page.getByTestId("ask").click();
  const answer = page.getByTestId("evidence-answer");
  await expect(answer).toHaveAttribute("data-revision", "1");
  const first = await answer.getAttribute("data-answer-id");
  await answer.evaluate(openAll); // the first originals stand closed under the first value
  await answer.getByTestId("source").first().click();
  await expect(page.getByTestId("viewer")).toBeVisible();
  await page.getByTestId("viewer").getByRole("button", { name: "Schliessen" }).click();
  await answer.getByTestId("source").first().click();
  await expect(page.getByTestId("viewer")).toBeVisible();

  // the drawer covers the page; a new question comes from the form below it once it is closed by
  // the question itself: the form is submitted by keyboard
  await page.getByLabel("Frage").selectOption("1745.00", { force: true });
  await page.getByTestId("question-form").evaluate((form: HTMLFormElement) => form.requestSubmit());
  await expect(page.getByTestId("viewer")).toHaveCount(0);
  await expect(answer).toHaveAttribute("data-revision", "1");
  const second = await answer.getAttribute("data-answer-id");
  expect(second).not.toBe(first);
  await expect(page.getByTestId("answer-positions")).toHaveText("Position 1745.00");
  await expect(answer).toHaveAttribute("data-revision", "2", { timeout: 5_000 });
  await expect(answer).toHaveAttribute("data-answer-id", second as string);
  await expect(page.getByTestId("answer-positions")).toHaveText("Position 1745.00");
  await shownMatches(page, FIXTURES["test-1745.00"][1]);
});
