// Drives the product page of a running console once and saves what a reader sees.
// usage: node product-page.cjs <console base url> <out dir> <selection> <way einfach|agent> <order fest|modell> <tag>
// Writes <out>/<tag>.png (full page, every details element open), <tag>.json (the page's state:
// revision, phase, search and order facts as the page shows them, the evidence answer's own
// JSON as the API served it, and the opened sources), and prints one summary line.
// Run by run-cell.py.
const path = require("node:path");
const fs = require("node:fs");
const { chromium } = require(path.join(process.env.CONSOLE_DIR, "node_modules/@playwright/test"));

const [base, out, selection, way, order, tag] = process.argv.slice(2);

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const served = {};
  page.on("response", async (r) => {
    const u = new URL(r.url());
    if (!/\/api\/analyst\/evidence-answers/.test(u.pathname) || r.request().method() !== "POST") return;
    try {
      served[u.pathname.replace(/^.*evidence-answers\/?/, "") || "answer"] = { status: r.status(), body: await r.json() };
    } catch {
      served[u.pathname] = { status: r.status(), body: null };
    }
  });
  const started = Date.now();
  await page.goto(base + "/change-analyst");
  await page.getByTestId("ask").waitFor({ state: "visible" });
  await page.waitForFunction(() => !document.querySelector('[data-testid="ask"]')?.hasAttribute("disabled"), null, { timeout: 60_000 });
  await page.getByLabel("Frage").selectOption(selection);
  await page.getByTestId("way-" + way).check();
  await page.getByTestId("order-" + order).check();
  await page.getByTestId("ask").click();
  await page.waitForFunction(
    () => ["done", "failed"].includes(document.querySelector('[data-testid="answer-phase"]')?.getAttribute("data-phase") ?? ""),
    null,
    { timeout: 1_500_000, polling: 1000 },
  );
  const elapsed = Date.now() - started;
  await page.evaluate(() => document.querySelectorAll("details").forEach((d) => d.setAttribute("open", "")));
  const state = await page.evaluate(() => {
    const q = (id) => document.querySelector(`[data-testid="${id}"]`);
    const all = (id) => Array.from(document.querySelectorAll(`[data-testid="${id}"]`)).map((e) => e.textContent.trim());
    return {
      phase: q("answer-phase")?.getAttribute("data-phase") ?? null,
      revision: q("evidence-answer")?.getAttribute("data-revision") ?? null,
      search_failure: q("search-failure")?.textContent ?? null,
      order_failure: q("order-failure")?.textContent ?? null,
      order_origin: q("order-origin")?.textContent ?? null,
      agent_outcome: q("agent-outcome")?.textContent ?? null,
      agent_cost: q("agent-cost")?.textContent ?? null,
      cards: all("card").length,
      commentary: all("commentary-text"),
      ai_surfaces: document.querySelectorAll(".ai-content").length,
      units: Array.from(document.querySelectorAll('[data-testid="evidence-answer"] [data-testid="card"]')).map((e) => ({
        kind: e.getAttribute("data-kind"), role: e.getAttribute("data-role"), position: e.getAttribute("data-position"),
        text: e.innerText.replace(/\n{2,}/g, "\n").trim(),
      })),
      text: document.body.innerText,
    };
  });
  await page.screenshot({ path: path.join(out, tag + ".png"), fullPage: true });
  // the sources a reader can open: each source link of the answer, opened once
  const opened = [];
  const links = page.locator('[data-testid="evidence-answer"] [data-testid="source"]');
  const n = await links.count();
  for (let i = 0; i < n; i++) {
    const before = Date.now();
    await links.nth(i).click();
    const viewer = page.getByTestId("viewer");
    try {
      await viewer.waitFor({ state: "visible", timeout: 30_000 });
      await page.waitForFunction(() => !!document.querySelector('[data-testid="viewer-image"] img, [data-testid="viewer"] table'), null, { timeout: 60_000 }).catch(() => undefined);
      opened.push({ n: i + 1, label: (await links.nth(i).textContent())?.trim() ?? "", ms: Date.now() - before, ok: true });
      await page.screenshot({ path: path.join(out, `${tag}-source-${String(i + 1).padStart(2, "0")}.png`) });
      await page.getByRole("button", { name: "Schliessen" }).click();
      await viewer.waitFor({ state: "hidden", timeout: 10_000 });
    } catch {
      opened.push({ n: i + 1, label: (await links.nth(i).textContent())?.trim() ?? "", ok: false });
    }
  }
  fs.writeFileSync(path.join(out, tag + ".json"), JSON.stringify({ tag, selection, way, order, elapsed_ms: elapsed, state, served, opened }, null, 2));
  console.log(JSON.stringify({ tag, phase: state.phase, revision: state.revision, cards: state.cards, elapsed_ms: elapsed, search_failure: state.search_failure, order_failure: state.order_failure, order_origin: state.order_origin, agent_outcome: state.agent_outcome, sources: opened.length }));
  await browser.close();
})().catch((e) => {
  console.error("FAILED", e.message);
  process.exit(1);
});
