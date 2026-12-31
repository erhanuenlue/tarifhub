"use client";

import { Fragment, type ReactNode, useEffect, useMemo, useRef, useState } from "react";

import { AnswerStage, FROM_CODE } from "@/components/ai/AnswerStage";
import { Chooser } from "@/components/ai/Chooser";
import { AgentColumn, CheckingColumn, DraftColumn, PassageDetail, SearchColumn, StatementDetail, WordsDetail } from "@/components/ai/Column";
import { Announce, FOCUS, Footer, Head, LEAD_LINK, LINK, Rail, type Tile } from "@/components/ai/Frame";
import { GivenPanel, TracePanel } from "@/components/ai/Panels";
import { MOST_STATEMENTS, type Pick, Picture } from "@/components/ai/Picture";
import { type CodeAnswer, type ModelRun, STORED } from "@/components/ai/useQuestion";
import { EvidenceSourceViewer } from "@/components/analyst/EvidenceSourceViewer";
import { SourceViewer } from "@/components/analyst/SourceViewer";
import { type AnswerExcerpt, excerptOf } from "@/lib/ai-answer";
import type { Health } from "@/lib/ai-health";
import { costOf, firstStatement, linesOf, originOf, passagesOf, reasonGap, type RunView, shownWithFound } from "@/lib/ai-run";
import {
  AGAIN, agentHeadline, askedPositions, checkedHeadline, checkers, checkingHeadline, codeFinds, dollars, draftHeadline, ENOUGH, inWords, missingReasons, modelPlace,
  NONE_LEFT, NOT_RUN, reads, restsOnSearch, searchHeadline, seconds, whoAnswers, WRITING,
} from "@/lib/ai-words";
import { AMOUNT_NOTE, type Anchor, type ComparisonInfo, longDate } from "@/lib/analyst";
import type { Selection, SourceRef } from "@/lib/evidence";
import { MEASURED } from "@/lib/measurements";
import rules from "@/lib/model-rules.json";
import { WHY_PANEL } from "@/lib/why-panel";

type StageId = "suche" | "agent" | "entwurf" | "pruefung" | "antwort";
const STEPS: { id: StageId; name: string; term: string; by: string; look: Tile["look"] }[] = [
  { id: "suche", name: "Suche", term: "Retrieval", by: "Code", look: "code" },
  { id: "agent", name: "Agent", term: "Tool Use nach ReAct", by: "Sprachmodell", look: "model" },
  { id: "entwurf", name: "Entwurf", term: "Generation", by: "Sprachmodell", look: "model" },
  { id: "pruefung", name: "Prüfung", term: "LLM-as-a-Judge", by: "Prüfmodelle", look: "model" },
  { id: "antwort", name: "Antwort", term: "Ohne Sprachmodell", by: "Code", look: "code" },
];
const ORDER = STEPS.map((s) => s.id);
const HEADLINE = "text-[22px] font-semibold leading-8 tracking-[-0.02em] text-navy wide:text-[26px]";
const NONE = "Noch kein vorbereiteter Vergleich gespeichert.";
/** How long the lines draw themselves before the check opens on its statement. */
const DRAWN_MS = 2000;

const viewOf = (run: ModelRun): RunView | null => ("view" in run ? run.view : null);

