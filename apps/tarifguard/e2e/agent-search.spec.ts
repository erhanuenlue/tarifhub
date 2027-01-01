import { readFileSync } from "node:fs";
import path from "node:path";

import { type APIRequestContext, expect, type Page, request as newRequest, test } from "@playwright/test";

/**
 * The search way "Agent" of the product page and the marked comparison page, against the MOCK
 * Analyst API (tests/mock-analyst.mjs), which stands in for the API and a scripted model provider at
 * once. Checked here: the simple search stays the default and asks no agent; with "Agent" the page
 * shows the search facts and the cost fields, and each step's cost is its tokens at the prices of
 * tools/commentary_rag/pricing.json; a response that carries a model's false sentence is refused and
 * the sentence is nowhere on the page; a run without a provider leaves the cards as they are; the
 * product page links the comparison page, whose runs are labelled LIVE or GESPEICHERT with route,
 * model, date and run ID on the labelled AI surface, and whose panel "Warum die Belegantwort" gives
 * the numbers of its two source files (read here from those files, independently of the console).
 */
const MOCK = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}/api/v1`;
const ROOT = path.join(__dirname, "../../..");
const FALSE = "Die Position 1368.00 kostet ab sofort 99.9 TP und gilt rückwirkend ab 1. Januar 2020.";
const PRICES = JSON.parse(readFileSync(path.join(ROOT, "tools/commentary_rag/pricing.json"), "utf8"));

async function evidenceCase(body: Record<string, unknown>) {
  const api = await newRequest.newContext();
  const res = await api.put(MOCK + "/mock/evidence-case", { data: body });
  expect(res.status()).toBe(204);
  await api.dispose();
}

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
test.afterEach(async () => evidenceCase({ variant: null }));

function recorded(page: Page): string[] {
  const urls: string[] = [];
  page.on("request", (r) => urls.push(new URL(r.url()).pathname));
  return urls;
}

async function ask(page: Page, selection: string, way: "einfach" | "agent") {
  await page.goto("/change-analyst/alle-aenderungen");
  await expect(page.getByTestId("ask")).toBeEnabled();
  await page.getByLabel("Frage").selectOption(selection);
  await page.getByTestId("way-" + way).check();
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done", { timeout: 15_000 });
}

/** The page's text with every details element open, and its titles, labels and alt texts. */
async function everything(page: Page): Promise<string> {
  return page.evaluate(() => {
    document.querySelectorAll("details").forEach((d) => d.setAttribute("open", ""));
    const attributes = Array.from(document.querySelectorAll("[title],[aria-label],[alt]")).flatMap((el) =>
      ["title", "aria-label", "alt"].map((a) => el.getAttribute(a) ?? ""),
    );
    return [document.body.innerText, ...attributes].join("\n");
  });
}

test("the simple search is the default and asks no agent", async ({ page }) => {
  const urls = recorded(page);
  await page.goto("/change-analyst/alle-aenderungen");
  await expect(page.getByTestId("way-einfach")).toBeChecked();
  await expect(page.getByTestId("way-agent")).not.toBeChecked();
  await expect(page.getByTestId("search-way")).toContainText(
    "Agent: ein Sprachmodell entscheidet, ob und mit welchen Suchwörtern im Kommentar nachgesucht wird; die Belegantwort bleibt dieselbe.",
  );
  await page.getByLabel("Frage").selectOption("pair-a");
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("evidence-answer")).toHaveAttribute("data-revision", "2");
  await expect(page.getByTestId("agent-facts")).toHaveCount(0);
  expect(urls.filter((u) => /\/agent$|agent-runs/.test(u))).toEqual([]);
  expect(urls.filter((u) => /\/search$/.test(u))).toHaveLength(1);
});

test("the agent's search facts and cost fields, each cost its tokens at the route's prices", async ({ page }) => {
  const urls = recorded(page);
  await ask(page, "pair-a", "agent");
  await expect(page.getByTestId("evidence-answer")).toHaveAttribute("data-revision", "2");
  const facts = page.getByTestId("agent-facts");
  await expect(facts).toBeVisible();
  // on the labelled AI surface, whose label the browser renders
  const labelled = await facts.evaluate((el) => {
    const surface = el.closest(".ai-content");
    return !!surface && getComputedStyle(surface, "::before").content.includes("AI-generated");
  });
  expect(labelled).toBe(true);
  // scripted test data: that stands in sight above the first value, and nowhere that a model works here
  const note = facts.getByTestId("mock-values");
  await expect(note).toBeVisible();
  await expect(note).toHaveText("MOCK (Testdaten). Kein LLM-Aufruf, verrechnet wurde nichts. Zeit, Tokens und Kosten sind Beispielwerte.");
  const [noteBox, routeBox] = [await note.boundingBox(), await facts.getByTestId("agent-route").boundingBox()];
  expect(noteBox!.y + noteBox!.height).toBeLessThanOrEqual(routeBox!.y);
  await expect(facts).not.toContainText("Hier arbeitet");
  await expect(page.getByTestId("model-part")).toHaveText(
    "Danach folgt ein Suchentscheid aus Testdaten, kein LLM wird gefragt. Diese Antwort bleibt gleich. Zum Suchentscheid",
  );
  await expect(facts.getByTestId("agent-route")).toHaveText("Claude API");
  await expect(facts.getByTestId("agent-model")).toHaveText("claude-opus-5-5");
  await expect(facts.getByTestId("agent-searched-again")).toHaveText("ja, 2 Nachsuchen ausgeführt");
  await expect(facts.getByTestId("agent-requests")).toHaveText("2 von 2 erlaubten Suchaufträgen");
  await expect(facts.getByTestId("agent-not-evaluated")).toHaveText(
    "Im Test vom 21. Dezember 2026 mit sechs Fragen und fester Reihenfolge fand der Agent mit Claude in 9 von 18 Läufen und mit dem damaligen lokalen Modell Qwen3-4B in 0 von 18 Läufen für mehr Sätze alle Belege. Das neue lokale Modell Qwen3.5-9B erreichte das am 24. Dezember 2026 in 6 von 18 Läufen, mit denselben Fragen und mehr freigegebenen Sätzen. Die Belegantwort blieb in allen Läufen gleich.",
  );
  await expect(facts.getByTestId("agent-outcome")).toHaveText("Alle erlaubten Suchaufträge gebraucht");
  const searches = facts.getByTestId("agent-search");
  await expect(searches).toHaveCount(3);
  await expect(searches.nth(0)).toHaveAttribute("data-by", "Einfache Suche");
  await expect(searches.nth(1)).toHaveAttribute("data-by", "Modell");
  for (let n = 0; n < 3; n++) {
    const ranks = await searches.nth(n).getByTestId("agent-rank").allTextContents();
    expect(ranks.length).toBeGreaterThan(0);
    expect(ranks.length).toBeLessThanOrEqual(10);
    for (const r of ranks) expect(r).toMatch(/^\d+\. \d{4}-\d{2}-\d{2}\/p\d+\/s[0-9A-Za-z.-]+\/(fn)?\d+$/);
  }
  // the simple search's ranks are those of the answer's own details
  const details = page.getByTestId("answer-details");
  await details.locator("summary").click();
  expect(await searches.nth(0).getByTestId("agent-rank").allTextContents()).toEqual(
    await details.getByTestId("detail-rank").allTextContents(),
  );
  // each shown sentence is reported per search with a value of the closed list
  for (const found of await facts.getByTestId("agent-added").evaluateAll((els) => els.map((e) => e.getAttribute("data-found")))) {
    expect(["alle Teile", "einzelne Teile", "kein Teil", "nicht ermittelt"]).toContain(found);
  }
  // cost: the tokens of each step at the input and output prices of pricing.json
  const steps = facts.getByTestId("agent-step");
  await expect(steps).toHaveCount(2);
  let total = 0;
  for (let n = 0; n < 2; n++) {
    const input = Number(await steps.nth(n).getByTestId("step-input").textContent());
    const output = Number(await steps.nth(n).getByTestId("step-output").textContent());
    const cost = (input * PRICES.input + output * PRICES.output) / 1e6;
    total += cost;
    const shown = Number((await steps.nth(n).getByTestId("step-cost").textContent())?.replace(/^USD /, ""));
    expect(shown).toBeCloseTo(cost, 9);
    await expect(steps.nth(n).getByTestId("step-model")).toHaveText("claude-opus-5-5");
    await expect(steps.nth(n).getByTestId("step-latency")).toHaveText(/^\d+\.\d s$/);
  }
  const shownTotal = Number((await facts.getByTestId("agent-cost").textContent())?.replace(/^USD /, ""));
  expect(shownTotal).toBeCloseTo(total, 9);
  expect(urls.filter((u) => /\/agent$/.test(u))).toHaveLength(1);
  expect(urls.filter((u) => /\/search$|agent-runs/.test(u))).toEqual([]);
});

test("a response with a model's false sentence is refused, and the sentence is nowhere", async ({ page }) => {
  await evidenceCase({ variant: "test", agent: "injected" });
  await ask(page, "pair-a", "agent");
  await expect(page.getByTestId("search-failure")).toHaveText(/^Suche: Suchentscheid nicht lesbar/);
  await expect(page.getByTestId("agent-facts")).toHaveCount(0);
  await expect(page.getByTestId("evidence-answer")).toHaveAttribute("data-revision", "1");
  const seen = await everything(page);
  expect(seen).not.toContain(FALSE);
  expect(seen).not.toContain("99.9");
  expect(seen).not.toContain("rückwirkend");
});

test("without a provider the cards stand and the agent says so", async ({ page }) => {
  await evidenceCase({ variant: "test", agent: "not_configured" });
  await ask(page, "1368.00", "agent");
  const facts = page.getByTestId("agent-facts");
  await expect(facts.getByTestId("agent-outcome")).toHaveText(
    "Modell nicht eingerichtet oder nicht freigegeben (technischer Fehler, kein Ergebnis)",
  );
  await expect(facts.getByTestId("agent-no-steps")).toHaveText("Kein Modellaufruf");
  await expect(facts.getByTestId("agent-cost")).toHaveText("USD 0.00");
  await expect(page.getByTestId("evidence-answer").getByTestId("card").first()).toBeVisible();
});

/** Holds the request of one step until the test lets it go. */
async function held(page: Page, step: "agent" | "order", status?: number): Promise<() => void> {
  let go = () => undefined as void;
  const gate = new Promise<void>((resolve) => (go = resolve));
  await page.route(new RegExp(`/evidence-answers/[^/]+/${step}$`), async (route) => {
    await gate;
    await (status ? route.fulfill({ status, body: "{}" }) : route.continue());
  });
  return go;
}

for (const width of [1280, 320]) {
  for (const [name, step, status, up] of [
    ["the decision", "agent"], ["a failed search", "agent", 503], ["the order", "order"],
    // someone who scrolled back up past the start of the answer: the window no longer holds it in place
    ["the decision", "agent", undefined, 200], ["the order", "order", undefined, 200], ["a failed order", "order", 503, 200],
  ] as const) {
    test(`the answer stays where it is read when ${name} arrives, at ${width} px${up ? ", scrolled up" : ""}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 720 });
      const go = await held(page, step, status);
      await page.goto("/change-analyst/alle-aenderungen");
      await expect(page.getByTestId("picker-list")).toBeVisible();
      await page.getByLabel("Frage").selectOption("pair-a");
      await page.getByTestId("way-" + (step === "agent" ? "agent" : "einfach")).check();
      await page.getByTestId("order-" + (step === "order" ? "modell" : "fest")).check();
      await page.getByTestId("ask").click();
      const answer = page.getByTestId("evidence-answer");
      await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", step === "agent" ? "searching" : "ordering");
      await expect(page.getByTestId("reading-notes-phase")).toHaveAttribute("data-phase", "done");
      if (up) await page.evaluate((by) => window.scrollBy(0, -by), up);
      const top = () => answer.evaluate((e) => Math.round(e.getBoundingClientRect().top));
      const before = await top();
      expect(before).toBeGreaterThan(0); // the page went to it
      expect(before).toBeLessThan(720);
      go();
      await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
      await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
      expect(Math.abs((await top()) - before)).toBeLessThanOrEqual(1);
    });
  }
}

