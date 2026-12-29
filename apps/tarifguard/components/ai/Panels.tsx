"use client";

import { type KeyboardEvent, type ReactNode, useEffect, useRef } from "react";

import { FOCUS } from "@/components/ai/Frame";
import { costOf } from "@/lib/ai-run";
import { checkModelsOf } from "@/lib/ai-stored";
import { inWords, listed, seconds } from "@/lib/ai-words";
import type { AgentRunResponse } from "@/lib/analyst";
import rules from "@/lib/model-rules.json";

/** The window that slides in from the right: focus goes in, stays in, and returns; Escape closes it. */
export function SidePanel({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const box = useRef<HTMLElement>(null);
  const close = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    close.current?.focus();
    return () => before?.focus?.();
  }, []);
  function key(event: KeyboardEvent) {
    if (event.key === "Escape") return onClose();
    if (event.key !== "Tab") return;
    const all = Array.from(box.current?.querySelectorAll<HTMLElement>("button, a[href], [tabindex='0']") ?? []);
    const [first, last] = [all[0], all[all.length - 1]];
    if (event.shiftKey ? document.activeElement === first : document.activeElement === last) {
      event.preventDefault();
      (event.shiftKey ? last : first)?.focus();
    }
  }
  return (
    <div className="fixed inset-0 z-30 wide:absolute" onClick={onClose} onKeyDown={key}>
      <aside
        ref={box}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        data-testid="side-panel"
        onClick={(e) => e.stopPropagation()}
        className="ai-slide absolute inset-y-0 right-0 w-full max-w-[680px] overflow-y-auto border-l border-line bg-card px-5 pb-5 pt-[26px] shadow-[-30px_0_60px_rgba(12,74,110,.10)] wide:pl-10 wide:pr-16"
      >
        <div className="flex items-baseline justify-between gap-4">
          <h2 className="text-2xl font-semibold leading-8 tracking-[-0.02em] text-navy">{title}</h2>
          <button ref={close} type="button" onClick={onClose} className={"font-semibold text-blue hover:text-navy " + FOCUS}>
            Schliessen
          </button>
        </div>
        {children}
      </aside>
    </div>
  );
}

const H4 = "mt-[22px] text-[17px] font-semibold leading-6 text-navy";
const PRE = "mt-2 whitespace-pre-wrap rounded-lg bg-sky/5 px-5 py-[18px] font-mono text-sm leading-[22px] text-body [overflow-wrap:anywhere]";

/** «Was das Modell bekommt»: the rules word for word (lib/model-rules.json, held to the code by a test), and, once the run is
 * over, the question and what code said beside it, whole and verbatim from the response. */
export function GivenPanel({ sent, onClose }: { sent: { question: string; facts: string } | null; onClose: () => void }) {
  return (
    <SidePanel title="Was das Modell bekommt" onClose={onClose}>
      <h3 className={H4}>Regeln</h3>
      <p className="mt-1 text-base leading-6 text-body">Wörtlich aus dem Code, hier gekürzt. Sie stehen auf Englisch, der Entwurf kommt auf Deutsch.</p>
      <pre className={PRE} lang="en" data-testid="given-rules">{rules.rules.map((r) => r.text).join("\n\n")}</pre>
      <p className="mt-4 text-base leading-6 text-body">
        Werkzeug <code className="font-mono text-[13px]">{rules.tool}</code>, höchstens {inWords(rules.searches)} Suchen und {inWords(rules.passages)} Stellen
      </p>
      {sent ? (
        <>
          <h3 className={H4}>Frage</h3>
          <p className="mt-1 text-base leading-6 text-body" data-testid="given-question">{sent.question}</p>
          <h3 className={H4}>Angaben von Code zu dieser Frage</h3>
          <pre className={PRE} data-testid="given-facts">{sent.facts}</pre>
        </>
      ) : null}
    </SidePanel>
  );
}

const DASH = "–";
const thousands = (n: number) => String(n).replace(/\B(?=(\d{3})+$)/g, "'");
const usd = (n: number) => n.toFixed(3);

interface TraceRow {
  name: string;
  model: string;
  tokens: string;
  time: string;
  cost: string;
}