/** What each step's tile says beside its name. */
function notes(run: ModelRun, answer: CodeAnswer, excerpt: AnswerExcerpt | null): Record<StageId, { note: string; state?: Tile["state"] }> {
  const by = Object.fromEntries(STEPS.map((s) => [s.id, { note: s.by }])) as Record<StageId, { note: string; state?: Tile["state"] }>;
  if (excerpt) by.antwort = { note: excerpt.approved ? "freigegeben" : "nur Werte" };
  if (answer.state === "failed" || excerpt?.empty) by.antwort = { note: "nicht verfügbar" };
  if (run.state === "none") return by;
  const not = { note: "nicht gelaufen" };
  const view = viewOf(run);
  if (!view) return { ...by, suche: not, agent: not, entwurf: not, pruefung: not };

  const wait = run.state === "running" ? { note: "wartet", state: "waiting" as const } : not;
  const at = view.running ? ORDER.indexOf(view.running) : 4;
  const past = (id: StageId) => at > ORDER.indexOf(id);
  const now = (note: string) => ({ note, state: "running" as const });
  const found = `${view.start?.length ?? 0} ${view.start?.length === 1 ? "Stelle" : "Stellen"}`;
  const drafted = view.written ? `${view.written} ${view.written === 1 ? "Aussage" : "Aussagen"}` : "kein Entwurf";
  return {
    ...by,
    suche: past("suche") ? (view.start ? { note: found } : not)
      : now(view.held === "waiting" ? "wartet auf früheren Lauf" : view.held === "loading" ? "lädt Suchmodell …" : "sucht …"),
    agent: past("agent") ? (view.start ? agentNote(view) : not) : at === 1 ? now("liest …") : wait,
    entwurf: past("entwurf") ? (view.start ? { note: drafted } : not) : at === 2 ? now("schreibt …") : wait,
    pruefung: view.statements ? { note: `${view.statements.filter((s) => s.released).length} von ${view.statements.length}` } : at === 3 ? now("liest nach …") : wait,
  };
}

/** What the model decided; a run that ended without a decision claims none. */
function agentNote(view: RunView): { note: string } {
  if (view.searches.length) return { note: "sucht weiter" };
  if (view.running === null && view.chose !== "chose") return { note: view.chose === "unknown" ? "kein Entscheid" : "nicht gelaufen" };
  return { note: view.couldSearch ? "reicht aus" : "keine Suche frei" };
}

/** Which stage opens by itself: the one the run has reached, and at its end the check. */
function follows(run: ModelRun): StageId | null {
  if (run.state === "none") return null;
  if (run.state === "off") return "antwort";
  if (run.state === "failed") return "entwurf";
  if (run.state === "over") return run.origin === "GESPEICHERT" ? "suche" : "pruefung";
  return run.view.running === "entwurf" ? "agent" : (run.view.running ?? "suche");
}

/**
 * The view «Frage»: the question, its five steps, and one stage. The stage follows the server until the reader clicks a tile; from
 * then on it stays there until the next question. Everything a model wrote stands on the picture's column under its label, and only
 * once the whole gate is through; the stage «Antwort» holds the answer of code alone.
 */
