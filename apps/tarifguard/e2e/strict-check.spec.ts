import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, type Page, test } from "@playwright/test";

import type { AgentRunResponse, PositionView } from "@/lib/analyst";

import { checkGate, type GateRecord, openPair } from "./demo-gate";
import { checkStrict, type PageView, type Place, type Reference, type RunRecord, shownHonestly, type Strict } from "./strict-check";

/**
 * OFFLINE, for CI: the strict evidence check (e2e/strict-check.ts) over the recorded LIVE runs of
 * both demo pairs, as the API wrote them (docs/evidence/2026-12-18-demo-core/live-demo/runs), in the
 * journey of the demo gate. The mock API serves each run as the API answered it, the briefs of the
 * run's own comparison and the API's own page views (tests/fixtures/analyst-demo.json and
 * analyst-occurrence.json, read from the real API); the reference is those captures, read apart
 * from the browser.
 *
 * Four manipulations of a recorded run pass today's demo gate (e2e/demo-gate.ts, unchanged) and
 * must each fail the strict check: a mark at y 307.5 for p4/s2.2/1, passage p4/s2.3/2 swapped in
 * with its text shortened to the in-force sentence, edition 2026-01-01, and the three together.
 * Pair B's recorded run released nothing (the demo gate fails it), so they are made on pair B's run
 * as if the gate had released its statement 3 («Diese Änderungen treten per 1. Juli 2026 in
 * Kraft.», p4/s2.2/1), which D2 withholds today: the place every manipulation is about.
 */