/** One row per call of the model and one per check, from the response. Who checked is named only where the run's committed record
 * names it (lib/ai-stored.ts); else the row says how many models it were. What a run did not record is a dash. */
export function traceRows(run: AgentRunResponse): TraceRow[] {
  const calls = run.calls.map((c): TraceRow => {
    const [input, output] = [c.usage?.input_tokens, c.usage?.output_tokens];
    return {
      name: c.stop_reason === "tool_use" ? "Agent entscheidet und sucht" : c.stop_reason === "end_turn" ? "Entwurf schreiben" : "Aufruf ohne Entwurf",
      model: run.provider.model,
      tokens: input === undefined || output === undefined ? DASH : `${thousands(input)} / ${thousands(output)}`,
      time: DASH,
      cost: usd(c.cost_usd),
    };
  });
  const known = checkModelsOf(run.run_id);
  const { source_check: first, second_check: second, position_check: third } = run.verification;
  const checks: TraceRow[] = [];
  const time = (s: number | null) => (s === null ? DASH : s.toFixed(1) + " s");
  const cost = (c: number | null) => (c === null ? DASH : usd(c));
  if (first?.status === "ran" || first?.status === "failed")
    checks.push({
      name: "Erste Prüfung, je Aussage",
      model: known ? listed(known.first) : first.judges === 1 ? "ein Prüfmodell" : `${inWords(first.judges)} Prüfmodelle`,
      tokens: DASH, time: time(first.latency_s), cost: cost(first.cost_usd),
    });
  if (second?.status === "ran" || second?.status === "failed")
    checks.push({ name: second.mode === "shadow" ? "Zweite Prüfung, nur zur Beobachtung" : "Zweite Prüfung, je Aussage", model: known ? listed(known.second) : "ein Prüfmodell", tokens: DASH, time: time(second.latency_s), cost: cost(second.cost_usd) });
  if (third?.status === "ran" || third?.status === "failed")
    checks.push({ name: "Dritte Prüfung, gefragte Position", model: "ein Prüfmodell", tokens: DASH, time: time(third.latency_s), cost: cost(third.cost_usd) });
  return [...calls, ...checks];
}

/** «Trace und Kosten» of one run. */
export function TracePanel({ run, of, onClose }: { run: AgentRunResponse; of: string; onClose: () => void }) {
  const rows = traceRows(run);
  const N = "py-[11px] pl-3 text-right font-mono text-[15px] tracking-[-0.02em] text-navy whitespace-nowrap";
  const TH = "pb-2 pl-3 text-right text-sm font-normal";
  return (
    <SidePanel title="Trace und Kosten" onClose={onClose}>
      <p className="mt-1.5 text-base leading-6 text-body">
        {of}, {seconds(run.elapsed_ms)}
      </p>
      <table className="mt-[22px] w-full border-collapse text-base leading-6 text-body" data-testid="trace">
        <thead>
          <tr className="border-b border-navy text-left text-sm">
            <th className="pb-2 font-normal">Aufruf</th>
            <th className={TH}>Tokens ein / aus</th>
            <th className={TH}>Dauer</th>
            <th className={TH}>USD</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-line align-top" data-testid="trace-row">
              <td className="py-[11px]">
                {r.name}
                <span className="block break-words text-sm leading-5">{r.model}</span>
              </td>
              <td className={N}>{r.tokens}</td>
              <td className={N}>{r.time}</td>
              <td className={N}>{r.cost}</td>
            </tr>
          ))}
          <tr className="align-top font-semibold text-navy" data-testid="trace-total">
            <td className="py-[11px]">Zusammen</td>
            <td />
            <td className={N}>{(run.elapsed_ms / 1000).toFixed(1)} s</td>
            <td className={N}>{costOf(run).toFixed(2)}</td>
          </tr>
        </tbody>
      </table>
      {rows.some((r) => [r.tokens, r.time, r.cost].includes(DASH)) ? (
        <p className="mt-3.5 text-sm leading-[21px] text-body">Ein Strich heisst: In diesem Lauf nicht gespeichert.</p>
      ) : null}
    </SidePanel>
  );
}