export function QuestionView({
  health,
  comparison,
  missing,
  selection,
  onSelect,
  answer,
  run,
  onAsk,
  onStored,
  wide,
  go,
}: {
  health: Health | null;
  comparison: ComparisonInfo | null;
  /** Why there is no comparison to ask about; null while it is there or still unknown. */
  missing: string | null;
  selection: Selection;
  onSelect: (s: Selection) => void;
  answer: CodeAnswer;
  run: ModelRun;
  onAsk: () => void;
  onStored: () => void;
  wide: boolean;
  /** To a step of another view. */
  go: (view: "vorbereitung" | "messung", step: string) => void;
}) {
  const [clicked, setClicked] = useState<StageId | null>(null);
  const [pick, setPick] = useState<Pick | null>(null);
  const [panel, setPanel] = useState<"given" | "trace" | null>(null);
  const [original, setOriginal] = useState<{ anchor: Anchor } | { source: SourceRef } | null>(null);
  // a run that has just ended: its lines draw themselves once, then the check opens on its statement
  const [drawing, setDrawing] = useState(false);
  const before = useRef<ModelRun["state"]>(run.state);
  const view = viewOf(run);
  const stage = clicked ?? follows(run);

  useEffect(() => {
    const was = before.current;
    before.current = run.state;
    if (run.state === "none" || (was !== "running" && run.state === "running")) {
      setClicked(null);
      setPick(null);
      setPanel(null);
      setDrawing(false);
    }
    if (was !== "running" || run.state !== "over") return undefined;
    setDrawing(true);
    const done = setTimeout(() => setDrawing(false), DRAWN_MS);
    return () => clearTimeout(done);
  }, [run.state]);

  const excerpt = useMemo(() => (answer.state === "ready" ? excerptOf(answer.answer, selection.positions) : null), [answer, selection]);
  const said = notes(run, answer, excerpt);
  const reached = view?.running ? ORDER.indexOf(view.running) : 4;
  const hop = useHop(run, reached);
  const tiles: Tile[] = STEPS.map((s, i) => ({
    ...s,
    ...said[s.id],
    hop: hop === i,
    answer: s.id === "antwort",
    disabled: s.id === "antwort" ? answer.state === "none" : run.state === "none" || said[s.id].state === "waiting",
  }));

  function choose(id: string) {
    setClicked(id as StageId);
    setPick(null);
    setDrawing(false);
  }
  /** A second click closes a passage or the box; a number opens the check. */
  function choosePart(next: Pick) {
    setDrawing(false);
    if ("statement" in next) {
      setClicked("pruefung");
      return setPick(next);
    }
    setPick((now) => (JSON.stringify(now) === JSON.stringify(next) ? null : next));
  }

  const running = run.state === "running";
  const asked = askedPositions(selection);
  const edition = comparison?.to_edition ?? null;
  const response = "response" in run ? run.response : null;
  const sent = response?.evidence?.facts ? { question: response.question || response.evidence.question, facts: response.evidence.facts } : null;
  const storedLink = selection.id === STORED.selection && (run.state === "none" || run.state === "off" || run.state === "failed");
  const stored = storedLink ? (
    <button type="button" onClick={onStored} className={"text-base " + LEAD_LINK} data-testid="open-stored">
      Früheren Lauf ansehen, ohne Modellaufruf
    </button>
  ) : null;

  return (
    <>
      <Head
        title={<Chooser selection={selection} onChoose={onSelect} locked={running} />}
        about={
          <span data-testid="question-about">
            {asked.map((p, i) => (
              <span key={p.position}>
                {i ? " und " : ""}
                {p.name} <span className="font-mono text-[15px] font-semibold text-navy">{p.position}</span>
              </span>
            ))}
            {edition ? `, ${longDate(edition)}` : ""}
          </span>
        }
      >
        <span className="flex items-center gap-2.5 text-[15px] text-body wide:max-xl:gap-1.5" data-testid="who-answers">
          {health ? <i aria-hidden className="h-[17px] w-[26px] flex-none rounded-[5px] border-2 border-dashed border-body" /> : null}
          {/* beside the question the words break once where there is little room; the local model's are the longest and always do */}
          <span className={"leading-5 " + (health?.route === "local" ? "wide:w-min" : "wide:max-xl:w-min")}>
            {whoAnswers(health).split(/(?<=,) | (?=eingerichtet)/).map((part, i) => (
              <Fragment key={part}>{i ? " " : ""}<span className="whitespace-nowrap">{part}</span></Fragment>
            ))}
          </span>
        </span>
        <button
          type="button"
          onClick={onAsk}
          disabled={running || !comparison || !health}
          data-testid="ask"
          className={"h-12 min-w-[132px] rounded-[10px] px-7 text-center text-lg font-semibold " + FOCUS + " " + (running ? "bg-sky-tint text-navy" : "bg-navy text-white disabled:opacity-50")}
        >
          {running ? <span className="font-mono" data-testid="seconds">{Math.floor(run.elapsedMs / 1000)} s</span> : "Fragen"}
        </button>
      </Head>
      <Rail tiles={tiles} chosen={stage} onChoose={choose} arrows label="Schritte" />
      <section className="relative mt-7 min-w-0 wide:mt-6" data-testid="stage" data-stage={stage ?? "none"} aria-label={STEPS.find((s) => s.id === stage)?.name ?? "Bühne"}>
        {missing ? (
          <p className="mb-6 text-base leading-6 text-body" data-testid="no-comparison">
            {missing}{" "}
            {missing === NONE ? (
              <a href="/change-analyst/vergleichsarm" className={LINK} data-testid="to-import">
                Zum Import
              </a>
            ) : null}
          </p>
        ) : null}
        {stage === null ? <Idle stored={stored} /> : stage === "antwort" ? <Answer answer={answer} selection={selection} stored={stored} off={run.state === "off"} onOpen={(source) => setOriginal({ source })} /> : (
          <Stage
            answer={answer}
            stage={stage}
            run={run}
            positions={selection.positions}
            health={health}
            comparison={comparison}
            pick={pick ?? (stage === "pruefung" && view?.statements && !drawing ? toStatement(firstStatement(view.statements, selection.positions)) : null)}
            opened={pick}
            drawing={drawing}
            stacked={!wide || (view?.written ?? 0) > MOST_STATEMENTS}
            sent={sent}
            stored={stored}
            onPart={choosePart}
            onPassage={(id) => setPick({ passage: id })}
            onOpen={(anchor) => setOriginal({ anchor })}
            onPanel={() => setPanel("given")}
            go={go}
          />
        )}
      </section>
      <Announce>{announcement(run, said)}</Announce>
      <Footer>
        <FooterWords stage={stage} run={run} mock={health?.mock === true} onTrace={() => setPanel("trace")} />
      </Footer>
      {panel === "given" ? <GivenPanel sent={sent} onClose={() => setPanel(null)} /> : null}
      {panel === "trace" && response ? <TracePanel run={response} of={runOf(run)} onClose={() => setPanel(null)} /> : null}
      {original ? (
        "anchor" in original ? <SourceViewer anchor={original.anchor} onClose={() => setOriginal(null)} /> : <EvidenceSourceViewer source={original.source} onClose={() => setOriginal(null)} />
      ) : null}
    </>
  );
}

