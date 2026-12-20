// Drives one run of the comparison page "Modell schreibt (Vergleichsweg)" of a running console, as
// a person asks it (e2e-live/live-run.ts ask/openPair), and saves what a reader sees.
// usage: node comparison-page.cjs <console base url> <out dir> <runs dir of the API> <tag> <code1> <code2>
// Writes <out>/<tag>.png (the run, full page), <tag>-source-NN.png (each opened source),
// <tag>.json (the response's outcome and run ID, the run label, the shown text, the opened sources,
// and the accounting read from the API's run record as e2e-live/live-run.ts accounting() reads it).
// Run by run-cell.py. No retry here: a retry is a new invocation with its own tag.
const path = require("node:path");
const fs = require("node:fs");
const { chromium } = require(path.join(process.env.CONSOLE_DIR, "node_modules/@playwright/test"));

const [base, out, runsDir, tag, ...codes] = process.argv.slice(2);
const V2 = JSON.parse(fs.readFileSync(path.join(process.env.CONSOLE_DIR, "../../tools/commentary_rag/judge_v2.json"), "utf8"));

function accounting(record) {
  // as e2e-live/live-run.ts accounting(): answering model, source judges, second check
  const accounts = [];
  const calls = record.calls ?? [];
  const counted = calls.filter((c) => c.counted_input_tokens != null).length;
  accounts.push({ provider: record.provider?.route === "claude" ? "anthropic" : String(record.provider?.route), who: "answering model " + record.provider?.model, requests: calls.length + counted, attempts: (record.attempts ?? []).length, cost_usd: record.cost_usd ?? 0 });
  for (const judge of record.verification?.source_check?.judges ?? []) {
    accounts.push({ provider: String(judge.model).split("/")[0], who: "source judge " + judge.model, requests: judge.calls ?? 0, attempts: judge.calls ?? 0, failed: judge.failed ?? 0, cost_usd: judge.cost_usd ?? 0 });
  }
  const second = record.second_check ?? {};
  if (second.mode && second.mode !== "baseline") {
    const tried = (second.statements ?? []).flatMap((s) => s.attempts ?? []);
    accounts.push({ provider: V2.variants[second.variant]?.provider ?? "unknown", who: `second check ${second.variant} ${second.model} (${second.mode})`, requests: tried.length, attempts: tried.length, failed: tried.filter((a) => a.error).length, cost_usd: tried.reduce((s, a) => s + (a.cost_usd ?? 0), 0) });
  }
  const total_usd = Math.round(accounts.reduce((s, a) => s + a.cost_usd, 0) * 1e6) / 1e6;
  return { accounts, total_usd };
}

