import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, test } from "@playwright/test";

import type { AgentRunResponse } from "@/lib/analyst";

import { checkGate, checkOfficial, type GateRecord, openPair, releasedOf } from "./demo-gate";

/**
 * OFFLINE, for CI: the demo gate (Z2 of the review of 352d7ce) over recorded runs, through the same
 * journey as the LIVE gate (e2e-live/demo-gate.live.spec.ts): the stored comparison, the drawer of
 * the position, the second position of a pair, the agent's answer. The mock API serves each run as
 * the API answers it and the API's own page view of every place a released statement opens; the
 * gate reads the run's record from the same fixture (tests/fixtures/analyst-demo.json, written by
 * tools/commentary_rag/build_console_fixture.py demo from the real API; nothing in it by hand).
 */
const MOCK_API = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}`;
type Run = { source: string; positions: string[]; response: AgentRunResponse; record: GateRecord };
const DEMO: { runs: Record<string, Run> } = JSON.parse(readFileSync(path.join(__dirname, "../tests/fixtures/analyst-demo.json"), "utf8"));

async function answered(page: import("@playwright/test").Page, name: string, codes: string[]) {
  const res = await page.request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: "demo_" + name } });
  expect(res.ok()).toBe(true);
  await page.goto("/change-analyst");
  const start = page.getByTestId("import-start");
  await expect(start.or(page.getByTestId("comparison")).first()).toBeVisible(); // alone, or after another spec
  if (await start.isVisible()) await start.click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  await openPair(page, codes);
  const posted = page.waitForResponse((r) => r.url().endsWith("/api/analyst/agent-runs") && r.request().method() === "POST");
  await page.getByTestId("agent-start").click();
  const response = await posted;
  const body = (await response.json()) as AgentRunResponse & { replay?: boolean };
  const run = page.getByTestId("agent-run");
  await expect(run).toBeVisible();
  return { request: JSON.parse(response.request().postData() ?? "{}"), body, run };
}

for (const [name, recorded] of Object.entries(DEMO.runs)) {
  test(`the demo gate passes the recorded run ${name} (${recorded.positions.join(" + ")}) in the stored comparison`, async ({ page }) => {
    const { request, body, run } = await answered(page, name, recorded.positions);
    expect(request.positions).toEqual(recorded.positions);
    expect(request.comparison).toMatch(/^[0-9a-f]{64}$/);
    expect(body.replay).toBe(true);
    const official = await checkOfficial(page, run, "4700.00", 25);
    const verified = [official, ...(await checkGate(page, run, body, recorded.record))];
    expect(verified.length).toBeGreaterThan(1);
    expect(verified.every((v) => v.served && v.found && v.boxes > 0)).toBe(true);
  });
}

test("the demo gate fails a run whose rendered statements are not the record's released set", async ({ page }) => {
  const [name, recorded] = Object.entries(DEMO.runs)[0];
  const { body, run } = await answered(page, name, recorded.positions);
  const [first] = releasedOf(recorded.record);
  // the record as if the gate had withheld the first released statement: the console still shows it
  const withheld = { ...recorded.record, statements: recorded.record.statements.map((s) => (s.where === "claims" && s.index === first ? { ...s, released: false } : s)) };
  await expect(checkGate(page, run, body, withheld)).rejects.toThrow(/another set/);
});

test("the demo gate fails a citation whose passage is not the record's", async ({ page }) => {
  const [name, recorded] = Object.entries(DEMO.runs)[0];
  const { body, run } = await answered(page, name, recorded.positions);
  const cited = body.answer?.claims.flatMap((c) => c.citations)[0] ?? "";
  // the record's passage of that citation cut from another page of the document
  const moved = { ...recorded.record, passages: recorded.record.passages.map((p) => (p.passage_id === cited ? { ...p, page: p.page + 1 } : p)) };
  await expect(checkGate(page, run, body, moved)).rejects.toThrow(new RegExp(cited.replace(/[/.]/g, "\\$&")));
});

test("the demo gate fails a run that releases nothing", async ({ page }) => {
  const [name, recorded] = Object.entries(DEMO.runs)[0];
  const { body, run } = await answered(page, name, recorded.positions);
  const none = { ...recorded.record, statements: recorded.record.statements.map((s) => ({ ...s, released: false })) };
  await expect(checkGate(page, run, body, none)).rejects.toThrow(/released no statement/);
});