const toStatement = (n: number | null): Pick | null => (n === null ? null : { statement: n });

/** The tile a point hops to: the one that has just begun, for as long as the hop takes. */
function useHop(run: ModelRun, reached: number): number | null {
  const [hop, setHop] = useState<number | null>(null);
  const last = useRef(reached);
  const running = run.state === "running";
  useEffect(() => {
    const from = last.current;
    last.current = running ? reached : 0;
    if (!running || reached <= from || reached > 3) return undefined;
    setHop(reached);
    const done = setTimeout(() => setHop(null), 700);
    return () => clearTimeout(done);
  }, [running, reached]);
  return running ? hop : null;
}

/** What a screen reader hears: each finished step once, never the seconds. */
function announcement(run: ModelRun, said: ReturnType<typeof notes>): string {
  if (run.state === "off") return `Antwort: ${said.antwort.note}`;
  if (run.state === "failed") return run.title;
  if (run.state === "over") return `Prüfung: ${said.pruefung.note}`;
  if (run.state !== "running") return "";
  const done = STEPS.slice(0, 4).filter((s) => said[s.id].state === undefined);
  const last = done[done.length - 1];
  return last ? `${last.name}: ${said[last.id].note}` : "";
}

function Idle({ stored }: { stored: ReactNode }) {
  const B = "font-semibold text-navy";
  const texts = [
    <>Code und ein <b className={B}>Suchmodell</b> suchen passende Stellen beim BAG.</>,
    <>Ein <b className={B}>Sprachmodell</b> liest sie. Reicht das nicht, sucht es weiter.</>,
    <>Es schreibt Aussagen und nennt die <b className={B}>Fundstelle</b>.</>,
    <>Andere Modelle lesen nach. Was sie nicht bestätigen, <b className={B}>fällt weg</b>.</>,
    <>Code baut sie aus Sätzen, die ein <b className={B}>Mensch</b> freigegeben hat. Nur sie gilt.</>,
  ];
  return (
    <div data-testid="stage-idle">
      <ol className="mt-1 grid gap-4 text-lg leading-[27px] text-body wide:flex wide:gap-0">
        {texts.map((text, i) => (
          <li key={i} className={"wide:flex-1 " + (i === 3 ? "wide:mr-[30px] xl:mr-[45px]" : i < 3 ? "wide:mr-5 xl:mr-8" : "")}>
            {text}
          </li>
        ))}
      </ol>
      {stored ? <p className="mt-10 wide:mt-16">{stored}</p> : null}
    </div>
  );
}

