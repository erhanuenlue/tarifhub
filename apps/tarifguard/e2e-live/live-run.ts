import fs from "node:fs";
import path from "node:path";

import { expect, type Page } from "@playwright/test";

import type { AgentRunResponse } from "@/lib/analyst";

import { openPair } from "../e2e/demo-gate";

/**
 * What the LIVE specs share (e2e-live/demo-gate.live.spec.ts, pair-b.live.spec.ts): asking a pair
 * through the console as a person asks it, the accounting of a run from the API's run record
 * (ANALYST_E2E_RUNS_DIR: the API's TARIFHUB_ANALYST_RUNS) and the one retry the demo gate allows.
 */
export const RUNS_DIR = process.env.ANALYST_E2E_RUNS_DIR ?? "";
export const INFRASTRUCTURE = new Set(["provider_error", "timeout"]);
const V2 = JSON.parse(fs.readFileSync(path.join(__dirname, "../../../tools/commentary_rag/judge_v2.json"), "utf8"));

export type Account = { provider: string; who: string; requests: number; attempts: number; failed: number; cost_usd: number; token_counts?: number };

/** Requests, attempts and cost per provider, from the API's run record. */
export function accounting(record: Record<string, any>): { accounts: Account[]; by_provider: Record<string, { requests: number; attempts: number; cost_usd: number }>; total_usd: number } {
  const accounts: Account[] = [];
  const calls: { cost_usd?: number; counted_input_tokens?: number | null }[] = record.calls ?? [];
  const attempts: { cost_usd?: number }[] = record.attempts ?? [];
  // each generation is preceded by a token count of its request (evidence_agent._case): a request
  // of its own to the provider, without a charge
  const counted = calls.filter((c) => c.counted_input_tokens != null).length;
  accounts.push({
    provider: record.provider?.route === "claude" ? "anthropic" : String(record.provider?.route),
    who: "answering model " + record.provider?.model,
    requests: calls.length + counted,
    attempts: attempts.length,
    failed: 0,
    cost_usd: record.cost_usd ?? 0,
    token_counts: counted,
  });
  for (const judge of record.verification?.source_check?.judges ?? []) {
    accounts.push({
      provider: String(judge.model).split("/")[0],
      who: "source judge " + judge.model,
      requests: judge.calls ?? 0,
      attempts: judge.calls ?? 0,
      failed: judge.failed ?? 0,
      cost_usd: judge.cost_usd ?? 0,
    });
  }
  const second = record.second_check ?? {};
  if (second.mode && second.mode !== "baseline") {
    const tried = (second.statements ?? []).flatMap((s: { attempts?: { cost_usd?: number; error?: string | null }[] }) => s.attempts ?? []);
    accounts.push({
      provider: V2.variants[second.variant]?.provider ?? "unknown",
      who: `second check ${second.variant} ${second.model} (${second.mode})`,
      requests: tried.length,
      attempts: tried.length,
      failed: tried.filter((a: { error?: string | null }) => a.error).length,
      cost_usd: tried.reduce((sum: number, a: { cost_usd?: number }) => sum + (a.cost_usd ?? 0), 0),
    });
  }
  const third = record.position_check ?? {};
  if (third.mode && third.mode !== "baseline") {
    const statements: { cost_usd?: number; attempts?: { error?: string | null }[] }[] = third.statements ?? [];
    const tried = statements.flatMap((s) => s.attempts ?? []);
    accounts.push({
      provider: "openai",
      who: `third check ${third.question} ${third.model} (${third.mode})`,
      requests: tried.length,
      attempts: tried.length,
      failed: tried.filter((a) => a.error).length,
      cost_usd: statements.reduce((sum, s) => sum + (s.cost_usd ?? 0), 0),
    });
  }
  const by_provider: Record<string, { requests: number; attempts: number; cost_usd: number }> = {};
  for (const a of accounts) {
    const sum = (by_provider[a.provider] ??= { requests: 0, attempts: 0, cost_usd: 0 });
    sum.requests += a.requests;
    sum.attempts += a.attempts;
    sum.cost_usd = Math.round((sum.cost_usd + a.cost_usd) * 1e6) / 1e6;
  }
  const total_usd = Math.round(accounts.reduce((sum, a) => sum + a.cost_usd, 0) * 1e6) / 1e6;
  return { accounts, by_provider, total_usd };
}

export type Tried = { status: number; outcome: string | null; detail: string | null; run_id: string | null; ms: number; infrastructure: boolean; decided?: boolean | null; new_records?: string[]; total_usd?: number | null };

