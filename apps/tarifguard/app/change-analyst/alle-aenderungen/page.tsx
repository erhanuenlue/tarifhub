"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";

import { AgentSearchView } from "@/components/analyst/AgentSearchView";
import { EvidenceAnswerView } from "@/components/analyst/EvidenceAnswerView";
import { AGENT_UNREADABLE, type AgentFacts, parseAgentFacts, SEARCH_WAYS, type SearchWay } from "@/lib/agent-search";
import { EvidenceSourceViewer } from "@/components/analyst/EvidenceSourceViewer";
import { GeneralChangePlace, GeneralChangeView } from "@/components/analyst/GeneralChangeView";
import { ListNotices } from "@/components/analyst/ListNotices";
import { OrderLine, OrderView } from "@/components/analyst/OrderView";
import { QuestionPicker } from "@/components/analyst/QuestionPicker";
import { ReadingNotesView } from "@/components/analyst/ReadingNotesView";
import { WhoWrites } from "@/components/analyst/WhoWrites";
import { type ComparisonInfo, longDate } from "@/lib/analyst";
import { type GeneralChange, type ListCheck, notComparedAll, parseListCheck } from "@/lib/list-check";
import { parseReadingNotes, type ReadingNotes } from "@/lib/reading-notes";
import { ORDER_UNREADABLE, ORDER_WAYS, type OrderFacts, type OrderWay, parseOrderFacts, sameContent } from "@/lib/evidence-order";
import {
  answersQuestion,
  type EvidenceAnswer,
  NOT_MEASURED,
  parseEvidenceAnswer,
  parseQuestionList,
  problemTitle,
  type QuestionList,
  replaces,
  SELECTIONS,
  type SourceRef,
  UNREADABLE,
  UNREADABLE_LIST,
} from "@/lib/evidence";

/**
 * «Alle 174 Änderungen», the whole page of the Change Analyst until 28 December 2026, which then moved here from /change-analyst
 * (ADR-013, note of that day). ?frage=<id of SELECTIONS> chooses that question and asks it once.
 *
 * Change Analyst (ADR-030; UC1 of Zwischenbericht 1, goal Z7): what changed between two editions
 * of the BAG Analysenliste, and what the BAG commentary says about it, answered as an evidence
 * answer (Belegantwort) that the Analyst API builds by code from stored, checked evidence. No model
 * writes any text of this page.
 *
 * The journey: the reader picks the prepared comparison and one of six questions, or below the button any changed
 * position of that comparison (QuestionPicker, the list from the API), and clicks "Fragen". The page goes to what came of it by
 * itself, once per question. A position number that is not among
 * them is looked up in the official files, no question is asked and no answer built (NumberLookup). The page asks for revision 1 (the base cards: values, texts, approved sentences) and
 * shows it at once, then asks for the simple search and shows revision 2 in its place, only if it
 * is the same answer with a higher revision. A new question discards the answer on screen, closes
 * the source drawer and drops every late response of an earlier one. A response that is not an
 * evidence answer to the question asked is never shown, only a fixed notice; a failed request shows
 * only the fixed title of its status.
 *
 * The search way: "Einfache Suche" (the default) runs the simple search, no model. "Agent" asks the
 * API for revision 2 beside the agent's search decision: a model (the API process's route, Claude
 * API or the local model; the page chooses none) decides whether to search the commentary again.
 * The page shows the answer of that response only if it is the same answer with a higher revision,
 * and the decision only as the facts lib/agent-search.ts parsed: IDs, counters, ranks, usage, cost
 * and fixed status texts, on the labelled AI surface. No word the model wrote reaches this page.
 * The order: "Feste Reihenfolge" (the default) is the code's. "Modell ordnet" asks, after the
 * search, for revision 3, in which a model may reorder the sentences of one position and role; the
 * page shows it only if it is the same answer with a higher revision and says exactly what the
 * answer on screen says (sameContent), and states the order's origin either way.
 * The reading notes: in another request of its own the page asks what the quoted sentences of the answer refer to, and shows it
 * below the answer (ReadingNotesView). The answer never waits for it, and without a readable response nothing stands there.
 * The two files of the list: once an answer is on screen, the page asks in a request of its own whether the BAG's Excel file and
 * its PDF say the same of the positions asked, and shows below the answer where they do not (ListNotices). The answer never waits
 * for it and nothing of it enters the answer. A request that fails says that nothing was compared. Below the list of positions
 * stands the one general change that belongs to no position (GeneralChangeView), only while the API finds it printed.
 * The comparison path where a model writes the answer is the separate, marked page
 * /change-analyst/vergleichsarm, linked below the form.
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

/** What the official files say of these numbers, and where the two of the later edition do not say the same; without a readable
 * response nothing was read and none was compared. */