function Answer({ answer, selection, stored, off, onOpen }: { answer: CodeAnswer; selection: Selection; stored: ReactNode; off: boolean; onOpen: (s: SourceRef) => void }) {
  if (answer.state === "ready")
    return (
      <>
        <AnswerStage answer={answer.answer} selection={selection} onOpen={onOpen} />
        {off && stored ? <p className="mt-4">{stored}</p> : null}
      </>
    );
  return (
    <div data-testid="stage-antwort" className="text-[15px] leading-[22px] text-body">
      <p>{FROM_CODE}</p>
      <h2 className={"mt-1 " + HEADLINE} data-testid={answer.state === "failed" ? "answer-failure" : "answer-building"}>
        {answer.state === "failed" ? answer.title : "Die Antwort wird aus den gespeicherten Belegen gebaut…"}
      </h2>
    </div>
  );
}

/** One of the four steps around the run: a headline, a line below it, and the picture with its column. */
function Stage({
  answer, stage, run, positions, health, comparison, pick, opened, drawing, stacked, sent, stored, onPart, onPassage, onOpen, onPanel, go,
}: {
  answer: CodeAnswer;
  stage: Exclude<StageId, "antwort">;
  run: ModelRun;
  positions: string[];
  health: Health | null;
  comparison: ComparisonInfo | null;
  /** What is lit, and what the reader opened. */
  pick: Pick | null;
  opened: Pick | null;
  drawing: boolean;
  stacked: boolean;
  sent: { question: string; facts: string } | null;
  stored: ReactNode;
  onPart: (pick: Pick) => void;
  onPassage: (id: string) => void;
  onOpen: (a: Anchor) => void;
  onPanel: () => void;
  go: (view: "vorbereitung" | "messung", step: string) => void;
}) {
  const view = viewOf(run);
  if (!view)
    return (
      <div data-testid="not-run">
        <h2 className={HEADLINE}>{run.state === "failed" ? run.title : NOT_RUN}</h2>
        {run.state === "failed" && run.detail ? <p className="mt-1 text-base leading-6 text-body">{run.detail}</p> : null}
        {stored ? <p className="mt-8">{stored}</p> : null}
      </div>
    );
  const { headline, lead, noted } = words({ stage, run, view, positions, health, stacked, toMeasured: () => go("messung", "entwurf") });
  const failure = run.state === "failed" && (stage === "entwurf" || stage === "pruefung" || (stage === "agent" && view.chose !== "chose")) ? run : null;
  const passage = pick && "passage" in pick ? passagesOf(view).find((p) => p.passage_id === pick.passage) : undefined;
  const statement = view.statements?.find((s) => s.number === (pick && "statement" in pick ? pick.statement : firstStatement(view.statements ?? [], positions)));
  const documents = comparison?.summary?.index?.coverage?.documents ?? [];
  const searchable = documents.find((d) => d.role === "kommentar" && d.edition === comparison?.to_edition)?.passages ?? null;
  const column = passage ? <PassageDetail passage={passage} view={view} positions={positions} onOpen={onOpen} />
    : pick && "words" in pick ? <WordsDetail view={view} />
    : stage === "suche" ? <SearchColumn searchable={searchable} view={view} edition={comparison?.to_edition ?? passagesOf(view)[0]?.edition ?? ""} />
    : stage === "agent" ? (view.running === "agent" && !view.searches.length ? null
        : <AgentColumn limits={rules} onPanel={onPanel} onVectors={() => go("vorbereitung", "vektoren")} onMeasured={() => go("messung", "agent")} />)
    : stage === "entwurf" || failure ? <DraftColumn view={view} sent={sent} onPanel={onPanel} />
    : statement ? <StatementDetail statement={statement} onPassage={onPassage} onOpen={onOpen} />
    : <CheckingColumn replies={view.replies} />;
  // a notice of the service or the note takes a second line; the page moves closer together and still fits the window
  const note = noted && !failure;
  const missing = stage === "pruefung" && !failure && view.statements && answer.state === "ready" ? missingReasons(reasonGap(answer.answer, view.statements)) : null;
  const long = note || (failure ? (failure.detail ?? "").length + (stored ? 40 : 0) : typeof lead === "string" ? lead.length : 0) > 145;
  return (
    <div data-testid={"stage-" + stage} className={long ? "wide:-mt-2.5" : ""}>
      <div className="flex flex-wrap items-baseline justify-between gap-x-6">
        <h2 className={HEADLINE} data-testid="headline">{failure ? failure.title : headline}</h2>
        {missing ? <p className="text-[15px] leading-[22px] text-navy" data-testid="missing-reasons">{missing}</p> : null}
      </div>
      <p className={"mt-0.5 min-h-6 text-base text-body " + (long ? "leading-6 wide:min-h-5 wide:leading-5" : "leading-6")} data-testid="lead">
        {failure ? <>{failure.detail ? failure.detail + " " : null}{stored}</> : lead}
      </p>
      {note ? <p className="mt-1 text-[15px] leading-[22px] text-body wide:mt-0 wide:leading-5" data-testid="amount-note">{AMOUNT_NOTE}</p> : null}
      <div className={long ? "wide:-mt-1.5" : ""}>
        <Picture view={view} stage={stage} chosen={opened ?? pick} onChoose={onPart} stacked={stacked} draw={drawing}>
          {column}
        </Picture>
      </div>
    </div>
  );
}

