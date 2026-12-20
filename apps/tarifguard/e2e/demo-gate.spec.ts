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
 * tools/commentary_rag/build_console_fixture.py demo from the real API; nothing in it by hand),
 * and the drawer shows the briefs of the run's own comparison from it.
 */
const MOCK_API = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}`;
type Run = { source: string; positions: string[]; response: AgentRunResponse; record: GateRecord };
const DEMO: { runs: Record<string, Run> } = JSON.parse(readFileSync(path.join(__dirname, "../tests/fixtures/analyst-demo.json"), "utf8"));

// the next spec sees the stored comparison's own briefs again, not those of a demo run
test.afterEach(async ({ request }) => {
  await request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: null } });
});

async function answered(page: import("@playwright/test").Page, name: string, codes: string[]) {
  const res = await page.request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: "demo_" + name } });
  expect(res.ok()).toBe(true);
  await page.goto("/change-analyst/vergleichsarm");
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

// the runs of pair A, whose official line of 4700.00 opens page 25; pair B's LIVE run released
// nothing and fails the gate (below)
const PAIR_A = Object.entries(DEMO.runs).filter(([, r]) => r.positions[0] === "4700.00");

for (const [name, recorded] of PAIR_A) {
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

test("the demo gate fails pair B's recorded LIVE run, which released none of its statements", async ({ page }) => {
  const recorded = DEMO.runs["live_1012.00_1745.00"];
  const { body, run } = await answered(page, "live_1012.00_1745.00", recorded.positions);
  expect(body.answer?.claims ?? []).toEqual([]);
  await expect(checkGate(page, run, body, recorded.record)).rejects.toThrow(/released no statement/);
});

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

test("the demo gate fails a released statement shown with words the record does not hold for it", async ({ page }) => {
  const [name, recorded] = Object.entries(DEMO.runs)[0];
  const { body, run } = await answered(page, name, recorded.positions);
  const [first, second] = releasedOf(recorded.record);
  const words = recorded.record.statements.find((s) => s.where === "claims" && s.index === second)?.text;
  // the record as if the gate had released the words of another statement under the first index
  const other = { ...recorded.record, statements: recorded.record.statements.map((s) => (s.where === "claims" && s.index === first ? { ...s, text: words } : s)) };
  await expect(checkGate(page, run, body, other)).rejects.toThrow(/another text/);
});

test("the demo gate fails a citation the viewer looks up with the words of another passage on its page", async ({ page }) => {
  const [name, recorded] = Object.entries(DEMO.runs).find(([n]) => n.startsWith("live_")) ?? [];
  if (!name || !recorded) throw new Error("the fixture holds no LIVE run");
  const cited = [...new Set((recorded.response.answer?.claims ?? []).flatMap((c) => c.citations))];
  const pageOf = new Map(recorded.response.passages.map((p) => [p.passage_id, p.page]));
  // two cited passages on one page (p6/s2.5/3 and p6/s2.5/5 of pair A): both are marked there
  const [a, b] = cited.flatMap((x, i) => cited.slice(i + 1).filter((y) => pageOf.get(x) === pageOf.get(y)).map((y) => [x, y]))[0] ?? [];
  if (!a || !b) throw new Error("no two cited passages share a page");
  const text = new Map(recorded.response.passages.map((p) => [p.passage_id, p.text]));
  // the browser receives the answer with the two texts swapped, so its viewer asks each page for
  // the other passage's words; the gate is given the answer as the record holds it
  await page.route("**/api/analyst/agent-runs", async (route) => {
    const answer = await (await route.fetch()).json();
    for (const p of answer.passages) if (p.passage_id === a || p.passage_id === b) p.text = text.get(p.passage_id === a ? b : a);
    await route.fulfill({ json: answer });
  });
  const { run } = await answered(page, name, recorded.positions);
  await expect(checkGate(page, run, recorded.response, recorded.record)).rejects.toThrow(/asked for other words/);
});
