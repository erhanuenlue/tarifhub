import fs from "node:fs";
import path from "node:path";

import { type APIRequestContext, expect, type Page, test } from "@playwright/test";

import type { PositionView } from "@/lib/analyst";

import { checkGate, checkOfficial, type GateRecord, type Verified } from "../e2e/demo-gate";
import { type PageView, type Place, type Reference, type RunRecord, type Strict, strictPlaces, strictStatements } from "../e2e/strict-check";

import { accounting, ask, readRecord, RUNS_DIR, technical, type Tried } from "./live-run";

/**
 * The closing LIVE runs of the pair B ticket, REAL, through the console: pair A and pair B asked
 * once each in the stored comparison of July 2026 on the route the API serves (ANALYST_E2E_ROUTE:
 * claude or local), each read three ways and reported apart:
 *
 * - the API's release gate (unchanged): which statements it released and why it withheld the others,
 *   with the source judges' and the second check's answers per statement;
 * - the demo gate (e2e/demo-gate.ts, unchanged): the official lines and every released statement's
 *   places; it fails a run that released nothing;
 * - the strict check (e2e/strict-check.ts): every visible statement and every deterministic place
 *   against the run record and the API's own briefs and page views (read apart from the browser).
 *
 * Pair B is «shown honestly» when its three deterministic layers verify: both remarks with their
 * amendment rows (pages 5 and 19), the commentary on page 3, the in-force sentence of 2.2 on page 4
 * at y 64.4. Whether its answer has a released statement is reported apart.
 *
 * A technical failure (live-run.ts `technical`) is no product result: such a run is asked once
 * more as a new run where a model gave no answer, and both are kept; a run that stays technical
 * fails. The test passes when the final run is not technical, its flags hold and the strict check
 * verifies everything the console shows.
 *
 *   ANALYST_E2E_ROUTE=claude|local ANALYST_E2E_RUNS_DIR=<the API's runs folder> \
 *   ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=<folder> \
 *     npx playwright test -c playwright.analyst.config.ts e2e-live/pair-b.live.spec.ts
 */
const SHOTS = process.env.ANALYST_E2E_SHOTS;
const ROUTE = process.env.ANALYST_E2E_ROUTE ?? "";
const PAIRS: { name: string; codes: string[]; pages: Record<string, number> }[] = [
  { name: "A", codes: ["4700.00", "1368.00"], pages: { "4700.00": 25, "1368.00": 11 } },
  { name: "B", codes: ["1012.00", "1745.00"], pages: { "1012.00": 5, "1745.00": 19 } },
];

test.skip(ROUTE !== "claude" && ROUTE !== "local", "a LIVE run: set ANALYST_E2E_ROUTE=claude or local");

/** The API's own briefs and page views, through the console's BFF but not through the page. */
function live(request: APIRequestContext, comparison: string): Reference {
  return {
    brief: async (code) => {
      const res = await request.get(`/api/analyst/comparisons/${comparison}/positions/${code}`);
      expect(res.status(), `brief of ${code}`).toBe(200);
      return (await res.json()) as PositionView;
    },
    view: async (p: Place) => {
      const query = new URLSearchParams({ mode: p.mode });
      p.find.forEach((f) => query.append("find", f));
      if (p.occurrence !== null) query.set("occurrence", String(p.occurrence));
      const res = await request.get(`/api/analyst/sources/${p.sha}/pages/${p.page}?${query}`);
      expect(res.status(), `page ${p.page} of ${p.sha.slice(0, 12)}`).toBe(200);
      return (await res.json()) as PageView;
    },
  };
}

/** Each statement of the run as the record holds it: released or withheld, why, and what each model answered. */
function statements(record: Record<string, any>) {
  const verdicts = new Map((record.verification?.source_check?.statements ?? []).map((s: any) => [`${s.where}:${s.index}`, s]));
  const second = new Map((record.second_check?.statements ?? []).map((s: any) => [`${s.where}:${s.index}`, s]));
  const words = (where: string, index: number) => (where === "claims" ? record.answer?.claims?.[index] : record.answer?.missing_evidence?.[index]);
  return (record.gate?.statements ?? []).map((s: any) => {
    const v: any = verdicts.get(`${s.where}:${s.index}`);
    const c: any = second.get(`${s.where}:${s.index}`);
    return {
      where: s.where,
      index: s.index,
      name: s.name,
      text: words(s.where, s.index)?.text ?? words(s.where, s.index),
      citations: words(s.where, s.index)?.citations ?? [],
      released: s.released,
      confirmed_by: s.confirmed_by,
      cause: s.cause,
      reason: s.reason,
      judges: v ? Object.fromEntries(Object.entries(v.verdicts ?? {}).map(([n, x]: [string, any]) => [n, { relation: x.relation, probability: x.probability }])) : null,
      second_check: c ? { state: c.state, cause: c.cause ?? null, why: c.why ?? null, urteil: c.answer?.urteil ?? null, begruendung: c.answer?.begruendung ?? null } : null,
    };
  });
}

async function settled<T>(work: () => Promise<T>): Promise<{ passed: true; value: T } | { passed: false; message: string }> {
  try {
    return { passed: true, value: await work() };
  } catch (e) {
    return { passed: false, message: String((e as Error).message ?? e).split("\n").slice(0, 6).join("\n") };
  }
}

