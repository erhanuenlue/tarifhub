"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { type Health } from "@/lib/ai-health";
import { originOf, runFromResponse, runFromSteps, type RunOrigin, type RunView } from "@/lib/ai-run";
import { type AgentRunResponse, answerProblemsText, type ComparisonInfo, type Problem } from "@/lib/analyst";
import { answersQuestion, type EvidenceAnswer, parseEvidenceAnswer, problemTitle, type Selection, UNREADABLE } from "@/lib/evidence";
import { ASK_EVERY_MS, parseProgress, SILENT_AFTER } from "@/lib/run-progress";
import { parseStoredRun, RUN_UNREADABLE, STATE_TEXTS } from "@/lib/stored-runs";

/** The answer that code builds. */
export type CodeAnswer = { state: "none" } | { state: "building" } | { state: "ready"; answer: EvidenceAnswer } | { state: "failed"; title: string };

/** The run of the model beside it. */
export type ModelRun =
  | { state: "none" }
  /** No model is set up, or the console shows its mock: nothing was asked. */
  | { state: "off" }
  | { state: "running"; view: RunView; silent: boolean; elapsedMs: number }
  | { state: "over"; view: RunView; response: AgentRunResponse; origin: RunOrigin; asked: Date }
  /** It ended without a draft: the service's own fixed words, and what is known of its steps. */
  | { state: "failed"; view: RunView | null; response: AgentRunResponse | null; title: string; detail: string | null; asked: Date | null };

/** The stored run this page offers in place of a model call, and the question it answered. */
export const STORED = { cell: "V02", selection: "pair-a" } as const;

/** A random UUID, also where the page is not served from this machine (there `crypto.randomUUID` does not exist). */
export function randomToken(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const hex = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
}

type Outcome = { status: number; body: unknown };

async function call(url: string, body?: unknown): Promise<Outcome> {
  try {
    const init = body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) };
    const res = await fetch(url, { cache: "no-store", ...init });
    return { status: res.status, body: await res.json().catch(() => undefined) };
  } catch {
    return { status: 0, body: undefined };
  }
}
const fine = (o: Outcome) => o.status >= 200 && o.status < 300;

const isRun = (raw: unknown): raw is AgentRunResponse => {
  const run = raw as Partial<AgentRunResponse> | null | undefined;
  return !!run && typeof run === "object" && typeof run.run_id === "string" && Array.isArray(run.passages) && Array.isArray(run.searches) && !!run.verification;
};

/** Why a run has no draft, in the words of the comparison arm's panel (AgentPanel.tsx). */
function withoutDraft(run: AgentRunResponse): { title: string; detail: string | null } {
  const [, what, why] = /^([^:.]+): (.+)$/s.exec(run.notice ?? "") ?? []; // the notice's own words, its first part as the headline
  if (run.notice) return { title: what ?? run.notice, detail: why ?? null };
  const problems = answerProblemsText(run.answer_problems);
  return {
    title: `Keine angenommene Antwort: ${run.outcome}${run.detail ? ` (${run.detail})` : ""}`,
    // where the saving itself failed, the books or the record lack something of this run
    detail: `Der Lauf ist ${run.outcome === "persistence_error" ? "nicht" : "trotzdem"} vollständig verbucht und aufgezeichnet.` + (problems ? " " + problems : ""),
  };
}

/** A finished run as the page holds it: with a draft over, without one failed. */
export function settled(run: AgentRunResponse, asked: Date): ModelRun {
  const view = runFromResponse(run);
  if (view.statements?.length) return { state: "over", view, response: run, origin: originOf(run), asked };
  const why = run.answer ? { title: "Das Modell hat keine Aussage geschrieben.", detail: null } : withoutDraft(run);
  return { state: "failed", view: { ...view, failed: true }, response: run, ...why, asked };
}

/**
 * The question on screen. A click on «Fragen» starts exactly two things: the answer that code builds (POST evidence-answers,
 * revision 1) and one run of the comparison arm's agent (POST agent-runs with the stored comparison and a token of its own).
 * While the run goes on the page asks twice a second what the server has done and shows that and nothing else. A new question
 * drops every late response of an earlier one. The state lives above the three views, so changing the view loses nothing.
 */