const MOCK_API = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}`;
const FIXTURES = path.join(process.cwd(), "tests/fixtures");
const RUNS = path.join(process.cwd(), "../../docs/evidence/2026-12-18-demo-core/live-demo/runs");
const DEMO = JSON.parse(readFileSync(path.join(FIXTURES, "analyst-demo.json"), "utf8"));
const OCCURRENCE = JSON.parse(readFileSync(path.join(FIXTURES, "analyst-occurrence.json"), "utf8"));
const read = (run: string): RunRecord => JSON.parse(readFileSync(path.join(RUNS, run + ".json"), "utf8"));
const A = { name: "live_4700.00_1368.00", codes: ["4700.00", "1368.00"], record: read("ca-20261218T185954Z-03754955") };
const B = { name: "live_1012.00_1745.00", codes: ["1012.00", "1745.00"], record: read("ca-20261218T190112Z-2a5f44e0") };
const COMMENTARY_SHA256 = "fe1856df9f7d0023aac52e13dc61a0055a7105b4810f18cc8822366625af5105";
const SENTENCE = "Diese Änderungen treten per 1. Juli 2026 in Kraft.";
const VIEWS: { sha256: string; page: number; mode: string; find: string[]; occurrence: number | null; view: PageView }[] = [
  ...DEMO.pages,
  ...OCCURRENCE.pages,
];

/** The fixture's captures of the real API, never what the browser was given. */
const REFERENCE: Reference = {
  brief: async (code) => DEMO.positions[code] as PositionView,
  view: async (p: Place) => {
    const own = VIEWS.find(
      (e) => e.sha256 === p.sha && e.page === p.page && e.mode === p.mode && JSON.stringify(e.find) === JSON.stringify(p.find) && (e.occurrence ?? null) === p.occurrence,
    );
    if (!own) throw new Error(`no captured view of ${p.sha.slice(0, 12)} p. ${p.page} ${p.mode} «${p.find.join(" ").slice(0, 40)}» at ${p.occurrence}`);
    return own.view;
  },
};
/** The API's view of the in-force sentence of 2.3 on page 4 (occurrence 1): its marks at y 307.5. */
const IN_2_3 = OCCURRENCE.pages.find((e: { find: string[]; occurrence: number | null }) => e.find[0] === SENTENCE && e.occurrence === 1).view as PageView;

test.afterEach(async ({ request }) => {
  await request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: null } });
});

/** What the demo gate reads of a run record (as the LIVE gate builds it). */
function gateRecord(record: RunRecord): GateRecord {
  return {
    statements: record.gate.statements.map((s) => (s.where === "claims" && s.released ? { ...s, text: record.answer.claims[s.index]?.text } : s)),
    passages: record.passages,
  };
}

/** Pair B's record as if the gate had released statement `index` as its judges' (no amendment place). */
function asIfReleased(record: RunRecord, index: number): RunRecord {
  const claim = record.answer.claims[index];
  return {
    ...record,
    gate: { statements: record.gate.statements.map((s) => (s.where === "claims" && s.index === index ? { ...s, released: true } : s)) },
    shown: { answer: { claims: [{ index, name: `Aussage ${index + 1}`, text: claim.text, citations: claim.citations, anchors: [] }] } },
  };
}

/** The response the API would give for `record`: the recorded one with its shown statements. */
function released(body: AgentRunResponse, record: RunRecord): AgentRunResponse {
  const shown = record.shown.answer.claims.map((c) => ({ ...c, mark: "confirmed" as const, confirmed_by: "judges" as const, judged: true }));
  const out = new Set(shown.map((c) => c.index));
  const notReleased = body.verification.not_released.filter((s) => !(s.where === "claims" && out.has(s.index)));
  return { ...body, answer: { ...body.answer!, claims: shown }, verification: { ...body.verification, released: shown.length, not_released: notReleased } };
}

type Change = (body: AgentRunResponse) => AgentRunResponse;

/** Asks the mock's recorded run `name` about `codes`; `change` alters what the browser is given. */
async function answered(page: Page, name: string, codes: string[], change?: Change) {
  const res = await page.request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: "demo_" + name } });
  expect(res.ok()).toBe(true);
  if (change) {
    await page.route("**/api/analyst/agent-runs", async (route) => {
      const recorded = await (await route.fetch()).json();
      await route.fulfill({ json: change(recorded) });
    });
  }
  await page.goto("/change-analyst/vergleichsarm");
  const start = page.getByTestId("import-start");
  await expect(start.or(page.getByTestId("comparison")).first()).toBeVisible(); // alone, or after another spec
  if (await start.isVisible()) await start.click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  await openPair(page, codes);
  const posted = page.waitForResponse((r) => r.url().endsWith("/api/analyst/agent-runs") && r.request().method() === "POST");
  await page.getByTestId("agent-start").click();
  const body = (await (await posted).json()) as AgentRunResponse;
  const run = page.getByTestId("agent-run");
  await expect(run).toBeVisible();
  return { body, run };
}

/** The viewer's page 4 of the commentary marks the in-force sentence of 2.3, for a request without an occurrence. */
async function markedIn23(page: Page, occurrence: string | null) {
  await page.route((url) => url.pathname === `/api/analyst/sources/${COMMENTARY_SHA256}/pages/4`, async (route) => {
    const asked = new URL(route.request().url()).searchParams;
    if (asked.getAll("find").join(" ") === SENTENCE && asked.get("occurrence") === occurrence) return route.fulfill({ json: IN_2_3 });
    return route.fallback();
  });
}

const swap23: Change = (body) => {
  const in23 = B.record.passages.find((p) => p.passage_id === "2026-07-01/p4/s2.3/2")!;
  return {
    ...body,
    answer: { ...body.answer!, claims: body.answer!.claims.map((c) => ({ ...c, citations: c.citations.map((id) => (id === "2026-07-01/p4/s2.2/1" ? in23.passage_id : id)) })) },
    passages: body.passages.map((p) => (p.passage_id === in23.passage_id ? { ...p, text: SENTENCE } : p)),
  };
};
const edition: Change = (body) => ({
  ...body,
  passages: body.passages.map((p) => (p.passage_id === "2026-07-01/p4/s2.2/1" ? { ...p, edition: "2026-01-01" } : p)),
});

test("the strict check passes pair A's recorded LIVE run: every released statement and both official lines", async ({ page }) => {
  const { body, run } = await answered(page, A.name, A.codes);
  await checkGate(page, run, body, gateRecord(A.record));
  const places = await checkStrict(page, run, body, A.record, A.codes, REFERENCE);
  expect(places.filter((p) => p.passage_id).length).toBe(A.record.shown.answer.claims.reduce((n, c) => n + c.citations.length, 0));
  expect(places.map((p) => p.what)).toEqual(expect.arrayContaining(["4700.00: official line", "1368.00: official line"]));
});

test("the strict check passes pair B's recorded LIVE run: nothing released, its three deterministic layers each verified", async ({ page }) => {
  const { body, run } = await answered(page, B.name, B.codes);
  const places = await checkStrict(page, run, body, B.record, B.codes, REFERENCE);
  for (const code of B.codes) {
    const own = places.filter((p) => p.what.startsWith(code));
    expect(own.find((p) => p.what === `${code}: amendment row`)?.page).toBe(code === "1012.00" ? 5 : 19);
    expect(own.filter((p) => p.passage_id === "2026-07-01/p3/s2.2/1").map((p) => p.page)).toEqual([3, 3]);
    expect(own.find((p) => p.what === `${code}: in force 2026-07-01/p4/s2.2/1`)).toMatchObject({ section: "2.2", page: 4, occurrence: 0, lines: [64.4] });
  }
});

test("pair B as if statement 3 were released: the demo gate and the strict check both pass it, marked at y 64.4", async ({ page }) => {
  const record = asIfReleased(B.record, 2);
  const { body, run } = await answered(page, B.name, B.codes, (b) => released(b, record));
  await checkGate(page, run, body, gateRecord(record));
  const places = await checkStrict(page, run, body, record, B.codes, REFERENCE);
  expect(places[0]).toMatchObject({ what: "Aussage 3: 2026-07-01/p4/s2.2/1", section: "2.2", page: 4, occurrence: null, lines: [64.4] });
});

const MANIPULATIONS: { name: string; change?: Change; mark?: boolean; fails: RegExp }[] = [
  { name: "a mark at y 307.5 for p4/s2.2/1", mark: true, fails: /Aussage 3: 2026-07-01\/p4\/s2\.2\/1: the viewer marks other boxes/ },
  { name: "passage p4/s2.3/2 swapped in with its text shortened", change: swap23, fails: /Aussage 3: the console shows other citations than the record/ },
  { name: "edition 2026-01-01 for p4/s2.2/1", change: edition, fails: /Aussage 3: 2026-07-01\/p4\/s2\.2\/1: the browser was given another edition/ },
  { name: "the three together", change: (b) => edition(swap23(b)), mark: true, fails: /Aussage 3: the console shows other citations than the record/ },
];

for (const m of MANIPULATIONS) {
  test(`manipulated, ${m.name}: today's demo gate passes it, the strict check fails it`, async ({ page }) => {
    const record = asIfReleased(B.record, 2);
    if (m.mark) await markedIn23(page, null);
    const { body, run } = await answered(page, B.name, B.codes, (b) => (m.change ?? ((x) => x))(released(b, record)));
    const gate = await checkGate(page, run, body, gateRecord(record));
    expect(gate.every((v) => v.served && v.found && v.boxes > 0 && v.in_passage !== false)).toBe(true);
    await expect(checkStrict(page, run, body, record, B.codes, REFERENCE)).rejects.toThrow(m.fails);
  });
}