async function asked(page: Page, codes: string[]) {
  const tries: (Tried & { technical?: string[] })[] = [];
  for (;;) {
    const { tried, body } = await ask(page, codes);
    const record = tried.run_id ? readRecord(tried.run_id) : null;
    const { why, silent } = tried.status === 200 ? technical(record) : { why: [`http ${tried.status}`], silent: true };
    tries.push({ ...tried, technical: why, total_usd: record ? accounting(record).total_usd : null });
    if (!(why.length && silent) || tries.length === 2) return { tries, body, record };
  }
}

for (const pair of PAIRS) {
  test(`LIVE ${ROUTE}, pair ${pair.name} (${pair.codes.join(" + ")}): the release gate, the demo gate and the strict check`, async ({ page, request }) => {
    test.setTimeout(60 * 60_000);
    expect(RUNS_DIR, "ANALYST_E2E_RUNS_DIR names the API's runs folder").not.toBe("");
    // the comparison the console opens: the key of its own brief requests
    const keys = new Set<string>();
    page.on("request", (r) => {
      const key = /\/api\/analyst\/comparisons\/([^/?]+)\/positions\//.exec(r.url())?.[1];
      if (key) keys.add(key);
    });
    const { tries, body, record } = await asked(page, pair.codes);
    const report: Record<string, unknown> = { pair: pair.name, route: ROUTE, positions: pair.codes, tries };
    const save = () => {
      if (!SHOTS) return;
      fs.mkdirSync(SHOTS, { recursive: true });
      fs.writeFileSync(path.join(SHOTS, `pair-${pair.name}-${ROUTE}.json`), JSON.stringify(report, null, 1) + "\n");
    };
    save();
    const last = tries[tries.length - 1];
    expect(last.status, last.detail ?? "").toBe(200);
    expect(body && record, "no answer or no run record").toBeTruthy();
    if (!body || !record) return;
    const run = page.getByTestId("agent-run");
    await expect(run).toBeVisible({ timeout: 60_000 });
    await expect(run.getByTestId("agent-origin")).toHaveText("neu erzeugt");
    const flags = {
      route: body.provider.route,
      model: body.provider.model,
      source_judges: (record.verification?.source_check?.judges ?? []).map((j: { name: string }) => j.name),
      second_check: `${record.second_check?.variant} ${record.second_check?.mode}`,
    };
    Object.assign(report, {
      run_id: body.run_id,
      outcome: body.outcome,
      facts_version: record.evidence?.facts_version,
      flags,
      accounting: accounting(record),
      spent_usd: Math.round(tries.reduce((sum, t) => sum + (t.total_usd ?? 0), 0) * 1e6) / 1e6,
      statements: statements(record),
    });
    save();
    if (SHOTS) {
      await page.getByTestId("agent-panel").screenshot({ path: path.join(SHOTS, `pair-${pair.name}-${ROUTE}-answer.png`) });
      if (await page.getByTestId("question-evidence").count())
        await page.getByTestId("question-evidence").screenshot({ path: path.join(SHOTS, `pair-${pair.name}-${ROUTE}-evidence.png`) });
    }

    // the demo gate as it stands: the official lines first, then every released statement's places
    const gate: GateRecord = {
      statements: record.gate.statements.map((s: { where: string; index: number; released: boolean }) =>
        s.where === "claims" && s.released ? { ...s, text: record.answer?.claims?.[s.index]?.text } : s,
      ),
      passages: record.passages,
    };
    const official: Verified[] = [];
    for (const code of pair.codes) official.push(await checkOfficial(page, run, code, pair.pages[code]));
    report.official = official;
    report.demo_gate = await settled(() => checkGate(page, run, body, gate));
    save();
    // the strict check: the visible statements, then the deterministic places
    expect([...keys], "the console opened one comparison").toHaveLength(1);
    const reference = live(request, [...keys][0]);
    const strict = {
      statements: await settled(() => strictStatements(page, run, body, record as RunRecord, reference)),
      places: await settled(() => strictPlaces(page, run, pair.codes, record as RunRecord, reference)),
    };
    report.strict = strict;
    if (pair.name === "B" && strict.places.passed) {
      const places = strict.places.value as Strict[];
      const layer = (code: string) => ({
        remark: places.some((p) => p.what === `${code}: amendment row` && p.page === pair.pages[code]),
        commentary: places.some((p) => p.what.startsWith(`${code}: commentary 2026-07-01/p3/s2.2/1`) && p.section === "2.2" && p.page === 3),
        in_force: places.some((p) => p.what === `${code}: in force 2026-07-01/p4/s2.2/1` && p.section === "2.2" && p.page === 4 && p.occurrence === 0 && p.lines.join() === "64.4"),
      });
      report.shown_honestly = Object.fromEntries(pair.codes.map((code) => [code, layer(code)]));
    }
    save();
    expect(last.technical ?? [], "the final run is a technical failure").toEqual([]);
    expect([flags.route, flags.source_judges, flags.second_check]).toEqual([ROUTE, ["luna", "astra"], "V1b enforced"]);
    expect(strict.statements.passed, strict.statements.passed ? "" : strict.statements.message).toBe(true);
    expect(strict.places.passed, strict.places.passed ? "" : strict.places.message).toBe(true);
  });
}
