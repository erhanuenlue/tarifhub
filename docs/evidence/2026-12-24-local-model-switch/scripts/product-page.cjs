// The product-page journey of 21 December (search-ways/scripts/live/product-page.cjs), copied: one fresh
// browser per run. New here: the order is an argument, revision 3 of «Modell ordnet» is waited for, and the
// first statements («Überblick») are captured beside the cards.
const path = require("node:path");
const fs = require("node:fs");
const { chromium } = require(path.resolve("apps/tarifguard/node_modules/@playwright/test"));
const [base, out, selection, way, order, comparison, tag] = process.argv.slice(2);

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const posts = [];
  const capture = { tag, selection, way, order };
  page.on("response", (response) => {
    const url = new URL(response.url());
    if (!url.pathname.startsWith("/api/analyst/") || response.request().method() !== "POST") return;
    posts.push(response.json().catch(() => null).then((body) => ({
      path: url.pathname, status: response.status(), body,
    })));
  });
  try {
    const started = performance.now();
    await page.goto(base + "/change-analyst");
    await page.getByTestId("ask").waitFor({ state: "visible" });
    await page.waitForFunction(() => document.querySelector('[data-testid="ask"]')?.disabled === false,
      null, { timeout: 60_000 });
    await page.getByLabel("Vorbereiteter Vergleich", { exact: true }).selectOption(comparison);
    await page.getByLabel("Frage", { exact: true }).selectOption(selection);
    await page.getByTestId("way-" + way).check();
    await page.getByTestId("order-" + order).check();
    await page.getByTestId("ask").click();
    await page.waitForFunction(
      () => ["done", "failed"].includes(document.querySelector('[data-testid="answer-phase"]')?.dataset.phase),
      null, { timeout: 1_500_000 }
    );
    capture.elapsed_ms = Math.round(performance.now() - started);
    await page.evaluate(() => document.querySelectorAll("details").forEach((d) => d.setAttribute("open", "")));
    capture.state = await page.evaluate(() => {
      const q = (id) => document.querySelector(`[data-testid="${id}"]`);
      return {
        phase: q("answer-phase")?.dataset.phase ?? null,
        revision: q("evidence-answer")?.dataset.revision ?? null,
        mode: q("answer-mode")?.textContent ?? null,
        search_failure: q("search-failure")?.textContent ?? null,
        order_failure: q("order-failure")?.textContent ?? null,
        agent_outcome: q("agent-outcome")?.textContent ?? null,
        order_status: q("order-facts")?.dataset.status ?? null,
        text: q("evidence-answer")?.innerText ?? null,
        units: Array.from(document.querySelectorAll('[data-testid="evidence-answer"] [data-testid="card"]')).map((e) => ({
          kind: e.dataset.kind ?? null, role: e.dataset.role ?? null, position: e.dataset.position ?? null,
          text: e.innerText.replace(/\n{2,}/g, "\n").trim(),
        })),
      };
    });
    await page.screenshot({ path: path.join(out, tag + ".png"), fullPage: true });
  } catch (error) {
    capture.error = error.name;
  } finally {
    capture.posts = await Promise.all(posts);
    fs.writeFileSync(path.join(out, tag + ".json"), JSON.stringify(capture, null, 1), { flag: "wx" });
    await browser.close();
  }
})().catch((e) => {
  console.error(e.name);
  process.exit(1);
});
