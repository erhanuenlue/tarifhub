"use client";

import { useEffect, useRef, useState } from "react";

import { EvidenceAnswerView } from "@/components/analyst/EvidenceAnswerView";
import { EvidenceSourceViewer } from "@/components/analyst/EvidenceSourceViewer";
import { type ComparisonInfo, longDate } from "@/lib/analyst";
import {
  answersQuestion,
  type EvidenceAnswer,
  parseEvidenceAnswer,
  problemTitle,
  replaces,
  SELECTIONS,
  type SourceRef,
  UNREADABLE,
} from "@/lib/evidence";

/**
 * Change Analyst (ADR-030; UC1 of Zwischenbericht 1, goal Z7): what changed between two editions
 * of the BAG Analysenliste, and what the BAG commentary says about it, answered as an evidence
 * answer (Belegantwort) that the Analyst API builds by code from stored, checked evidence. No model
 * writes any text of this page.
 *
 * The journey: the reader picks the prepared comparison and one of six questions and clicks
 * "Fragen". The page asks for revision 1 (the base cards: values, texts, approved sentences) and
 * shows it at once, then asks for the simple search and shows revision 2 in its place, only if it
 * is the same answer with a higher revision. A new question discards the answer on screen, closes
 * the source drawer and drops every late response of an earlier one. A response that is not an
 * evidence answer to the question asked is never shown, only a fixed notice; a failed request shows
 * only the fixed title of its status. The old answer path is the separate comparison page
 * /change-analyst/vergleichsarm, which this page does not link to.
 */

type Outcome = { kind: "body"; body: unknown } | { kind: "problem"; status: number };

async function call(url: string, init?: RequestInit): Promise<Outcome> {
  try {
    const res = await fetch(url, { cache: "no-store", ...init });
    if (!res.ok) return { kind: "problem", status: res.status };
    return { kind: "body", body: await res.json().catch(() => undefined) };
  } catch {
    return { kind: "problem", status: 0 };
  }
}