/** The answer as soon as it stands, while the list of the changed positions and the general change above it are still held back: as for
 * the first question after a start of the API, which then reads the BAG's files. */
for (const width of [1280, 320]) {
  for (const [name, up, linked] of [["after the jump", 0, false], ["scrolled up", 200, false], ["asked by a link of the main page", 0, true]] as const) {
    test(`the answer stays where it is read when the list above it arrives late, ${name}, at ${width} px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 720 });
      const go: Record<string, () => void> = {};
      for (const step of ["questions", "list-check"]) {
        const gate = new Promise<void>((resolve) => (go[step] = resolve));
        await page.route(new RegExp(`/comparisons/[0-9a-f]+/${step}`), async (route) => {
          await gate;
          await route.continue();
        });
      }
      await page.goto("/change-analyst/alle-aenderungen" + (linked ? "?frage=pair-a" : ""));
      if (!linked) await page.getByTestId("ask").click();
      await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
      await expect(page.getByTestId("reading-notes-phase")).toHaveAttribute("data-phase", "done");
      await expect(page.getByTestId("picker-loading")).toBeAttached();
      if (up) await page.evaluate((by) => window.scrollBy(0, -by), up);
      const top = () => page.getByTestId("evidence-answer").evaluate((e) => Math.round(e.getBoundingClientRect().top));
      const settled = () => page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
      await settled();
      const before = await top();
      expect(before).toBeGreaterThan(0);
      expect(before).toBeLessThan(720);
      go["questions"]();
      await expect(page.getByTestId("picker-list")).toBeAttached();
      await settled();
      expect(Math.abs((await top()) - before), "the list").toBeLessThanOrEqual(1);
      go["list-check"]();
      await expect(page.getByTestId("list-check-phase")).toHaveAttribute("data-phase", "done");
      await expect(page.getByTestId("general-change")).toBeAttached();
      await settled();
      expect(Math.abs((await top()) - before), "the general change").toBeLessThanOrEqual(1);
    });
  }
}

for (const height of [720, 1600]) {
  test(`neither the list nor the answer moves when the general change arrives between them, in a window ${height} px high`, async ({ page }) => {
    let go = () => undefined as void;
    const gate = new Promise<void>((resolve) => (go = resolve));
    await page.route(/\/comparisons\/[0-9a-f]+\/list-check/, async (route) => {
      await gate;
      await route.continue();
    });
    await page.setViewportSize({ width: 1280, height });
    await page.goto("/change-analyst/alle-aenderungen");
    await expect(page.getByTestId("picker-list")).toBeVisible();
    await page.getByTestId("ask").click();
    await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
    await expect(page.getByTestId("reading-notes-phase")).toHaveAttribute("data-phase", "done");
    await page.getByTestId("picker").evaluate((e) => window.scrollBy(0, e.getBoundingClientRect().top + 20)); // its first line is out of the window
    const tops = () =>
      page.evaluate(() => ["picker-list", "evidence-answer"].map((id) => Math.round(document.querySelector(`[data-testid="${id}"]`)!.getBoundingClientRect().top)));
    const before = await tops();
    expect(before[1] < height / 2, "the answer starts in the upper half of a tall window alone").toBe(height === 1600);
    go();
    await expect(page.getByTestId("general-change")).toBeAttached();
    await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
    expect(await tops()).toEqual(before);
  });
}

test("someone still at the form keeps it in view when the list arrives", async ({ page }) => {
  let go = () => undefined as void;
  const gate = new Promise<void>((resolve) => (go = resolve));
  await page.route(/\/comparisons\/[0-9a-f]+\/questions/, async (route) => {
    await gate;
    await route.continue();
  });
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.goto("/change-analyst/alle-aenderungen");
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
  await page.evaluate(() => window.scrollTo(0, 0));
  go();
  await expect(page.getByTestId("picker-list")).toBeVisible();
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
});

/* ---------------------------------------------------------------------------------------------
 * The order of the answer's sentences
 * ------------------------------------------------------------------------------------------- */

test("the fixed order is the default, says so and asks no model", async ({ page }) => {
  const urls = recorded(page);
  await ask(page, "pair-a", "einfach");
  await expect(page.getByTestId("order-fest")).toBeChecked();
  await expect(page.getByTestId("order-origin")).toHaveText("Feste Reihenfolge (Code)");
  await expect(page.getByTestId("order-facts")).toHaveCount(0);
  expect(urls.filter((u) => /\/order$/.test(u))).toEqual([]);
});

test("asked to order, the page shows the order's origin and facts on the labelled surface", async ({ page }) => {
  const urls = recorded(page);
  await page.goto("/change-analyst/alle-aenderungen");
  await expect(page.getByTestId("ask")).toBeEnabled();
  await page.getByLabel("Frage").selectOption("pair-a");
  await page.getByTestId("order-modell").check();
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("evidence-answer")).toHaveAttribute("data-revision", "3", { timeout: 15_000 });
  await expect(page.getByTestId("answer-phase")).toHaveAttribute("data-phase", "done");
  const facts = page.getByTestId("order-facts");
  await expect(facts).toHaveAttribute("data-status", "nothing_to_order");
  // the line above the answer leads to the facts below it
  await expect(page.getByTestId("order-line")).toHaveText("Feste Reihenfolge (Code) · Einzelheiten");
  await page.getByTestId("order-line").getByRole("link").click();
  await expect(facts).toBeInViewport();
  await expect(facts.getByTestId("order-origin")).toHaveText("Feste Reihenfolge (Code)");
  await expect(facts.getByTestId("order-status")).toHaveText("Nichts zu ordnen: feste Reihenfolge");
  await expect(facts.getByTestId("order-evaluation")).toHaveText(
    "Am 26. Dezember 2026 vom Autor verglichen, ohne Angabe der Herkunft: In 2 von 3 Vergleichen war die Reihenfolge des Modells besser lesbar, in 1 die feste, in 0 gab es keinen Unterschied. Wenige Fälle, ein Bewerter. Die feste Reihenfolge bleibt die Vorgabe. Der Inhalt bleibt gleich.",
  );
  const labelled = await facts.evaluate((el) => {
    const surface = el.closest(".ai-content");
    return !!surface && getComputedStyle(surface, "::before").content.includes("AI-generated");
  });
  expect(labelled).toBe(true);
  expect(urls.filter((u) => /\/order$/.test(u))).toHaveLength(1);
});

test("an order that changes a sentence is refused, and the sentence is nowhere", async ({ page }) => {
  await evidenceCase({ variant: "test", order: "tampered" });
  await page.goto("/change-analyst/alle-aenderungen");
  await expect(page.getByTestId("ask")).toBeEnabled();
  await page.getByLabel("Frage").selectOption("pair-a");
  await page.getByTestId("order-modell").check();
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("order-failure")).toHaveText(/^Reihenfolge: /, { timeout: 15_000 });
  await expect(page.getByTestId("evidence-answer")).toHaveAttribute("data-revision", "2");
  await expect(page.getByTestId("order-facts")).toHaveCount(0);
  await expect(page.getByTestId("order-origin")).toHaveText("Feste Reihenfolge (Code)");
  const seen = await everything(page);
  expect(seen).not.toContain(FALSE);
  expect(seen).not.toContain("99.9");
  expect(seen).not.toContain("rückwirkend");
});

/* ---------------------------------------------------------------------------------------------
 * The comparison page
 * ------------------------------------------------------------------------------------------- */

/** The panel's numbers, read from the two source files with this test's own reading. */
function sourceNumbers() {
  const z4 = readFileSync(path.join(ROOT, "docs/evidence/2026-12-11-z4-primary-run.md"), "utf8");
  const sheet = readFileSync(path.join(ROOT, "docs/evidence/2026-12-18-pair-b/label-sheet-erhan.md"), "utf8");
  const count = (re: RegExp) => (sheet.match(re) ?? []).length;
  const kappa = Object.fromEntries(
    [...z4.matchAll(/^\| (astra|carbon|jev|luna) \| (?:reasoning|typed) \| [\d.]+ \| ([\d.]+) \|/gm)].map((m) => [m[1], m[2]]),
  );
  const control = Object.fromEntries(
    [...z4.matchAll(/^\| (astra|carbon|jev|luna) \|.*\| [\d.]+ \((\d+)\/(\d+)\) \| [\d.]+ \((\d+)\/(\d+)\) \|$/gm)].map((m) => [
      m[1],
      { ja: `${m[2]} von ${m[3]}`, partly: `${m[4]} von ${m[5]}` },
    ]),
  );
  const meets = Object.fromEntries(
    [...z4.matchAll(/^\| (astra|carbon|jev|luna) \| [\d.]+ \| [\d.]+ \| [\d.]+ \| ([^|]+) \| ([^|]+) \|$/gm)].map((m) => [
      m[1],
      m[2].trim() === "**yes**" && m[3].trim() === "**yes**" ? "ja" : "nein",
    ]),
  );
  const e1 = z4.match(/\| Human reference E1 \| (\d+) answers.*?(\d+) `ja`, (\d+) `teilweise`, (\d+) `nein`/);
  return {
    released: count(/^## Z\d+$/gm),
    selections: new Set([...sheet.matchAll(/^Positionen: (.+)$/gm)].map((m) => m[1])).size,
    belegt: count(/\[x\] belegt/g),
    teilweise: count(/\[x\] teilweise/g),
    nichtBelegt: count(/\[x\] nicht belegt/g),
    kappa,
    control,
    meets,
    e1: e1 ? { answers: e1[1], ja: e1[2], teilweise: e1[3], nein: e1[4] } : null,
  };
}

test("the product page links the marked comparison page, and its panel gives the source files' numbers", async ({ page }) => {
  await page.goto("/change-analyst/alle-aenderungen");
  await page.getByTestId("comparison-link").getByRole("link", { name: "Modell schreibt (Vergleichsweg)" }).click();
  await expect(page).toHaveURL(/\/change-analyst\/vergleichsarm$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Modell schreibt (Vergleichsweg)");
  await expect(page.getByTestId("comparison-notice")).toContainText("KI-Text, gekennzeichnet");

  const source = sourceNumbers();
  // the sheet of the pair B ticket: 71 released statements of six selections, pair B is one of them
  expect([source.released, source.selections]).toEqual([71, 6]);
  expect(Object.keys(source.kappa)).toEqual(["astra", "carbon", "jev", "luna"]);
  const panel = page.getByTestId("why-panel");
  await expect(panel.getByRole("heading", { level: 2 })).toHaveText("Warum die Belegantwort");
  await expect(panel.getByTestId("why-pair-b").getByRole("heading")).toHaveText(
    "Modell schreibt: das Urteil des Autors über die freigegebenen Aussagen",
  );
  await expect(panel.getByTestId("why-pair-b-scope")).toHaveText(
    `${source.released} Aussagen aus sechs Auswahlen von Positionen, beurteilt am 19. Dezember 2026.`,
  );
  await expect(panel).not.toContainText("Paar B");
  await expect(panel.getByTestId("why-pair-b-line")).toHaveText(
    `Von ${source.released} freigegebenen Aussagen waren ${source.teilweise + source.nichtBelegt} nicht voll belegt ` +
      `(${source.teilweise} teilweise, ${source.nichtBelegt} nicht belegt; ${source.belegt} belegt).`,
  );
  expect(source.e1).not.toBeNull();
  await expect(panel.getByTestId("why-z4-answers")).toHaveText(source.e1!.answers);
  await expect(panel.getByTestId("why-z4-reference")).toHaveText(`${source.e1!.ja} ja, ${source.e1!.teilweise} teilweise, ${source.e1!.nein} nein`);
  // the panel numbers the judges in the file's order and names none of them (#184)
  for (const [n, judge] of Object.keys(source.kappa).entries()) {
    const row = panel.locator(`[data-testid="why-judge"][data-judge="${n + 1}"]`);
    await expect(row.getByTestId("why-kappa")).toHaveText(source.kappa[judge]);
    await expect(row.getByTestId("why-control-ja")).toHaveText(source.control[judge].ja);
    await expect(row.getByTestId("why-control-partly")).toHaveText(source.control[judge].partly);
    await expect(row.getByTestId("why-meets")).toHaveText(source.meets[judge]);
  }
  await expect(panel).not.toContainText("Durchlassquote:");
  expect(await page.content()).not.toMatch(/\b(luna|astra|jev|carbon)\b/i);
  const first = Object.keys(source.meets).filter((j) => source.meets[j] === "ja").map((j) => Object.keys(source.kappa).indexOf(j) + 1);
  await expect(panel.getByTestId("why-qualified")).toHaveText(
    `Nur Prüfmodell ${first[0]} erfüllt die Schwellen; die anderen 3 Prüfmodelle verfehlen sie.`,
  );
  expect(first).toHaveLength(1);
});

async function openRun(page: Page, position: string) {
  await page.goto("/change-analyst/vergleichsarm");
  const comparison = page.getByTestId("comparison");
  await expect(comparison).toBeVisible({ timeout: 15_000 });
  await comparison.getByLabel("Position suchen").fill(position);
  await comparison.getByTestId("row-" + position).click();
  await page.getByTestId("agent-start").click();
  const run = page.getByTestId("agent-run");
  await expect(run).toBeVisible();
  return run;
}

// The mock's runs of 4700.00 and 1368.00 are hand-written: they say MOCK, never GESPEICHERT.
for (const [position, origin, shown, live] of [
  ["6107.35", "GESPEICHERT", "GESPEICHERT", false],
  ["4700.00", "MOCK", "MOCK (Testdaten)", false],
  ["1368.00", "MOCK", "MOCK (Testdaten)", false],
  ["6107.35", "LIVE", "LIVE", true],
] as const) {
  test(`a run of the comparison page for ${position} is labelled ${origin} with route, model, date and run ID`, async ({ page }) => {
    await evidenceCase({ variant: "test", live_runs: live });
    const run = await openRun(page, position);
    const label = run.getByTestId("run-label");
    await expect(label).toHaveAttribute("data-origin", origin);
    await expect(label.getByTestId("run-origin")).toHaveText(shown);
    await expect(label.getByTestId("run-route")).toHaveText(/^(Claude API|lokales Modell)$/);
    await expect(label.getByTestId("run-model")).toHaveText(await run.getByTestId("agent-provider").evaluate((el) => el.textContent!.replace(/^[^:]+: /, "")));
    await expect(label.getByTestId("run-date")).toHaveText(/^\d{1,2}\. [A-Za-zä]+ \d{4}$/);
    await expect(label.getByTestId("run-label-id")).toHaveText((await run.getByTestId("agent-run-id").textContent())!.replace(/^Lauf /, ""));
    const labelled = await label.evaluate((el) => {
      const surface = el.closest(".ai-content");
      return !!surface && getComputedStyle(surface, "::before").content.includes("AI-generated");
    });
    expect(labelled).toBe(true);
  });
}
