import fs from "node:fs";
import path from "node:path";

import { expect, type Page, test } from "@playwright/test";

import { faults, lines, sorted } from "../e2e/ai-live";
import type { AgentRunResponse } from "../lib/analyst";

/**
 * /change-analyst on a real console with a real API (docs/agents/change-analyst.md): one click on «Fragen», the steps as the
 * server tells them, and at the end every number on the page held to the response of the run. Paid on the Claude route and
 * wherever the check models have a key. In the environment:
 *
 *   ANALYST_E2E_URL    the console, for example http://127.0.0.1:3391
 *   AI_PAGE_CASE       claude | local | no-checks | no-key: what the API is set up for
 *   AI_PAGE_QUESTION   the id of the question (lib/evidence.ts, SELECTIONS), pair-a by default
 *   ANALYST_E2E_SHOTS  a folder: the told steps with their times, the response's figures, and a picture per running step
 */
const CASE = process.env.AI_PAGE_CASE ?? "claude";
const QUESTION = process.env.AI_PAGE_QUESTION ?? "pair-a";
const SHOTS = process.env.ANALYST_E2E_SHOTS;
// «Antwort» shows the marked page of the BAG where the headline says why itself, and the approved sentences where it does not (e2e/ai-answer.spec.ts)
const WHY = ["pair-a", "1368.00"].includes(QUESTION) ? "answer-mark" : "answer-sentence";
const WHO: Record<string, string> = {
  claude: "Claude, in der Cloud", local: "Lokales Modell, auf diesem Rechner", "no-checks": "Claude, in der Cloud", "no-key": "Kein Sprachmodell eingerichtet",
};

interface Told {
  elapsed_ms: number;
  steps: { step: string; at_ms: number; [key: string]: unknown }[];
}

async function shot(page: Page, name: string) {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.screenshot({ path: path.join(SHOTS, name + ".png") });
}

// no trace: a network trace of a failed run would keep the token of its progress
test.use({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1.5, trace: "off" });