/** Of all statements that had passed both checks, those the author judged as not fully supported (lib/why-panel.json). */
const NOT_FULL = WHY_PANEL.pair_b.teilweise + WHY_PANEL.pair_b.nicht_belegt;

/** Headline and line below it of one step, from what is known of the run, and whether AMOUNT_NOTE belongs to it: at a draft, and
 * at released statements that a passage carries. Without the check models only what code confirmed at the amendment is shown. */
function words({ stage, run, view, positions, health, stacked, toMeasured }: {
  stage: Exclude<StageId, "antwort">; run: ModelRun; view: RunView; positions: string[]; health: Health | null; stacked: boolean; toMeasured: () => void;
}): { headline: string; lead: ReactNode; noted?: boolean } {
  if (stage === "suche") return { headline: searchHeadline(view, positions), lead: "Code und Suchmodell, lokal" };
  const response = "response" in run ? run.response : null;
  const model = response?.provider ?? (health?.model && health.route ? { model: health.model, route: health.route } : null);
  const who = model ? modelPlace(model.model, model.route) : "Sprachmodell";
  // of the attempt that brought the draft; the local route costs nothing and says nothing of it
  const calls = response?.calls ?? [];
  const own = calls.filter((c) => c.effort === calls[calls.length - 1].effort);
  const cost = (searching: boolean) => {
    const these = own.filter((c) => (c.stop_reason === "tool_use") === searching);
    return response?.provider.route === "claude" && these.length ? ", " + dollars(these.reduce((sum, c) => sum + c.cost_usd, 0)) : "";
  };

  if (stage === "agent") {
    const headline = agentHeadline(view);
    if (view.searches.length) {
      if (!view.statements) return { headline, lead: `${who}${view.agentMs === null ? "" : ", " + wholeSeconds(view.agentMs)}. ${codeFinds(view.found.length)}.` };
      const { shown, withFound } = shownWithFound(view);
      const rests = restsOnSearch(shown, withFound, view.searches.length);
      return { headline, lead: <>{who}{cost(true)}.{rests ? <> <b className="font-semibold text-navy">{rests[0]}</b>{rests[1]}</> : null}</> };
    }
    if (view.running === "agent") return { headline, lead: view.attempts > 1 ? AGAIN : `${who}. ${reads(view.start?.length ?? 0)}` };
    return { headline, lead: view.couldSearch ? ENOUGH : NONE_LEFT };
  }
  if (stage === "entwurf") {
    if (view.written === null) return { headline: WRITING, lead: who + "." };
    const drawn = !stacked && linesOf(view).length > 0;
    return { headline: draftHeadline(view.written), lead: `${who}${cost(false)}.${drawn ? " Jede Linie führt von einer Stelle zu einer Aussage, die sie als Beleg hat." : ""}`, noted: view.written > 0 };
  }
  if (!view.statements) return { headline: checkingHeadline(view.written ?? 0), lead: checkers(view.checkModels) };
  const headline = checkedHeadline(view.statements.filter((s) => s.released).length, view.statements.length);
  const checks = response?.verification;
  // a check that did not run: today's own sentence says so, and what was shown all the same
  if (checks?.notice && (checks.source_check?.status !== "ran" || checks.second_check?.status === "failed")) return { headline, lead: checks.notice };
  return {
    headline,
    noted: view.statements.some((s) => s.released && s.sources.length > 0),
    lead: (
      <>
        <b className="font-semibold text-navy">Bestanden heisst nicht sicher belegt.</b> Bei einer Kontrolle waren {NOT_FULL} von {WHY_PANEL.pair_b.released} bestandenen
        Aussagen aus {inWords(MEASURED.draft.selections)} Auswahlen nicht voll belegt.{" "}
        <button type="button" className={LINK} onClick={toMeasured} data-testid="to-measured">Zur Messung</button>
      </>
    ),
  };
}

