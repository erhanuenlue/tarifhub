import fs from "node:fs";
import path from "node:path";

import { expect, test } from "@playwright/test";

/**
 * One REAL question on the Claude route in the console (#175, #179): no mock, no replay. It runs
 * against a console of the native start (docs/agents/change-analyst.md, step 4) whose API was
 * started with route B (TARIFHUB_ANALYST_PROVIDER=claude, a dollar limit, ANTHROPIC_API_KEY) and,
 * for the source check, OPENAI_API_KEY. It asks the agent about 4700.00 in the comparison of July
 * 2026 (imported first where it is not) and checks what the console shows of the run: generated
 * now, by Claude, each attempt with its effort, outcome and cost, and then either the notice and no
 * answer, or one mark per statement with what each mark used means. What the model says is not
 * checked here: that is the evidence page's work. One run costs one agent call or two (each
 * booked) plus the judges'.
 *
 * It runs only with ANALYST_E2E_CLAUDE=1, so the live suite on route A neither fails on it nor pays:
 *
 *   ANALYST_E2E_CLAUDE=1 ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=<folder> \
 *     ANALYST_E2E_REPORT_CLAUDE=<file> npx playwright test -c playwright.analyst.config.ts e2e-live/claude-route.live.spec.ts
 */
const SHOTS = process.env.ANALYST_E2E_SHOTS;
const REPORT = process.env.ANALYST_E2E_REPORT_CLAUDE;
const ATTEMPT = /^Versuch \d: Effort (high|low) · .+ · USD \d+\.\d{4}$/;
const MARK = /^(Aussage|Fehlende Evidenz) \d+: (bestätigt|zurückgehalten|nicht bestätigt|nicht von der Quellenprüfung gelesen)$/;

test.skip(process.env.ANALYST_E2E_CLAUDE !== "1", "a paid run on route B: set ANALYST_E2E_CLAUDE=1");

test("a real Claude question about 4700.00: attempts, then the notice or one mark per statement", async ({ page }) => {
  test.setTimeout(60 * 60_000);
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-07-01")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByTestId("mock-notice")).toHaveCount(0);
  if (await page.getByTestId("import-start").isVisible()) await page.getByTestId("import-start").click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 45 * 60_000 });
  const comparison = page.getByTestId("comparison");
  await comparison.getByLabel("Position suchen").fill("4700.00");
  await comparison.getByTestId("row-4700.00").click();
  // the API's own answer, as the BFF relays it: the record of what the console was given
  const answered = page.waitForResponse(
    (r) => r.url().endsWith("/api/analyst/agent-runs") && r.request().method() === "POST",
    { timeout: 15 * 60_000 },
  );
  await page.getByTestId("agent-start").click();
  const response = await answered;
  expect(response.status()).toBe(200);
  const body = await response.json();
  expect(body.mock).toBeUndefined();
  expect(body.replay).toBeUndefined();
  const run = page.getByTestId("agent-run");
  await expect(run).toBeVisible({ timeout: 60_000 });

  await expect(run.getByTestId("agent-origin")).toHaveText("neu erzeugt");
  await expect(run.getByTestId("agent-provider")).toHaveText(/^Claude: /);
  const attempts = await run.getByTestId("agent-attempt").allTextContents();
  expect(attempts.length).toBeGreaterThanOrEqual(1);
  expect(attempts.length).toBeLessThanOrEqual(2);
  for (const a of attempts) expect(a).toMatch(ATTEMPT);

  const notice = (await run.getByTestId("agent-notice").count()) ? await run.getByTestId("agent-notice").textContent() : null;
  const marks = await run.getByTestId("agent-mark").allTextContents();
  if (notice) {
    expect(notice).toMatch(/^Keine Antwort: /);
    await expect(run.getByTestId("agent-claim")).toHaveCount(0);
    expect(marks).toEqual([]);
  } else {
    expect(marks.length).toBeGreaterThanOrEqual(1);
    for (const m of marks) expect(m).toMatch(MARK);
    const used = new Set(marks.map((m) => m.split(": ")[1]));
    await expect(run.getByTestId("agent-mark-meaning")).toHaveCount(used.size);
  }

  if (SHOTS) {
    fs.mkdirSync(SHOTS, { recursive: true });
    // LIVE, not mock: the file names say so, beside the mock pictures
    await page.getByTestId("agent-panel").screenshot({ path: path.join(SHOTS, "live-claude-4700.png") });
    await run.getByTestId("agent-tools").locator("summary").click();
    await page.getByTestId("agent-panel").screenshot({ path: path.join(SHOTS, "live-claude-4700-tools.png") });
  }
  if (REPORT) {
    const record = {
      run_id: (await run.getByTestId("agent-run-id").textContent())?.replace(/^Lauf /, ""),
      provider: await run.getByTestId("agent-provider").textContent(),
      cost: await run.getByTestId("agent-cost").textContent(),
      checks_ran: await run.getByTestId("agent-checks-ran").textContent(),
      attempts,
      notice,
      marks,
      meanings: await run.getByTestId("agent-mark-meaning").allTextContents(),
      shown_claims: await run.getByTestId("agent-claim").allTextContents(),
      api: body,
    };
    fs.writeFileSync(REPORT, JSON.stringify(record, null, 1) + "\n");
  }
});