test(`${CASE}, ${QUESTION}: one click, the told steps, and every number of the page from the response`, async ({ page }) => {
  test.setTimeout(900_000);
  const told: Told[] = [];
  const posts: string[] = [];
  page.on("request", (r) => r.method() === "POST" && posts.push(new URL(r.url()).pathname));
  page.on("response", async (r) => {
    if (r.url().includes("/agent-runs/progress/") && r.ok()) told.push((await r.json().catch(() => null)) as Told);
  });
  await page.goto("/change-analyst");
  await expect(page.getByTestId("ask")).toBeEnabled();
  await expect(page.getByTestId("mock-notice")).toHaveCount(0);
  await expect(page.getByTestId("who-answers")).toHaveText(WHO[CASE]);
  if (QUESTION !== "pair-a") {
    await page.getByTestId("chooser").click();
    await page.getByRole("option").nth(["pair-a", "pair-b", "4700.00", "1368.00", "1012.00", "1745.00"].indexOf(QUESTION)).click();
  }
  await shot(page, "00-before");
  const answered = CASE === "no-key" ? null : page.waitForResponse((r) => r.url().endsWith("/api/analyst/agent-runs"), { timeout: 880_000 });
  await page.getByTestId("ask").click();

  if (!answered) {
    await expect(page.getByTestId("stage")).toHaveAttribute("data-stage", "antwort");
    await expect(page.getByTestId("answer-headline")).toBeVisible({ timeout: 60_000 });
    await expect(page.getByTestId(WHY).first()).toBeVisible({ timeout: 60_000 });
    for (const id of ["suche", "agent", "entwurf", "pruefung"]) await expect(page.getByTestId("tile-note-" + id)).toHaveText("nicht gelaufen");
    expect(posts).toEqual(["/api/analyst/evidence-answers"]);
    await shot(page, "01-answer");
    await page.getByTestId("tile-agent").click();
    await shot(page, "02-not-run");
    return;
  }

  // one picture whenever what the tiles say changes
  const seen: string[] = [];
  const running = page.getByTestId("seconds");
  let over = false;
  void answered.then(() => (over = true));
  while (!over) {
    const now = await page.getByTestId("rail").innerText().catch(() => "");
    const state = now.replace(/\s+/g, " ");
    if (state && state !== seen[seen.length - 1] && (await running.count())) {
      seen.push(state);
      await page.waitForTimeout(450);
      await shot(page, `1${String(seen.length).padStart(2, "0")}-running`);
      await expect(page.getByTestId("line")).toHaveCount(0);
    }
    await page.waitForTimeout(150);
  }
  const response = await answered;
  expect(response.status(), await response.text().catch(() => "")).toBe(200);
  const run = (await response.json()) as AgentRunResponse;
  await expect(page.getByTestId("ask")).toHaveText("Fragen");
  await page.waitForTimeout(600);
  await shot(page, "200-drawing");
  await page.waitForTimeout(2500);
  expect(posts.sort()).toEqual(["/api/analyst/agent-runs", "/api/analyst/evidence-answers"]);

  const { source_check: first, second_check: second, position_check: third } = run.verification;
  const cost = run.cost_usd + (first.cost_usd ?? 0) + (second?.cost_usd ?? 0) + (third?.cost_usd ?? 0);
  if (SHOTS) {
    const steps = told.length ? told.reduce((a, b) => (b.steps.length >= a.steps.length ? b : a)).steps : [];
    const short = steps.map((s) => ({ ...s, passages: Array.isArray(s.passages) ? s.passages.map((p) => (typeof p === "string" ? p : (p as { passage_id: string }).passage_id)) : undefined }));
    const { released, statements, notice, source_check, second_check, position_check } = run.verification;
    fs.writeFileSync(
      path.join(SHOTS, "run.json"),
      JSON.stringify({ case: CASE, question: QUESTION, run_id: run.run_id, provider: run.provider, outcome: run.outcome, elapsed_ms: run.elapsed_ms, cost_usd: Number(cost.toFixed(6)), model_cost_usd: run.cost_usd, released, statements, notice, source_check, second_check, position_check, asked_progress: told.length, steps: short }, null, 1) + "\n",
    );
  }

  // nothing of a statement in any told step
  const wording = JSON.stringify(told);
  const official = run.passages.map((p) => p.text).join(" ").replace(/\s+/g, " ");
  for (const claim of run.answer?.claims ?? [])
    for (let i = 0; i + 30 <= claim.text.length; i += 10) {
      const part = claim.text.slice(i, i + 30);
      if (!official.includes(part)) expect(wording, part).not.toContain(part);
    }

  const note = (id: string) => page.getByTestId("tile-note-" + id);
  const given = run.passages.filter((p) => p.how !== "search").length;
  await expect(note("suche")).toHaveText(`${given} ${given === 1 ? "Stelle" : "Stellen"}`);
  await expect(page.getByTestId("footer")).toContainText(`${(run.elapsed_ms / 1000).toFixed(1)} Sekunden, USD ${cost.toFixed(2)}.`);
  await expect(page.getByTestId("run-tag")).toHaveText("LIVE");
  expect(run.outcome, run.notice ?? run.detail ?? "").toBe("answer");
  const { statements, released } = run.verification;
  await expect(note("entwurf")).toHaveText(`${statements} ${statements === 1 ? "Aussage" : "Aussagen"}`);
  await expect(note("pruefung")).toHaveText(`${released} von ${statements}`);
  const claims = run.answer!.claims;
  expect(claims).toHaveLength(released);
  const cited = claims.flatMap((c) => c.citations.map((id) => ({ passage: id, statement: c.index + 1 })));
  if (statements <= 20) expect(sorted(await lines(page))).toEqual(sorted(cited));
  const fits = async (at: string) => statements > 20 || expect(await page.evaluate(() => document.documentElement.scrollHeight), at).toBeLessThanOrEqual(720);
  await fits("check");
  await shot(page, "210-check");

  const byId = new Map(run.passages.map((p) => [p.passage_id, p]));
  for (let n = 1; n <= statements; n++) {
    const claim = claims.find((c) => c.index === n - 1);
    const number = page.locator(`[data-testid=statement][data-number="${n}"]`);
    const places = claim?.citations.map((id) => "Seite " + byId.get(id)!.page) ?? [];
    const list = places.length > 1 ? places.slice(0, -1).join(", ") + " und " + places.at(-1) : places[0];
    await expect(number).toHaveAttribute("aria-label", claim ? `Aussage ${n}, bestanden, Beleg ${list ?? "im Änderungsdokument"}` : `Aussage ${n}, zurückgehalten`);
    await number.click();
    if (claim) expect(await page.getByTestId("statement-text").textContent()).toBe(claim.text);
    else await expect(page.getByTestId("statement-reason")).toHaveText(run.verification.not_released.find((r) => r.where === "claims" && r.index === n - 1)!.reason + ".");
    expect(await faults(page), "statement " + n).toEqual([]);
  }
  for (const id of ["suche", "agent", "entwurf", "antwort"]) {
    await page.getByTestId("tile-" + id).click();
    if (id === "antwort") await expect(page.getByTestId(WHY).first()).toBeVisible({ timeout: 60_000 });
    await page.waitForTimeout(500);
    expect(await faults(page), id).toEqual([]);
    await fits(id);
    await shot(page, "22-" + id);
  }
  await page.getByTestId("tile-entwurf").click();
  await page.getByTestId("open-given").click();
  expect(await page.getByTestId("given-facts").textContent()).toBe(run.evidence.facts);
  await expect(page.getByTestId("given-question")).toHaveText(run.question);
  await page.keyboard.press("Escape");
  await page.getByTestId("open-trace").click();
  await expect(page.getByTestId("trace-row").filter({ hasText: run.provider.model })).toHaveCount(run.calls.length);
  await expect(page.getByTestId("trace-total")).toContainText(cost.toFixed(2));
  await expect(page.getByTestId("trace")).not.toContainText("gpt-");
  await shot(page, "230-trace");
  // the tiles named the steps while they ran
  expect(seen.join(" | ")).toMatch(/liest …|schreibt …/);
  if (statements && run.elapsed_ms > 5000) expect(told.some((t) => t.steps.some((s) => s.step === "call"))).toBe(true);
});