function wholeSeconds(ms: number): string {
  const n = Math.max(1, Math.round(ms / 1000));
  return n === 1 ? "1 Sekunde" : n + " Sekunden";
}

/** "Lauf von 14:05 Uhr", or of a stored run its day. */
function runOf(run: ModelRun): string {
  if (!("asked" in run) || !run.asked) return "Lauf";
  if ("origin" in run && run.origin === "GESPEICHERT") return "Lauf vom " + longDate(run.response.created_at.slice(0, 10));
  return `Lauf von ${String(run.asked.getHours()).padStart(2, "0")}:${String(run.asked.getMinutes()).padStart(2, "0")} Uhr`;
}

function FooterWords({ stage, run, mock, onTrace }: { stage: StageId | null; run: ModelRun; mock: boolean; onTrace: () => void }) {
  if (stage === "antwort")
    return mock ? <>Diese Antwort hat Code gebaut. Im Mock-Modus kommt sie aus einer Aufzeichnung.</> : <>Diese Antwort baut Code bei jeder Frage neu, ohne Modellaufruf.</>;
  const tag = (text: string) => <span className="mr-2.5 inline-block rounded bg-navy px-[9px] text-sm font-semibold tracking-[0.02em] text-white" data-testid="run-tag">{text}</span>;
  if (run.state === "running")
    return <>{tag("LIVE")}{run.silent ? "Der Server meldet keine Zwischenschritte." : "Jede Bewegung folgt einer Meldung des Servers."}</>;
  const response = "response" in run ? run.response : null;
  if (!response) return null;
  return (
    <>
      {tag(originOf(response))}
      {runOf(run)}, {seconds(response.elapsed_ms)}, {dollars(costOf(response))}.{" "}
      <button type="button" onClick={onTrace} className={"underline decoration-muted underline-offset-[3px] hover:text-navy " + FOCUS} data-testid="open-trace">
        Trace und Kosten
      </button>
    </>
  );
}