async function checkList(comparison: string, positions: string[]): Promise<ListCheck> {
  const query = positions.map((p) => "position=" + encodeURIComponent(p)).join("&");
  const outcome = await call("/api/analyst/comparisons/" + comparison + "/list-check" + (query && "?" + query));
  const found = outcome.kind === "body" ? parseListCheck(outcome.body, comparison, positions) : null;
  return found ?? notComparedAll(comparison, positions);
}

/** The reading notes of an answer to these positions; "none" without a readable response. */
async function readNotes(comparison: string, positions: string[]): Promise<ReadingNotes | "none"> {
  const query = positions.map((p) => "position=" + encodeURIComponent(p)).join("&");
  const outcome = await call("/api/analyst/comparisons/" + comparison + "/reading-notes?" + query);
  return (outcome.kind === "body" ? parseReadingNotes(outcome.body, comparison, positions) : null) ?? "none";
}

const editions = (c: ComparisonInfo) => `${longDate(c.from_edition)} → ${longDate(c.to_edition)}`;

/** A comparison by its two editions; its short code follows only where another one in the list has the same two. */
const comparisonName = (c: ComparisonInfo, all: ComparisonInfo[]) =>
  editions(c) + (all.some((other) => other !== c && editions(other) === editions(c)) ? ` · ${c.comparison_key.slice(0, 8)}` : "");

type Phase = "idle" | "building" | "searching" | "ordering" | "done";