test("manipulated, the in-force line of the question's evidence marked at y 307.5: the strict check fails it", async ({ page }) => {
  await markedIn23(page, "0");
  const { body, run } = await answered(page, B.name, B.codes);
  await expect(checkStrict(page, run, body, B.record, B.codes, REFERENCE)).rejects.toThrow(/1012\.00: in force 2026-07-01\/p4\/s2\.2\/1: the viewer marks other boxes/);
});

// The correction round of the review of 3c38128..0960bab: what the strict check missed.

/** Replaces `from` by `to` in the visible text of the `nth` `testId` element in the question's evidence of `code`. */
async function rewritten(page: Page, code: string, testId: string, nth: number, from: string, to: string) {
  const node = page.getByTestId("question-evidence-" + code).getByTestId(testId).nth(nth);
  await expect(node).toContainText(from);
  await node.evaluate(
    (el, [a, b]) => {
      const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      const texts: Text[] = [];
      while (walk.nextNode()) texts.push(walk.currentNode as Text);
      const whole = texts.map((t) => t.data).join("");
      if (!whole.includes(a)) throw new Error("not found");
      texts.forEach((t, i) => (t.data = i === 0 ? whole.replace(a, b) : ""));
    },
    [from, to],
  );
}

test("manipulated, the block of 1745.00 left out: the strict check fails it (the briefs expect it)", async ({ page }) => {
  const { body, run } = await answered(page, B.name, B.codes);
  await page.getByTestId("question-evidence-1745.00").evaluate((el) => el.remove());
  await expect(checkStrict(page, run, body, B.record, B.codes, REFERENCE)).rejects.toThrow(/1745\.00: the question's evidence lacks this position/);
});

test("manipulated, the run record's commentary passage at edition 2026-01-01: the strict check fails it", async ({ page }) => {
  const { body, run } = await answered(page, B.name, B.codes);
  const record: RunRecord = {
    ...B.record,
    passages: B.record.passages.map((p) => (p.passage_id === "2026-07-01/p3/s2.2/1" ? { ...p, edition: "2026-01-01" } : p)),
  };
  await expect(checkStrict(page, run, body, record, B.codes, REFERENCE)).rejects.toThrow(
    /1012\.00: commentary 2026-07-01\/p3\/s2\.2\/1 \(heading\): the brief's commentary is not the record's passage/,
  );
});

test("manipulated, the commentary's place says «Abschnitt 2.3»: the strict check fails it", async ({ page }) => {
  const { body, run } = await answered(page, B.name, B.codes);
  await rewritten(page, "1012.00", "commentary-place", 0, "Abschnitt 2.2", "Abschnitt 2.3");
  await expect(checkStrict(page, run, body, B.record, B.codes, REFERENCE)).rejects.toThrow(
    /1012\.00: commentary 2026-07-01\/p3\/s2\.2\/1 \(heading\): the console names another edition, page, section or passage/,
  );
});

test("manipulated, the remark before under the edition of July 2026: the strict check fails it", async ({ page }) => {
  const { body, run } = await answered(page, B.name, B.codes);
  await rewritten(page, "1012.00", "remark-before", 0, "Fassung 1. Januar 2026", "Fassung 1. Juli 2026");
  await expect(checkStrict(page, run, body, B.record, B.codes, REFERENCE)).rejects.toThrow(/1012\.00: another remark before/);
});

const LIVE = path.join(process.cwd(), "../../docs/evidence/2026-12-18-pair-b/live");
const livePlaces = (file: string) => (JSON.parse(readFileSync(path.join(LIVE, file), "utf8")).strict.places.value as Strict[]);

test("pair B shown honestly: the recorded run's places and the final LIVE runs' places hold the printed lines", async ({ page }) => {
  const { body, run } = await answered(page, B.name, B.codes);
  const places = await checkStrict(page, run, body, B.record, B.codes, REFERENCE);
  const honest = { remark: true, commentary: true, in_force: true };
  for (const places_ of [places, livePlaces("final/claude/pair-B-claude.json"), livePlaces("final/local/pair-B-local.json")])
    for (const code of B.codes) expect(shownHonestly(places_, code), code).toEqual(honest);
});

test("pair B before M: the strict check passed, but the commentary sentence is not marked where it is printed", async () => {
  const before = livePlaces("before-mark/claude/pair-B-claude.json");
  for (const code of B.codes) expect(shownHonestly(before, code), code).toEqual({ remark: true, commentary: false, in_force: true });
});