function postJson(url: string, body: unknown): Promise<Outcome> {
  return call(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
}

/** The stored current comparison: the first the API lists as current, else its first. */
function preferred(found: ComparisonInfo[]): string {
  return (found.find((c) => c.current !== false) ?? found[0])?.comparison_key ?? "";
}

type Phase = "idle" | "building" | "searching" | "done";

export default function ChangeAnalystPage() {
  const [comparisons, setComparisons] = useState<ComparisonInfo[] | null>(null);
  const [listFailure, setListFailure] = useState<string | null>(null);
  const [key, setKey] = useState("");
  const [choice, setChoice] = useState(SELECTIONS[0].id);
  const [answer, setAnswer] = useState<EvidenceAnswer | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [searchFailure, setSearchFailure] = useState<string | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [open, setOpen] = useState<SourceRef | null>(null);
  // the question on screen (every click makes a new one) and the answer it shows
  const ticket = useRef(0);
  const shown = useRef<EvidenceAnswer | null>(null);

  useEffect(() => {
    let live = true;
    call("/api/analyst/comparisons").then((outcome) => {
      if (!live) return;
      if (outcome.kind === "problem" || !Array.isArray(outcome.body)) {
        setComparisons([]);
        setListFailure(outcome.kind === "problem" ? problemTitle(outcome.status) : UNREADABLE);
        return;
      }
      const found = outcome.body as ComparisonInfo[];
      setComparisons(found);
      setKey(preferred(found));
    });
    return () => {
      live = false;
    };
  }, []);

  async function ask() {
    const selection = SELECTIONS.find((s) => s.id === choice);
    if (!selection || !key) return;
    const mine = ++ticket.current;
    const comparison = key;
    const positions = selection.positions;
    shown.current = null;
    setAnswer(null);
    setFailure(null);
    setSearchFailure(null);
    setOpen(null);
    setPhase("building");

    const first = await postJson("/api/analyst/evidence-answers", { comparison, positions });
    if (mine !== ticket.current) return;
    if (first.kind === "problem") {
      setFailure(problemTitle(first.status));
      setPhase("done");
      return;
    }
    const base = parseEvidenceAnswer(first.body);
    if (!base || !answersQuestion(base, comparison, positions)) {
      setFailure(UNREADABLE);
      setPhase("done");
      return;
    }
    shown.current = base;
    setAnswer(base);
    if (base.search.state !== "ausstehend") {
      setPhase("done");
      return;
    }

    setPhase("searching");
    const second = await postJson("/api/analyst/evidence-answers/" + base.answer_id + "/search", {});
    if (mine !== ticket.current) return;
    if (second.kind === "problem") {
      setSearchFailure(problemTitle(second.status));
    } else {
      const next = parseEvidenceAnswer(second.body);
      if (!next || !answersQuestion(next, comparison, positions)) setSearchFailure(UNREADABLE);
      else if (replaces(shown.current, next)) {
        shown.current = next;
        setAnswer(next);
      }
    }
    setPhase("done");
  }

  return (
    <div className="space-y-6" lang="de">
      <header className="space-y-1">
        <h1 className="text-xl font-semibold text-navy">Change Analyst</h1>
        <p className="max-w-3xl text-sm leading-relaxed text-body">
          Was hat sich zwischen zwei Fassungen der Analysenliste geändert, und was sagt der Kommentar des BAG dazu?
          Die Belegantwort wird ohne Sprachmodell aus gespeicherten, geprüften Belegen gebaut: die amtlichen Werte,
          die Texte beider Listenfassungen und freigegebene Sätze des Kommentars. Jeder Beleg öffnet sein Original an
          der markierten Stelle.
        </p>
      </header>

      <form
        className="grid gap-3 rounded-lg border border-line bg-card p-4 sm:grid-cols-[1fr_auto_auto] sm:items-end"
        onSubmit={(event) => {
          event.preventDefault();
          void ask();
        }}
        data-testid="question-form"
      >
        <label className="space-y-1 text-sm">
          <span className="block text-xs font-medium text-muted">Vorbereiteter Vergleich</span>
          <select
            value={key}
            onChange={(e) => setKey(e.target.value)}
            aria-label="Vorbereiteter Vergleich"
            disabled={!comparisons?.length}
            className="w-full rounded-md border border-line bg-card px-2 py-1.5 text-navy"
          >
            {(comparisons ?? []).map((c) => (
              <option key={c.comparison_key} value={c.comparison_key}>
                {longDate(c.from_edition)} → {longDate(c.to_edition)} · {c.comparison_key.slice(0, 8)}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-sm">
          <span className="block text-xs font-medium text-muted">Frage</span>
          <select
            value={choice}
            onChange={(e) => setChoice(e.target.value)}
            aria-label="Frage"
            className="rounded-md border border-line bg-card px-2 py-1.5 font-mono text-navy"
          >
            {SELECTIONS.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
        <button
          type="submit"
          disabled={!key}
          data-testid="ask"
          className="rounded-md bg-blue px-4 py-2 text-sm font-medium text-white transition hover:bg-navy disabled:opacity-50"
        >
          Fragen
        </button>
      </form>

      {comparisons !== null && comparisons.length === 0 ? (
        <p className="text-sm text-body" data-testid="no-comparison">
          {listFailure ?? "Noch kein vorbereiteter Vergleich gespeichert."}
        </p>
      ) : null}

      {phase === "building" ? (
        <p className="text-sm text-body" role="status" data-testid="answer-building">
          Die Antwort wird aus den gespeicherten Belegen gebaut…
        </p>
      ) : null}

      {failure ? (
        <div className="blocked rounded-md px-4 py-3 text-sm" data-testid="answer-failure" role="alert">
          <p className="font-semibold">{failure}</p>
        </div>
      ) : null}

      {answer ? <EvidenceAnswerView answer={answer} onOpen={setOpen} /> : null}

      {phase === "searching" ? (
        <p className="text-sm text-body" role="status" data-testid="search-running">
          Die einfache Suche läuft…
        </p>
      ) : null}
      {searchFailure ? (
        <p className="rounded-md bg-warning/10 px-3 py-2 text-sm text-body" data-testid="search-failure" role="alert">
          Suche: {searchFailure}
        </p>
      ) : null}

      {open ? <EvidenceSourceViewer source={open} onClose={() => setOpen(null)} /> : null}
      <span hidden data-testid="answer-phase" data-phase={phase} />
    </div>
  );
}