export default function ChangeAnalystPage() {
  const [comparisons, setComparisons] = useState<ComparisonInfo[] | null>(null);
  const [listFailure, setListFailure] = useState<string | null>(null);
  const [key, setKey] = useState("");
  const [choice, setChoice] = useState(SELECTIONS[0].id);
  // a position picked from the list of all changed ones; null while one of the six questions is chosen
  const [picked, setPicked] = useState<string | null>(null);
  const [list, setList] = useState<QuestionList | null>(null);
  const [listTitle, setListTitle] = useState<string | null>(null);
  const [answer, setAnswer] = useState<EvidenceAnswer | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [searchFailure, setSearchFailure] = useState<string | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [open, setOpen] = useState<SourceRef | null>(null);
  const [way, setWay] = useState<SearchWay>("einfach");
  const [facts, setFacts] = useState<AgentFacts | null>(null);
  const [asked, setAsked] = useState<SearchWay>("einfach");
  const [orderWay, setOrderWay] = useState<OrderWay>("fest");
  const [order, setOrder] = useState<OrderFacts | null>(null);
  const [orderFailure, setOrderFailure] = useState<string | null>(null);
  // where the two files of the list do not say the same of the answer's positions; null until that is known
  const [listCheck, setListCheck] = useState<ListCheck | null>(null);
  // what the quoted sentences of the answer refer to; null until that is known
  const [notes, setNotes] = useState<ReadingNotes | "none" | null>(null);
  const [general, setGeneral] = useState<GeneralChange | null>(null);
  // the question on screen (every click makes a new one) and the answer it shows
  const ticket = useRef(0);
  const shown = useRef<EvidenceAnswer | null>(null);
  const chosenKey = useRef(key);
  chosenKey.current = key;

  const result = useRef<HTMLDivElement>(null);
  const place = useRef<HTMLDivElement>(null);
  /** Draws what loads into the form above the answer: the list of positions and the general change. After a start of the API they can
   * come later than the answer. For someone who has gone past the start of that place to the answer, the page scrolls by what was added,
   * so the answer stays where it is read; for someone still at the form, with the answer at most in the lower half, nothing moves. */
  const above = useCallback((draw: () => void) => {
    const top = () => result.current?.getBoundingClientRect().top ?? 0;
    const before = top();
    const past = result.current !== null && before < window.innerHeight / 2 && (place.current?.getBoundingClientRect().top ?? 0) < 0;
    flushSync(draw);
    if (past && top() !== before) window.scrollBy(0, top() - before);
  }, []);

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

  useEffect(() => {
    if (!key) return;
    let live = true;
    setList(null);
    setListTitle(null);
    setPicked(null);
    call("/api/analyst/comparisons/" + key + "/questions").then((outcome) => {
      if (!live) return;
      const found = outcome.kind === "body" ? parseQuestionList(outcome.body) : null;
      above(() => {
        if (found && found.comparison_key === key) setList(found);
        else setListTitle(outcome.kind === "problem" ? problemTitle(outcome.status) : UNREADABLE_LIST);
      });
    });
    setGeneral(null);
    checkList(key, []).then((found) => {
      if (live && found.edition) above(() => setGeneral(found.general_change)); // one that failed says nothing of it, and a later one may have brought it
    });
    return () => {
      live = false;
    };
  }, [key, above]);

  /** The same check for positions of the comparison on screen. Every readable response says of the general change as well whether its
   * files still print it, so the page never shows one that is gone. */
  async function checkPositions(comparison: string, positions: string[]): Promise<ListCheck> {
    const found = await checkList(comparison, positions);
    if (found.edition && comparison === chosenKey.current) above(() => setGeneral(found.general_change));
    return found;
  }

  // Once per question: what came of it, the answer or why there is none, is brought into view. The later revisions keep the
  // answer's ID, and the notes and the check of the list are other states, so none of them scrolls. The focus stays where it was.
  const came = answer?.answer_id ?? failure;
  useEffect(() => {
    if (came) result.current?.scrollIntoView({ block: "start" });
  }, [came]);

  /** A listed position that is one of the six questions is that question. */
  function pick(position: string) {
    const prepared = SELECTIONS.find((s) => s.positions.length === 1 && s.positions[0] === position);
    if (prepared) setChoice(prepared.id);
    setPicked(prepared ? null : position);
  }

  // ?frage=<id>: that question, asked once as soon as a comparison is there
  const linked = useRef(false);
  useEffect(() => {
    if (!key || linked.current) return;
    linked.current = true;
    const named = SELECTIONS.find((s) => s.id === new URLSearchParams(window.location.search).get("frage"));
    if (!named) return;
    setChoice(named.id);
    void ask(named);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per page: a later comparison asks nothing by itself
  }, [key]);

  async function ask(named?: { positions: string[] }) {
    const selection = named ?? (picked ? { positions: [picked] } : SELECTIONS.find((s) => s.id === choice));
    if (!selection || !key) return;
    const mine = ++ticket.current;
    const comparison = key;
    const positions = selection.positions;
    const chosen = way;
    const ordering = orderWay;
    shown.current = null;
    setAnswer(null);
    setFacts(null);
    setOrder(null);
    setOrderFailure(null);
    setListCheck(null);
    setNotes(null);
    setAsked(chosen);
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
    void checkPositions(comparison, base.question.positions).then((found) => {
      if (mine === ticket.current) setListCheck(found);
    });
    void readNotes(comparison, base.question.positions).then((found) => {
      if (mine === ticket.current) setNotes(found);
    });
    if (base.search.state !== "ausstehend") {
      setPhase("done");
      return;
    }

    setPhase("searching");
    const step = chosen === "agent" ? "/agent" : "/search";
    const second = await postJson("/api/analyst/evidence-answers/" + base.answer_id + step, {});
    if (mine !== ticket.current) return;
    if (second.kind === "problem") {
      setSearchFailure(problemTitle(second.status));
    } else if (chosen === "agent") {
      const decided = parseAgentFacts(second.body);
      if (!decided || decided.answer_id !== base.answer_id || !answersQuestion(decided.answer, comparison, positions)) {
        setSearchFailure(AGENT_UNREADABLE);
      } else {
        if (replaces(shown.current, decided.answer)) {
          shown.current = decided.answer;
          setAnswer(decided.answer);
        }
        setFacts(decided);
      }
    } else {
      const next = parseEvidenceAnswer(second.body);
      if (!next || !answersQuestion(next, comparison, positions)) setSearchFailure(UNREADABLE);
      else if (replaces(shown.current, next)) {
        shown.current = next;
        setAnswer(next);
      }
    }
    if (ordering === "modell" && shown.current) {
      setPhase("ordering");
      const third = await postJson("/api/analyst/evidence-answers/" + base.answer_id + "/order", {});
      if (mine !== ticket.current) return;
      const before = shown.current;
      if (third.kind === "problem") {
        setOrderFailure(problemTitle(third.status));
      } else {
        const ordered = parseOrderFacts(third.body);
        if (
          !ordered ||
          ordered.answer_id !== base.answer_id ||
          !answersQuestion(ordered.answer, comparison, positions) ||
          !replaces(before, ordered.answer) ||
          !sameContent(before, ordered.answer)
        ) {
          setOrderFailure(ORDER_UNREADABLE);
        } else {
          shown.current = ordered.answer;
          setAnswer(ordered.answer);
          setOrder(ordered);
        }
      }
    }
    setPhase("done");
  }

  return (
    <div className="space-y-6" lang="de">
      <header className="space-y-1">
        <h1 className="text-xl font-semibold text-navy">Alle 174 Änderungen</h1>
        <p className="max-w-3xl text-sm leading-relaxed text-body">
          Die Analysenliste sagt, welche Laboranalysen die Grundversicherung bezahlt und wie viel ein Labor dafür
          höchstens verrechnen darf. Was hat sich zwischen zwei Fassungen geändert, und was sagt der Kommentar des
          Bundesamts für Gesundheit (BAG) dazu? Die Antwort zeigt die amtlichen Werte, die Texte beider Fassungen und
          freigegebene Sätze des Kommentars. Jeder Beleg öffnet sein Original an der markierten Stelle.
        </p>
      </header>

      <form
        className="grid gap-3 rounded-lg border border-line bg-card p-4 sm:grid-cols-[auto_1fr] sm:items-end"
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
                {comparisonName(c, comparisons ?? [])}
              </option>
            ))}
          </select>
        </label>
        <label className="min-w-0 space-y-1 text-sm">
          <span className="block text-xs font-medium text-muted">
            Frage: <span id="question-asks">Was hat sich geändert, und warum?</span>
          </span>
          <select
            value={picked ?? choice}
            onChange={(e) => {
              if (e.target.value === picked) return;
              setPicked(null);
              setChoice(e.target.value);
            }}
            aria-label="Frage"
            aria-describedby="question-asks"
            className="w-full rounded-md border border-line bg-card px-2 py-1.5 text-navy"
          >
            {picked ? <option value={picked}>{picked} (aus der Liste)</option> : null}
            {SELECTIONS.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
        <fieldset className="space-y-1 text-sm sm:col-span-2" data-testid="search-way">
          <legend className="block text-xs font-medium text-muted">Suchweg</legend>
          <div className="flex flex-wrap gap-4">
            {SEARCH_WAYS.map((w) => (
              <label key={w.id} className="inline-flex items-center gap-2 text-navy">
                <input
                  type="radio"
                  name="search-way"
                  value={w.id}
                  checked={way === w.id}
                  onChange={() => setWay(w.id)}
                  data-testid={"way-" + w.id}
                />
                {w.label}
              </label>
            ))}
          </div>
          <p className="text-xs text-muted">
            Einfache Suche: ohne Modell. Agent: ein Sprachmodell entscheidet, ob und mit welchen Suchwörtern im Kommentar
            nachgesucht wird; die Belegantwort bleibt dieselbe.
          </p>
          {picked ? (
            <p className="text-xs text-body" data-testid="not-measured">
              {NOT_MEASURED}
            </p>
          ) : null}
        </fieldset>
        <button
          type="submit"
          disabled={!key}
          data-testid="ask"
          className="sm:col-span-2 sm:justify-self-start rounded-md bg-blue px-8 py-2 text-sm font-medium text-white transition hover:bg-navy disabled:opacity-50"
        >
          Fragen
        </button>
        <div ref={place} className="min-w-0 sm:col-span-2">
          {list ? <QuestionPicker key={key} list={list} picked={picked} onPick={pick} onOpen={setOpen} lookUp={(position) => checkPositions(key, [position])} /> : null}
          {key && !list && !listTitle ? (
            <p className="text-sm text-muted" role="status" data-testid="picker-loading">
              Die Liste der geänderten Positionen wird geladen…
            </p>
          ) : null}
          {listTitle ? (
            <p className="text-sm text-body" data-testid="picker-failure" role="alert">
              Liste der geänderten Positionen: {listTitle}
            </p>
          ) : null}
          {general ? <GeneralChangeView key={"general-" + key} change={general} onOpen={setOpen} /> : key ? <GeneralChangePlace /> : null}
        </div>
        <fieldset className="space-y-1 text-sm sm:col-span-2" data-testid="order-way">
          <legend className="block text-xs font-medium text-muted">Reihenfolge</legend>
          <div className="flex flex-wrap gap-4">
            {ORDER_WAYS.map((w) => (
              <label key={w.id} className="inline-flex items-center gap-2 text-navy">
                <input
                  type="radio"
                  name="order-way"
                  value={w.id}
                  checked={orderWay === w.id}
                  onChange={() => setOrderWay(w.id)}
                  data-testid={"order-" + w.id}
                />
                {w.label}
              </label>
            ))}
          </div>
          <p className="text-xs text-muted">
            Modell ordnet: ein Sprachmodell darf nur die Reihenfolge der Kommentarsätze gleicher Position und Rolle ändern;
            jeder Inhalt bleibt Byte für Byte gleich.
          </p>
        </fieldset>
      </form>

      <p className="text-sm text-body" data-testid="comparison-link">
        Vergleichsweg, in dem ein Modell die Antwort schreibt (KI-Text, gekennzeichnet):{" "}
        <Link href="/change-analyst/vergleichsarm" className="text-blue underline underline-offset-2 hover:text-navy">
          Modell schreibt (Vergleichsweg)
        </Link>
      </p>
      <p className="text-sm text-body" data-testid="stored-link">
        Gespeicherte Vergleichsläufe vom 20. Dezember 2026 (gekennzeichnet, ohne Modellaufruf):{" "}
        <Link href="/change-analyst/gespeichert" className="text-blue underline underline-offset-2 hover:text-navy">
          Gespeicherte Läufe
        </Link>
      </p>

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
        <div ref={result} className="blocked scroll-mt-1 rounded-md px-4 py-3 text-sm" data-testid="answer-failure" role="alert">
          <p className="font-semibold">{failure}</p>
        </div>
      ) : null}

      {answer ? (
        // what arrives after the jump keeps its height up here, so the answer never moves while it is read
        <div ref={result} className="scroll-mt-1 space-y-2 [overflow-anchor:none]">
          <WhoWrites answer={answer} agent={asked !== "agent" ? null : (facts ?? (phase === "searching" ? "waiting" : "none"))} />
          <OrderLine facts={order} />
        </div>
      ) : null}
      {answer ? <EvidenceAnswerView answer={answer} onOpen={setOpen} /> : null}
      {answer && notes && notes !== "none" ? <ReadingNotesView notes={notes} answer={answer} onOpen={setOpen} /> : null}
      {answer && listCheck ? <ListNotices check={listCheck} onOpen={setOpen} /> : null}

      {phase === "searching" ? (
        <p className="text-sm text-body" role="status" data-testid="search-running">
          {asked === "agent" ? "Der Agent entscheidet über die Nachsuche…" : "Die einfache Suche läuft…"}
        </p>
      ) : null}
      {phase === "ordering" ? (
        <p className="text-sm text-body" role="status" data-testid="order-running">
          Das Modell ordnet die Kommentarsätze…
        </p>
      ) : null}
      {orderFailure ? (
        <p className="rounded-md bg-warning/10 px-3 py-2 text-sm text-body" data-testid="order-failure" role="alert">
          Reihenfolge: {orderFailure}
        </p>
      ) : null}
      {order ? <OrderView facts={order} /> : null}
      {facts ? <AgentSearchView facts={facts} mock={facts.answer.mode === "Mock"} /> : null}
      {searchFailure ? (
        <p className="rounded-md bg-warning/10 px-3 py-2 text-sm text-body" data-testid="search-failure" role="alert">
          Suche: {searchFailure}
        </p>
      ) : null}

      {open ? <EvidenceSourceViewer source={open} onClose={() => setOpen(null)} /> : null}
      <span hidden data-testid="answer-phase" data-phase={phase} />
      <span hidden data-testid="reading-notes-phase" data-phase={notes ? "done" : "open"} />
      <span hidden data-testid="list-check-phase" data-phase={listCheck ? "done" : "open"} />
    </div>
  );
}
