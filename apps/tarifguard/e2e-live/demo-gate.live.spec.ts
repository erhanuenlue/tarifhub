import fs from "node:fs";
import path from "node:path";

import { expect, type Page, test } from "@playwright/test";

import type { AgentRunResponse } from "@/lib/analyst";

import { checkGate, checkOfficial, type GateRecord, type Verified } from "../e2e/demo-gate";

import { accounting, agentRecords, ask, mayRetry, RUNS_DIR, type Tried } from "./live-run";

/**
 * The landing gate of the demo (Z2 of the review of 352d7ce), REAL, through the console: no mock,
 * no replay. Both demo questions are asked in the stored comparison of July 2026, as a person asks
 * them: the drawer of the first position, the second one added, the agent started.
 *
 *   pair A: 4700.00 with 1368.00     pair B: 1012.00 with 1745.00
 *
 * Each pair has to pass the gate of e2e/demo-gate.ts (outcome «answer», at least one released
 * statement, the rendered statements equal to the gate's released set in the API's run record,
 * every citation and amendment anchor verified on its own) and the official line of each of its
 * positions opens the amendment at the position's page. A run that releases nothing fails.
 *
 * One retry, and only for a failure of the infrastructure before the gate decided: the request
 * failed or answered 5xx and the API wrote no new run record, or the model call ended in
 * provider_error or timeout and its record holds no gate decision. Where that cannot be told, no
 * retry. The retry is reported, with the accounting of the first try where it has a record. Nothing
 * else is retried, and the API's clients retry nothing on their own (the second check's retries are
 * its recorded attempts, counted below).
 *
 * The accounting of each run is read from the API's run record (TARIFHUB_ANALYST_RUNS of the API,
 * given here as ANALYST_E2E_RUNS_DIR): requests and attempts per provider (for the answering model
 * each generation and each token count before it), the cost over all of them, and the flags the
 * gate requires (the Claude route, the source judges on, the second check V1b enforced).
 *
 *   ANALYST_E2E_ROUTE=claude ANALYST_E2E_RUNS_DIR=<the API's runs folder> \
 *   ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=<folder> \
 *     npx playwright test -c playwright.analyst.config.ts e2e-live/demo-gate.live.spec.ts
 */
const SHOTS = process.env.ANALYST_E2E_SHOTS;
const ROUTE = process.env.ANALYST_E2E_ROUTE ?? "";

const PAIRS: { name: string; codes: string[]; pages: Record<string, number> }[] = [
  { name: "A", codes: ["4700.00", "1368.00"], pages: { "4700.00": 25, "1368.00": 11 } },
  { name: "B", codes: ["1012.00", "1745.00"], pages: { "1012.00": 5, "1745.00": 19 } },
];

test.skip(ROUTE !== "claude", "a paid run on the Claude route: set ANALYST_E2E_ROUTE=claude");

for (const pair of PAIRS) {
  test(`LIVE claude, pair ${pair.name} (${pair.codes.join(" + ")}): an answer whose every place is verified`, async ({ page }) => {
    test.setTimeout(60 * 60_000);
    expect(RUNS_DIR, "ANALYST_E2E_RUNS_DIR names the API's runs folder").not.toBe("");
    const tries: Tried[] = [];
    const before = agentRecords();
    let { tried, body } = await ask(page, pair.codes);
    tries.push(tried);
    if (mayRetry(tried, before)) ({ tried, body } = await ask(page, pair.codes)), tries.push(tried);
    const report: Record<string, unknown> = { pair: pair.name, positions: pair.codes, tries, retried: tries.length > 1 };
    const save = (name: string, data: object) => {
      if (!SHOTS) return;
      fs.mkdirSync(SHOTS, { recursive: true });
      fs.writeFileSync(path.join(SHOTS, `demo-gate-${pair.name}${name}.json`), JSON.stringify(data, null, 1) + "\n");
    };
    save("", report);
    expect(tried.status, tried.detail ?? "").toBe(200);
    if (!body) throw new Error("no answer");
    expect([(body as { mock?: boolean }).mock, body.replay]).toEqual([undefined, undefined]);
    const file = path.join(RUNS_DIR, body.run_id + ".json");
    const record = JSON.parse(fs.readFileSync(file, "utf8"));
    const claims: { text: string }[] = record.answer?.claims ?? [];
    const gate: GateRecord = {
      statements: record.gate.statements.map((s: { where: string; index: number; released: boolean }) =>
        s.where === "claims" && s.released ? { ...s, text: claims[s.index]?.text } : s,
      ),
      passages: record.passages,
    };
    const account = accounting(record);
    // what every try spent: the earlier one's record, where it has one, beside this run's
    const spent = tries.slice(0, -1).reduce((sum, t) => sum + (t.total_usd ?? 0), 0) + account.total_usd;
    const flags = {
      claude_route: body.provider.route === "claude",
      source_judges: record.verification?.source_check?.status === "ran" && (record.verification.source_check.judges ?? []).length > 0,
      v1b_enforced: record.second_check?.mode === "enforced" && record.second_check?.variant === "V1b",
    };
    Object.assign(report, {
      run_id: body.run_id,
      outcome: body.outcome,
      elapsed_ms: body.elapsed_ms,
      released: (body.answer?.claims ?? []).map((c) => ({ index: c.index, name: c.name, confirmed_by: c.confirmed_by, text: c.text, citations: c.citations, anchors: c.anchors.length })),
      withheld: body.verification.not_released.map((s) => ({ where: s.where, index: s.index, name: s.name, mark: s.mark, cause: s.cause, reason: s.reason })),
      accounting: account,
      spent_usd: Math.round(spent * 1e6) / 1e6,
      flags,
    });
    save("", report);
    const run = page.getByTestId("agent-run");
    await expect(run).toBeVisible({ timeout: 60_000 });
    if (SHOTS) await page.getByTestId("agent-panel").screenshot({ path: path.join(SHOTS, `demo-gate-${pair.name}.png`) });
    await expect(run.getByTestId("agent-origin")).toHaveText("neu erzeugt");
    expect(flags).toEqual({ claude_route: true, source_judges: true, v1b_enforced: true });
    // no hidden spend: the answering model's cost is that of its calls, each attempt counted
    const callCost = (record.calls ?? []).reduce((sum: number, c: { cost_usd?: number }) => sum + (c.cost_usd ?? 0), 0);
    expect(Math.abs(callCost - record.cost_usd)).toBeLessThan(1e-4);

    const verified: Verified[] = [];
    for (const code of pair.codes) verified.push(await checkOfficial(page, run, code, pair.pages[code]));
    verified.push(...(await checkGate(page, run, body, gate)));
    report.verified = verified;
    save("", report);
    expect(verified.every((v) => v.served && v.found && v.boxes > 0 && v.in_passage !== false)).toBe(true);
  });
}
