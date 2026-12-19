import fs from "node:fs";
import path from "node:path";

import { expect, type Page, test } from "@playwright/test";

/**
 * The demo question on 4700.00, REAL, through the console (#175, #179, #182): no mock, no replay.
 * It runs against a console of the native start (docs/agents/change-analyst.md, step 4) whose API
 * runs route A (the local model) or route B (Claude: TARIFHUB_ANALYST_PROVIDER=claude, a dollar
 * limit, ANTHROPIC_API_KEY) and, for the source check, has OPENAI_API_KEY. It asks the agent about
 * 4700.00 in the comparison of July 2026 (imported first where it is not) and checks what the
 * console shows: the official line first and its button, then only released statements with who
 * confirmed each, and every other one as a name, a mark and a reason, with no judge's name. Whether
 * a released statement is right is not checked here: a person reads it against the original.
 *
 * Paid (the judges, and Claude on route B), so it runs only with ANALYST_E2E_ROUTE=local or claude
 * (ANALYST_E2E_CLAUDE=1 still means claude). ANALYST_E2E_RUNS asks that many times; pictures and
 * records are named live-<route>-4700-<n>:
 *
 *   ANALYST_E2E_ROUTE=claude ANALYST_E2E_RUNS=3 ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=<folder> \
 *     npx playwright test -c playwright.analyst.config.ts e2e-live/claude-route.live.spec.ts
 */
const SHOTS = process.env.ANALYST_E2E_SHOTS;
const ROUTE = process.env.ANALYST_E2E_ROUTE ?? (process.env.ANALYST_E2E_CLAUDE === "1" ? "claude" : "");
const RUNS = Number(process.env.ANALYST_E2E_RUNS ?? 1);
const ATTEMPT = /^Versuch \d: Effort (high|low) · .+ · USD \d+\.\d{4}$/;
const MARK = /^bestätigt \((Prüfmodelle|Code, Änderungsdokument S\. 25)\)$/;
const REFUSED = /^Aussage \d+: (zurückgehalten|nicht bestätigt|nicht geprüft)\. .+\.$/;

test.skip(!["local", "claude"].includes(ROUTE), "a paid run: set ANALYST_E2E_ROUTE=local or claude");

async function open4700(page: Page) {
  await page.goto("/change-analyst/vergleichsarm");
  await expect(page.getByTestId("edition-2026-07-01")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByTestId("mock-notice")).toHaveCount(0);
  if (await page.getByTestId("import-start").isVisible()) await page.getByTestId("import-start").click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 45 * 60_000 });
  const comparison = page.getByTestId("comparison");
  await comparison.getByLabel("Position suchen").fill("4700.00");
  await comparison.getByTestId("row-4700.00").click();
}

for (let n = 1; n <= RUNS; n++) {
  test(`LIVE ${ROUTE || "(no route)"}, run ${n}: the official line first, then only released statements`, async ({ page }) => {
    test.setTimeout(60 * 60_000);
    await open4700(page);
    // the API's own answer, as the BFF relays it: the record of what the console was given
    const answered = page.waitForResponse(
      (r) => r.url().endsWith("/api/analyst/agent-runs") && r.request().method() === "POST",
      { timeout: 15 * 60_000 },
    );
    await page.getByTestId("agent-start").click();
    const response = await answered;
    expect(response.status()).toBe(200);
    const body = await response.json();
    expect([body.mock, body.replay]).toEqual([undefined, undefined]);
    const run = page.getByTestId("agent-run");
    await expect(run).toBeVisible({ timeout: 60_000 });
    const texts = (id: string) => run.getByTestId(id).allTextContents();
    const save = async (name: string, data?: object) => {
      if (!SHOTS) return;
      fs.mkdirSync(SHOTS, { recursive: true });
      const file = path.join(SHOTS, `live-${ROUTE}-4700-${n}${name}`);
      if (data) fs.writeFileSync(file + ".json", JSON.stringify(data, null, 1) + "\n");
      else await page.getByTestId("agent-panel").screenshot({ path: file + ".png" });
    };
    await save("");
    await save("", {
      run_id: body.run_id,
      provider: body.provider,
      cost_usd: body.cost_usd,
      official: await texts("agent-official"),
      summary: await texts("agent-summary"),
      checks_ran: await texts("agent-checks-ran"),
      notice: [...(await texts("agent-notice")), ...(await texts("agent-gate-notice"))],
      shown: (await texts("agent-claim-text")).length,
      marks: await texts("agent-mark"),
      refused: await texts("agent-refused"),
      api: body,
    });

    await expect(run.getByTestId("agent-origin")).toHaveText("neu erzeugt");
    await expect(run.getByTestId("agent-provider")).toHaveText(ROUTE === "claude" ? /^Claude: / : /^lokal: /);
    const attempts = await texts("agent-attempt");
    if (ROUTE === "claude") {
      expect(attempts.length).toBeGreaterThanOrEqual(1);
      expect(attempts.length).toBeLessThanOrEqual(2);
    } else expect(attempts).toEqual([]);
    for (const a of attempts) expect(a).toMatch(ATTEMPT);

    // the official line is the first thing in the answer view, the brief's own, and opens page 25
    await expect(run.locator(":scope > *").first()).toHaveAttribute("data-testid", "agent-official");
    await expect(run.getByTestId("official-line-4700.00")).toContainText("Taxpunkte 21.6 → 16.6, gültig ab 1. Juli 2026");
    await run.getByTestId("agent-official").getByRole("button").click();
    await expect(page.getByTestId("viewer").getByTestId("viewer-page")).toHaveText("Seite 25 von 210");
    await expect(page.getByTestId("viewer").getByTestId("viewer-mark")).toHaveCount(3);
    await page.getByTestId("viewer").getByRole("button", { name: "Schliessen" }).click();

    if (body.answer) {
      const marks = await texts("agent-mark");
      expect(marks).toHaveLength(body.verification.released);
      for (const m of marks) expect(m).toMatch(MARK);
      const refused = await texts("agent-refused");
      expect(marks.length + refused.length).toBe(body.verification.statements);
      for (const r of refused) expect(r).toMatch(REFUSED);
    } else await expect(run.getByTestId("agent-claim")).toHaveCount(0);

    await run.getByTestId("agent-tools").locator("summary").click();
    expect(await page.content()).not.toMatch(/\b(luna|astra|jev)\b/i);
    await save("-tools");
  });
}