/** The agent records in the API's runs folder. */
export function agentRecords(): Set<string> {
  if (!RUNS_DIR || !fs.existsSync(RUNS_DIR)) return new Set();
  return new Set(fs.readdirSync(RUNS_DIR).filter((f) => f.endsWith(".json")));
}

export function readRecord(runId: string): Record<string, any> | null {
  const file = path.join(RUNS_DIR, runId + ".json");
  return fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, "utf8")) : null;
}

/**
 * Whether a failed try may be asked again: only where it is known that the gate did not decide.
 * With a run id, its record must hold no gate decision; without one, the API must have written no
 * new agent record since the try began (a record whose run id is unknown leaves it unclear).
 */
export function mayRetry(tried: Tried, before: Set<string>): boolean {
  if (!tried.infrastructure) return false;
  if (tried.run_id) {
    const record = readRecord(tried.run_id);
    tried.decided = record === null ? null : (record.gate?.statements ?? []).length > 0;
    tried.total_usd = record === null ? null : accounting(record).total_usd;
    return tried.decided === false;
  }
  const fresh = [...agentRecords()].filter((f) => !before.has(f));
  const agents = fresh.filter((f) => JSON.parse(fs.readFileSync(path.join(RUNS_DIR, f), "utf8")).kind === "agent");
  tried.new_records = agents;
  tried.decided = agents.length === 0 ? false : null;
  return agents.length === 0;
}

export async function ask(page: Page, codes: string[]): Promise<{ tried: Tried; body: AgentRunResponse | null }> {
  await page.goto("/change-analyst/vergleichsarm");
  await expect(page.getByTestId("edition-2026-07-01")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByTestId("mock-notice")).toHaveCount(0);
  await expect(page.getByTestId("comparison")).toBeVisible({ timeout: 60_000 });
  await openPair(page, codes);
  const started = Date.now();
  const answered = page.waitForResponse((r) => r.url().endsWith("/api/analyst/agent-runs") && r.request().method() === "POST", { timeout: 20 * 60_000 });
  await page.getByTestId("agent-start").click();
  let status = 0;
  let body: AgentRunResponse | null = null;
  try {
    const response = await answered;
    status = response.status();
    body = (await response.json().catch(() => null)) as AgentRunResponse | null;
  } catch {
    status = 0; // no answer at all: the request failed
  }
  const outcome = status === 200 ? (body?.outcome ?? null) : null;
  const tried = {
    status,
    outcome,
    detail: (body as { detail?: string | null } | null)?.detail ?? null,
    run_id: body?.run_id ?? null,
    ms: Date.now() - started,
    infrastructure: status === 0 || status >= 500 || (outcome !== null && INFRASTRUCTURE.has(outcome)),
  };
  return { tried, body: status === 200 ? body : null };
}

/**
 * Why a LIVE run is a technical failure, never a product result (the pair B ticket): the model call
 * ended in provider_error or timeout; a source judge failed, erred or left a judged statement
 * without its verdict; the second check failed, gave unusable output, or left a statement with
 * judge_no_verdict or call_failed. `silent`: a model gave no answer, the only case asked again.
 */
export function technical(record: Record<string, any> | null): { why: string[]; silent: boolean } {
  if (!record) return { why: ["no run record"], silent: true };
  const why: string[] = [];
  let silent = false;
  if (INFRASTRUCTURE.has(record.outcome)) (why.push("outcome " + record.outcome), (silent = true));
  const source = record.verification?.source_check ?? {};
  const judges: { name: string; failed?: number; error?: string | null }[] = source.judges ?? [];
  for (const j of judges) if ((j.failed ?? 0) > 0 || j.error) (why.push(`judge ${j.name} failed ${j.failed} error ${j.error}`), (silent = true));
  for (const s of source.statements ?? []) {
    const missing = judges.map((j) => j.name).filter((n) => s.verdicts && Object.keys(s.verdicts).length && !(n in s.verdicts));
    if (["confirmed", "unconfirmed"].includes(s.outcome) && missing.length) (why.push(`${s.where}:${s.index} no verdict of ${missing}`), (silent = true));
  }
  const second = record.second_check ?? {};
  if ((second.failed ?? 0) > 0) (why.push(`second check failed ${second.failed}`), (silent = true));
  if ((second.unusable ?? 0) > 0) why.push(`second check unusable ${second.unusable}`);
  for (const s of second.statements ?? []) {
    const flags = [s.state, s.cause, s.why].filter((f) => f === "judge_no_verdict" || f === "call_failed");
    if (flags.length) (why.push(`second check ${s.where}:${s.index} ${flags.join(", ")}`), (silent = true));
  }
  return { why, silent };
}