export function useQuestion(health: Health | null, comparison: ComparisonInfo | null) {
  const [answer, setAnswer] = useState<CodeAnswer>({ state: "none" });
  const [run, setRun] = useState<ModelRun>({ state: "none" });
  const ticket = useRef(0);
  useEffect(() => {
    const current = ticket;
    return () => {
      current.current += 1; // the page is left: nothing late is shown
    };
  }, []);

  const clear = useCallback(() => {
    ticket.current += 1;
    setAnswer({ state: "none" });
    setRun({ state: "none" });
  }, []);

  const buildAnswer = useCallback(async (mine: number, key: string, positions: string[]) => {
    setAnswer({ state: "building" });
    const outcome = await call("/api/analyst/evidence-answers", { comparison: key, positions });
    if (mine !== ticket.current) return;
    if (!fine(outcome)) return setAnswer({ state: "failed", title: problemTitle(outcome.status) });
    const parsed = parseEvidenceAnswer(outcome.body);
    setAnswer(parsed && answersQuestion(parsed, key, positions) ? { state: "ready", answer: parsed } : { state: "failed", title: UNREADABLE });
  }, []);

  const ask = useCallback(
    async (selection: Selection) => {
      if (!comparison) return;
      const mine = ++ticket.current;
      const positions = selection.positions;
      void buildAnswer(mine, comparison.comparison_key, positions);
      if (!health?.configured) return setRun({ state: "off" });

      const asked = new Date();
      const token = randomToken();
      let [view, silent, missed, over] = [runFromSteps([]), false, 0, false];
      const show = () => setRun({ state: "running", view, silent, elapsedMs: Date.now() - asked.getTime() });
      show();
      const seconds = setInterval(() => (mine === ticket.current && !over ? show() : clearInterval(seconds)), 250);
      const follow = async () => {
        while (mine === ticket.current && !over) {
          await new Promise((done) => setTimeout(done, ASK_EVERY_MS));
          if (mine !== ticket.current || over) return;
          const said = await call("/api/analyst/agent-runs/progress/" + token);
          const progress = fine(said) ? parseProgress(said.body) : null;
          if (mine !== ticket.current || over) return;
          missed = progress ? 0 : missed + 1;
          if (progress) view = runFromSteps(progress.steps);
          silent = missed >= SILENT_AFTER;
          show();
        }
      };
      void follow();
      const outcome = await call("/api/analyst/agent-runs", {
        positions, from: comparison.from_edition, to: comparison.to_edition, comparison: comparison.comparison_key, progress: token,
      });
      over = true;
      if (mine !== ticket.current) return;
      if (fine(outcome) && isRun(outcome.body)) return setRun(settled(outcome.body, asked));
      const said = outcome.body as Partial<Problem> | undefined;
      const known = !fine(outcome) && typeof said?.title === "string";
      setRun({
        state: "failed", view: view.start ? { ...view, running: null, failed: true } : null, response: null, asked,
        title: known ? said.title! : outcome.status === 0 ? "Analyst-Dienst nicht erreichbar" : UNREADABLE_RUN,
        detail: known && typeof said.detail === "string" ? said.detail : null,
      });
    },
    [buildAnswer, comparison, health],
  );

  /** The stored run in place of a model call: from the API's committed files, finished at once. The answer beside it is built now. */
  const openStored = useCallback(
    async (selection: Selection) => {
      const mine = ++ticket.current;
      if (comparison) void buildAnswer(mine, comparison.comparison_key, selection.positions);
      const outcome = await call("/api/analyst/stored-runs/" + STORED.cell);
      if (mine !== ticket.current) return;
      const parsed = fine(outcome) ? parseStoredRun(outcome.body) : null;
      if (parsed?.served && parsed.path === "vergleich") return setRun(settled(parsed.served.run, new Date(parsed.served.run.created_at)));
      const title = !fine(outcome) ? problemTitle(outcome.status) : parsed && !parsed.served ? STATE_TEXTS[parsed.state] : RUN_UNREADABLE;
      setRun({ state: "failed", view: null, response: null, title, detail: null, asked: null });
    },
    [buildAnswer, comparison],
  );

  return { answer, run, ask, openStored, clear };
}

export const UNREADABLE_RUN = "Antwort des Modells nicht lesbar, sie wird nicht gezeigt";