function usage(record) {
  // tokens of the answering model's calls as the record keeps them
  const calls = record.calls ?? [];
  const sum = (k) => calls.reduce((s, c) => s + (Number(c.usage?.[k] ?? c[k] ?? 0) || 0), 0);
  return { calls: calls.length, input_tokens: sum("input_tokens"), output_tokens: sum("output_tokens"), counted_input_tokens: sum("counted_input_tokens") };
}

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  await page.goto(base + "/change-analyst/vergleichsarm");
  await page.getByTestId("edition-2026-07-01").waitFor({ state: "visible", timeout: 60_000 });
  if (await page.getByTestId("mock-notice").count()) throw new Error("mock notice shown: not the real API");
  const comparison = page.getByTestId("comparison");
  await comparison.waitFor({ state: "visible", timeout: 60_000 });
  await comparison.getByLabel("Position suchen").fill(codes[0]);
  await comparison.getByTestId("row-" + codes[0]).click();
  await page.getByTestId("brief").waitFor({ state: "visible", timeout: 60_000 });
  if (codes.length > 1) {
    await page.getByTestId("ask-with-input").fill(codes[1]);
    await page.waitForFunction((c) => (document.querySelector('[data-testid="ask-with-loaded"]')?.textContent ?? "").includes(c), codes[1], { timeout: 60_000 });
  }
  const started = Date.now();
  const answered = page.waitForResponse((r) => r.url().endsWith("/api/analyst/agent-runs") && r.request().method() === "POST", { timeout: 25 * 60_000 });
  await page.getByTestId("agent-start").click();
  let status = 0;
  let body = null;
  try {
    const response = await answered;
    status = response.status();
    body = await response.json().catch(() => null);
  } catch {
    status = 0;
  }
  const elapsed = Date.now() - started;
  const run = page.getByTestId("agent-run");
  await run.waitFor({ state: "visible", timeout: 60_000 }).catch(() => undefined);
  await page.evaluate(() => document.querySelectorAll("details").forEach((d) => d.setAttribute("open", "")));
  const label = await page.evaluate(() => {
    const q = (id) => document.querySelector(`[data-testid="${id}"]`)?.textContent?.trim() ?? null;
    return { origin: q("run-origin"), route: q("run-route"), model: q("run-model"), date: q("run-date"), id: q("run-label-id"), outcome: q("agent-outcome"), headline: q("agent-headline") };
  });
  const text = await page.evaluate(() => document.querySelector('[data-testid="agent-run"]')?.innerText ?? document.body.innerText);
  const units = await page.evaluate(() => {
    const runEl = document.querySelector('[data-testid="agent-run"]');
    if (!runEl) return [];
    const pick = (sel, kind) => Array.from(runEl.querySelectorAll(sel)).map((e) => ({ kind, text: e.innerText.replace(/\n{2,}/g, "\n").trim() }));
    return [...pick('[data-testid^="official-line-"]', "official"), ...pick('[data-testid="agent-claim"]', "statement"), ...pick('[data-testid="agent-nothing"], [data-testid="agent-notice"], [data-testid="agent-gate-notice"]', "notice")];
  });
  await page.screenshot({ path: path.join(out, tag + ".png"), fullPage: true });
  const opened = [];
  const buttons = run.locator('button[data-testid^="open-"], [data-testid="agent-citation"]');
  const n = await buttons.count().catch(() => 0);
  for (let i = 0; i < n; i++) {
    const before = Date.now();
    const name = (await buttons.nth(i).textContent())?.trim() ?? "";
    try {
      await buttons.nth(i).click();
      const viewer = page.getByTestId("viewer");
      await viewer.waitFor({ state: "visible", timeout: 30_000 });
      await page.waitForFunction(() => !!document.querySelector('[data-testid="viewer-image"] img, [data-testid="viewer"] table'), null, { timeout: 60_000 }).catch(() => undefined);
      await page.screenshot({ path: path.join(out, `${tag}-source-${String(i + 1).padStart(2, "0")}.png`) });
      opened.push({ n: i + 1, label: name, ms: Date.now() - before, ok: true });
      await page.getByRole("button", { name: "Schliessen" }).click();
      await viewer.waitFor({ state: "hidden", timeout: 10_000 });
    } catch {
      opened.push({ n: i + 1, label: name, ok: false });
      await page.keyboard.press("Escape").catch(() => undefined);
    }
  }
  const runId = body?.run_id ?? null;
  const file = runId ? path.join(runsDir, runId + ".json") : null;
  const record = file && fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, "utf8")) : null;
  const result = {
    tag, codes, status, outcome: body?.outcome ?? null, run_id: runId, elapsed_ms: elapsed, label,
    model: record?.provider?.model ?? null, route: record?.provider?.route ?? null,
    usage: record ? usage(record) : null, accounting: record ? accounting(record) : null,
    released: record ? (record.gate?.statements ?? []).filter((s) => s.released).length : null,
    opened, units, text,
  };
  fs.writeFileSync(path.join(out, tag + ".json"), JSON.stringify(result, null, 2));
  console.log(JSON.stringify({ tag, status, outcome: result.outcome, run_id: runId, elapsed_ms: elapsed, origin: label.origin, model: result.model, total_usd: result.accounting?.total_usd ?? null, released: result.released, sources: opened.length }));
  await browser.close();
})().catch((e) => {
  console.error("FAILED", e.message);
  process.exit(1);
});
