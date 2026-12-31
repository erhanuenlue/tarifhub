"use client";

import { useEffect, useState } from "react";

import { AiContent } from "@/components/brand";
import { OpenButton } from "@/components/analyst/PositionCard";
import {
  AMOUNT_NOTE,
  POSITION_LINK_NOTE,
  type AgentClaim,
  type AgentPassage,
  type AgentRunResponse,
  type AgentVerification,
  type Anchor,
  type PositionBrief,
  type Problem,
  CHECK_LABEL,
  codeChecksText,
  HOW_LABEL,
  MARK_LABEL,
  markMeaning,
  type StatementMark,
  amendmentPages,
  answerProblemsText,
  attemptText,
  checksRanText,
  confirmedText,
  endText,
  gateNoticeText,
  hasPlace,
  longDate,
  nothingReleasedText,
  officialLine,
  searchesByAttempt,
  searchesText,
  unrelatedCitationsText,
  verificationText,
  withoutPlace,
  WORDING_IN_QUESTION,
} from "@/lib/analyst";

/**
 * A fresh answer of the bounded agent (ADR-026's loop) to the question of the brief on screen.
 *
 * The answer view starts with the official change, from the brief alone and outside the AI surface,
 * with the button that opens the amendment at its page. Below it, on the labelled AI surface
 * (.ai-content), stand only the model's statements the service released (the release gate, #182):
 * confirmed by every judge of the source check or by the code against the officially confirmed
 * brief, each with its number in the model's answer, who confirmed it and the place it rests on,
 * which the reader can open (#194: one that reaches the console without is not shown as confirmed).
 * Every other statement is
 * a name, a mark and a plain reason under "Nicht übernommen": its wording is in no response, so the
 * console has none to show. Outside the AI surface too: how many statements were taken over, what
 * the code checks, what each mark used means, and everything the run did (provider and model, who
 * searched, each passage and search, each generation call with its tokens and cost, the run ID that
 * names the same run in the run record and the trace). On the Claude route it lists each attempt,
 * with several of them the model's searches under the attempt that asked and every limit per
 * attempt, and a run that ends without an answer shows the service's notice instead. A mock run (the
 * console's test data) is labelled as such. What the model asked its own search for is generated
 * text too and sits on an AI surface of its own. A stored run (``stored``, the stored runs of
 * 20 December 2026 that the API sends with replay: true) is shown as it is, labelled GESPEICHERT,
 * with no button: the panel sends no request for it.
 */
export function AgentPanel({
  positions,
  from,
  to,
  briefRunId,
  recorded,
  comparison,
  items,
  anchors,
  onOpen,
  waiting = null,
  wordingInQuestion = false,
  carded = items,
  stored,
}: {
  positions: string[];
  from: string;
  to: string;
  briefRunId?: string;
  recorded: number;
  /** A persisted comparison (ADR-035): the agent reads its briefs and searches the passage index. */
  comparison?: string;
  /** The brief's positions and their places in the originals: the official line of the answer. */
  items: PositionBrief[];
  anchors: Anchor[];
  onOpen: (anchor: Anchor) => void;
  /** A second position whose brief is still loading: no run starts until the question names it. */
  waiting?: string | null;
  /** A pair in the drawer: the wording of a text change stands in the question's evidence above
   * (QuestionEvidence.tsx), not in a card of its own. */
  wordingInQuestion?: boolean;
  /** The positions whose card stands on the page, where it is not every one of the question's (a pair
   * in the drawer has the open position's card alone): the answer names a card's «Offene Punkte»
   * only where one of them has an open point (A-07). */
  carded?: PositionBrief[];
  /** A stored run to show instead of a fresh one (lib/stored-runs.ts): no button, no request, the
   * introduction keeps the sentence of that day, and the answer stands before the run's cost and attempts. */
  stored?: AgentRunResponse;
}) {
  const [run, setRun] = useState<AgentRunResponse | null>(stored ?? null);
  const [error, setError] = useState<Problem | null>(null);
  const [loading, setLoading] = useState(false);
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    if (!loading) return;
    const started = Date.now();
    const timer = setInterval(() => setElapsed(Math.round((Date.now() - started) / 1000)), 500);
    return () => clearInterval(timer);
  }, [loading]);

  async function start() {
    setLoading(true);
    setElapsed(0);
    setError(null);
    setRun(null);
    try {
      const res = await fetch("/api/analyst/agent-runs", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ positions, from, to, brief_run_id: briefRunId, comparison }),
      });
      const body = await res.json();
      if (res.ok) setRun(body as AgentRunResponse);
      else setError(body as Problem);
    } catch (err) {
      setError({ title: "Analyst-Dienst nicht erreichbar", status: 0, detail: (err as Error).message });
    } finally {
      setLoading(false);
    }
  }

  const byAttempt = run ? searchesByAttempt(run) : null;
  // the passages the searches found: with several attempts those of the last one alone
  const found = run?.passages.filter((p) => p.how === "search") ?? [];
  const foundList = found.length ? (
    <ul className="list-disc pl-5">
      {found.map((p) => (
        <li key={p.passage_id}>gefunden: {p.passage_id} (S. {p.page})</li>
      ))}
    </ul>
  ) : null;
  const byId = new Map((run?.passages ?? []).map((p) => [p.passage_id, p]));
  const open = (p: AgentPassage) => {
    if (!p.document_sha256) return;
    onOpen({
      position: positions[0],
      claim: "commentary",
      role: "commentary",
      edition: p.edition,
      document_sha256: p.document_sha256,
      kind: "commentary_pdf",
      page: p.page,
      mode: "text",
      find: [p.text],
      status: null,
      stated: null,
      text: p.text,
      bag_url: null,
    });
  };

  const chips = run ? (
    <p className="flex flex-wrap items-center gap-2 text-xs">
      <span className="chip-version" data-testid="agent-run-id">Lauf {run.run_id}</span>
      <span className="chip-version" data-testid="agent-origin">
        {run.mock
          ? "Mock-Antwort (Testdaten, nicht erzeugt)"
          : run.replay
            ? "gespeicherte Antwort (Wiedergabe)"
            : "neu erzeugt"}
      </span>
      <span className="chip-version" data-testid="agent-provider">
        {run.provider.route === "local" ? "lokal" : "Claude"}: {run.provider.model}
      </span>
      <span className="chip-version" data-testid="agent-cost">USD {run.cost_usd.toFixed(6)}</span>
      <span className="chip-version">{(run.elapsed_ms / 1000).toFixed(1)} s</span>
      <span className={byAttempt ? "chip-version !whitespace-normal !leading-tight" : "chip-version"} data-testid="agent-searches">
        {searchesText(run)}
      </span>
    </p>
  ) : null;
  const attempts = run?.attempts?.length ? (
    <div className="text-xs text-body" data-testid="agent-attempts">
      <p className="font-medium">Versuche auf der Claude-Route (verbucht ist jeder gesendete):</p>
      <ol className="pl-1">
        {run.attempts.map((a, i) => (
          <li key={i} className="font-mono" data-testid="agent-attempt">
            {attemptText(a, i + 1)}
          </li>
        ))}
      </ol>
    </div>
  ) : null;

  return (
    <section className="space-y-3 rounded-lg border border-line bg-card p-5" data-testid="agent-panel">
      <h2 className="flex flex-wrap items-baseline gap-2 text-sm font-semibold text-navy">
        Antwort des begrenzten Agenten
        <span className="text-xs font-normal text-muted">KI-generiert · zitiert nur BAG-Kommentarpassagen · keine Tarifquelle</span>
      </h2>
      <p className="text-sm text-body">
        Der Agent erhält die Frage dieses Briefs mit den verifizierten amtlichen Angaben und den
        Kommentarstellen, die der Brief geprüft hat; nennt keine Stelle eine Position, sucht der Dienst nach
        (höchstens zwei Suchen {stored ? "insgesamt" : "je Versuch"}). Werte entscheidet er nie. Gezeigt wird nur, was alle Prüfmodelle oder der Code am amtlichen Änderungsdokument
        bestätigen; alles andere steht ohne Wortlaut unter «Nicht übernommen».
      </p>
      {recorded > 0 ? (
        <p className="text-xs text-muted" data-testid="agent-replay-note">
          Zu genau dieser Frage gibt es eine aufgezeichnete Antwort aus der Entwicklung (Wiedergabe, hier nicht
          gezeigt).{run?.replay || run?.mock ? "" : " Die Antwort unten wird jetzt neu erzeugt."}
        </p>
      ) : null}
      {stored ? null : (
        <button
          type="button"
          onClick={start}
          disabled={loading || waiting !== null}
          data-testid="agent-start"
          className="rounded-md bg-blue px-4 py-2 text-sm font-medium text-white transition hover:bg-navy disabled:opacity-50"
        >
          {loading ? "Antwort wird erzeugt…" : "Frische Antwort erzeugen"}
        </button>
      )}
      {waiting !== null ? (
        <p className="text-sm text-body" role="status" data-testid="agent-waiting">
          Der Brief von {waiting} wird geladen; danach fragt der Agent nach beiden Positionen.
        </p>
      ) : null}
      {loading ? (
        <p className="text-sm text-body" role="status" data-testid="agent-loading">
          Der Agent arbeitet ({elapsed} s). Lokal mit einem kleinen Modell kann das eine Minute dauern.
        </p>
      ) : null}
      {error ? (
        <div className="blocked space-y-1 rounded-md px-4 py-3 text-sm" role="alert" data-testid="agent-error">
          <p className="font-semibold">{error.title}</p>
          <p>{error.detail}</p>
        </div>
      ) : null}
      {run ? (
        <div className="space-y-3" data-testid="agent-run">
          <OfficialLines items={items} anchors={anchors} onOpen={onOpen} wording={wordingInQuestion ? WORDING_IN_QUESTION : undefined} />
          <RunLabel run={run} />
          {stored ? null : chips}
          {run.notice ? (
            <p className="rounded-md bg-warning/10 px-3 py-2 text-sm font-medium text-warning" role="status" data-testid="agent-notice">
              {run.notice}
            </p>
          ) : null}
          {stored ? null : attempts}
          {run.outcome !== "answer" && !run.notice ? (
            <p className="rounded-md bg-warning/10 px-3 py-2 text-sm text-warning" data-testid="agent-outcome">
              Keine angenommene Antwort: {endText(run)}. Der Lauf ist {run.outcome === "persistence_error" ? "nicht" : "trotzdem"} vollständig verbucht und
              aufgezeichnet.
              {answerProblemsText(run.answer_problems) ? (
                <span className="block" data-testid="agent-answer-problems">
                  {answerProblemsText(run.answer_problems)}
                </span>
              ) : null}
            </p>
          ) : null}
          {run.answer ? <Answer run={run} answer={run.answer} verification={run.verification} byId={byId} onPassage={open} onOpen={onOpen} openPoints={carded.some((item) => item.open_points.length > 0)} /> : null}
          {/* in a stored run the answer stands first, and what the run was and cost behind it */}
          {stored ? chips : null}
          {stored ? attempts : null}
          <details className="text-xs text-body" data-testid="agent-tools">
            <summary className="cursor-pointer text-sm text-navy">Werkzeugaufrufe und Quellen dieses Laufs</summary>
            <p className="mt-2 font-medium">Frage</p>
            <p>{run.question}</p>
            {run.evidence ? (
              <>
                <p className="mt-2 font-medium">Neben der Frage gesendet (verifizierte Angaben des Briefs)</p>
                <p className="whitespace-pre-line font-mono" data-testid="agent-facts">{run.evidence.facts}</p>
              </>
            ) : null}
            <p className="mt-2 font-medium">
              Ausgangsauswahl (fünf Passagen, Fassung {run.editions.map(longDate).join(", ")})
            </p>
            <ol className="list-decimal pl-5" data-testid="agent-initial">
              {run.passages.filter((p) => p.how !== "search").map((p) => (
                <li key={p.passage_id}>
                  <button type="button" onClick={() => open(p)} className="text-blue hover:text-navy">
                    {p.passage_id}
                  </button>{" "}
                  S. {p.page} {p.section_title ?? ""} · {HOW_LABEL[p.how] ?? p.how}
                </li>
              ))}
            </ol>
            {run.evidence?.dates_without_place?.length ? (
              <p data-testid="agent-dates-without-place">
                Ohne Platz in der Ausgangsauswahl:{" "}
                {run.evidence.dates_without_place
                  .map((d) => `${d.passage_id} (Gültigkeit der Änderung von ${d.position})`)
                  .join(", ")}
              </p>
            ) : null}
            {run.evidence?.follow_ups.length ? (
              <>
                <p className="mt-2 font-medium" data-testid="agent-follow-ups">
                  Nachsuche des Dienstes: {run.evidence.follow_ups.length}
                </p>
                <ul className="list-disc pl-5">
                  {run.evidence.follow_ups.map((f) => (
                    <li key={f.position}>
                      {f.position}: «{f.query}» brachte{" "}
                      {f.added.length ? f.added.join(", ") : "keine Stelle, die die Position nennt"}
                    </li>
                  ))}
                </ul>
              </>
            ) : null}
            <p className="mt-2 font-medium">
              Suchen des Modells: {run.searches.length}
              {byAttempt ? ` in ${byAttempt.length} Versuchen` : ""}
            </p>
            {run.evidence?.search ? (
              <p data-testid="agent-search-source">
                Gesucht in:{" "}
                {run.evidence.search.source === "passage_index"
                  ? `Passagen-Index${DATABASE[run.evidence.search.database ?? ""] ?? ""}, Revision ${run.evidence.search.revision}`
                  : "Kommentarkorpus im Speicher"}
                ; höchstens{" "}
                {byAttempt
                  ? `${run.evidence.agent_search_rounds} ${run.evidence.agent_search_rounds === 1 ? "Suche" : "Suchen"} des Modells je Versuch`
                  : `${run.evidence.agent_search_rounds} Suchen`}
                ; Ende des Laufs: {endText(run)}
              </p>
            ) : null}
            {byAttempt ? (
              byAttempt.map((a, i) => (
                <div key={i} className="mt-1" data-testid="agent-attempt-searches">
                  <p data-testid="agent-attempt-heading">{a.heading}</p>
                  <SearchWords searches={a.searches} />
                  {i === byAttempt.length - 1 ? foundList : null}
                </div>
              ))
            ) : (
              <>
                <SearchWords searches={run.searches} />
                {foundList}
              </>
            )}
            <p className="mt-2 font-medium">Generierungsaufrufe</p>
            <ul className="pl-1">
              {run.calls.map((c, i) => (
                <li key={i} className="font-mono" data-testid="agent-call">
                  {c.effort ? `Effort ${c.effort}, ` : ""}Aufruf {c.call}: {c.usage?.input_tokens ?? c.counted_input_tokens} Tokens ein,{" "}
                  {c.usage?.output_tokens ?? "?"} aus, Ende {c.stop_reason ?? "?"}, USD {c.cost_usd}
                </li>
              ))}
            </ul>
            <p className="mt-2">Gebucht in {run.books.ledger} (Grenze USD {run.books.limit_usd}).</p>
          </details>
        </div>
      ) : null}
    </section>
  );
}

/** What the model asked its searches for: generated text, each on an AI surface of its own. */
function SearchWords({ searches }: { searches: AgentRunResponse["searches"] }) {
  return searches.map((s, i) =>
    s.arguments != null ? (
      <div key={i} className="mt-1">
        <AiContent className="ai-content-compact font-mono">{JSON.stringify(s.arguments)}</AiContent>
      </div>
    ) : (
      <p key={i} className="font-mono">
        {JSON.stringify(s.record)}
      </p>
    ),
  );
}

/** The database the passage index was read from, as the service names it. */
const DATABASE: Record<string, string> = { sqlite: " (SQLite-Datei)", postgres: " (PostgreSQL/pgvector)" };

/** Where a run's text comes from: a test run of the mock, a stored run replayed, or a fresh one. */
export function runOrigin(run: Pick<AgentRunResponse, "mock" | "replay">): "MOCK" | "GESPEICHERT" | "LIVE" {
  return run.mock ? "MOCK" : run.replay ? "GESPEICHERT" : "LIVE";
}

/**
 * The label of one run of the comparison path, on the labelled AI surface: LIVE (generated by this
 * request), GESPEICHERT (a stored run replayed) or MOCK (the console's test data), with its route,
 * model ID, date and run ID, all from the run record the API sent.
 */
function RunLabel({ run }: { run: AgentRunResponse }) {
  const origin = runOrigin(run);
  return (
    <AiContent className="ai-content-compact text-xs">
      <p className="flex flex-wrap items-center gap-x-2 gap-y-1" data-testid="run-label" data-origin={origin}>
        <span className="font-semibold" data-testid="run-origin">
          {origin === "MOCK" ? "MOCK (Testdaten)" : origin}
        </span>
        <span data-testid="run-route">{run.provider.route === "local" ? "lokales Modell" : "Claude API"}</span>
        <span className="font-mono" data-testid="run-model">{run.provider.model}</span>
        <span data-testid="run-date">{longDate(run.created_at.slice(0, 10))}</span>
        <span className="font-mono" data-testid="run-label-id">{run.run_id}</span>
      </p>
    </AiContent>
  );
}

/** The official change of each position of the question, from the brief and never from the model:
 * the first lines of every answer view, outside the AI surface. */
function OfficialLines({
  items,
  anchors,
  onOpen,
  wording,
}: {
  items: PositionBrief[];
  anchors: Anchor[];
  onOpen: (a: Anchor) => void;
  wording?: string;
}) {
  return (
    <div className="space-y-1 rounded-md border border-line px-3 py-2 text-sm text-body" data-testid="agent-official">
      <p className="text-xs font-medium text-navy">Amtliche Änderung (aus dem Brief, nicht vom Modell)</p>
      {items.map((item) => {
        const line = officialLine(item, anchors, wording);
        return (
          <p key={item.bag_code} className="flex flex-wrap items-baseline gap-x-1.5 gap-y-1" data-testid={"official-line-" + item.bag_code}>
            <span>Position <span className="font-mono">{line.position}</span>{line.step ? "," : ":"}</span>
            {line.step ? (
              <span>
                Taxpunkte{" "}
                <span className="value-certified">
                  {line.step.from_value ?? "–"} → {line.step.to_value ?? "–"}
                </span>
                {line.validFrom ? `, gültig ab ${longDate(line.validFrom)}` : ""}
              </span>
            ) : (
              <span>
                {line.state}
                {line.validFrom ? `; gültig ab ${longDate(line.validFrom)} (Stichtag der Fassung)` : ""}
                {line.noDate ? `; ${line.noDate}` : ""}
              </span>
            )}
            {line.anchor ? <OpenButton anchor={line.anchor} onOpen={onOpen} label={amendmentPages([line.anchor]) + " öffnen"} /> : null}
          </p>
        );
      })}
    </div>
  );
}

/** The gated answer: its count, the released statements on the AI surface, the others by name. */
function Answer({
  run,
  answer,
  verification,
  byId,
  onPassage,
  onOpen,
  openPoints,
}: {
  run: AgentRunResponse;
  answer: { claims: AgentClaim[] };
  verification: AgentVerification;
  byId: Map<string, AgentPassage>;
  onPassage: (p: AgentPassage) => void;
  onOpen: (a: Anchor) => void;
  openPoints: boolean;
}) {
  const claims = answer.claims.filter((c) => hasPlace(c, byId));
  const unplaced = answer.claims.filter((c) => !hasPlace(c, byId));
  const v = unplaced.length
    ? { ...verification, released: claims.length, not_released: [...verification.not_released, ...unplaced.map(withoutPlace)] }
    : verification;
  // a stored run shows what it showed on its day: the two explaining lines came later
  const affected = run.replay ? null : gateNoticeText(v);
  // written by code after the release gate, about the cited section and never about the statement
  const positionLinks = new Map((run.position_links ?? []).map((l) => [l.index, l.lines]));
  return (
    <>
      <div className="space-y-0.5">
        <p className="text-sm font-medium text-navy" data-testid="agent-summary">{v.summary}</p>
        {unplaced.length ? (
          <p className="text-sm font-medium text-warning" role="status" data-testid="agent-without-place">
            {unplaced.length} davon {unplaced.length === 1 ? "hat" : "haben"} keinen prüfbaren Quellenort und{" "}
            {unplaced.length === 1 ? "ist" : "sind"} hier nicht gezeigt.
          </p>
        ) : null}
        <p className="text-xs text-muted" data-testid="agent-checks-ran">{checksRanText(v.source_check, run.replay, run.mock, v.second_check, v.position_check)}</p>
      </div>
      {v.notice ? (
        <p className="rounded-md bg-warning/10 px-3 py-2 text-sm font-medium text-warning" role="status" data-testid="agent-gate-notice">
          {v.notice}
        </p>
      ) : null}
      {affected ? <p className="px-3 text-sm text-body" data-testid="agent-gate-affected">{affected}</p> : null}
      <AiContent className="space-y-2 text-sm">
        {claims.length ? (
          <ol className="list-decimal space-y-2 pl-6">
            {claims.map((claim) => (
              <li key={claim.index} value={claim.index + 1} data-testid="agent-claim">
                <span data-testid="agent-claim-text">{claim.text}</span>
                <span className="mt-0.5 flex flex-wrap items-center gap-1 text-xs">
                  <span className="font-medium text-success" data-testid="agent-mark">{confirmedText(claim)}</span>
                  {claim.judged ? null : <span className="text-muted">kein Prüfmodell hat sie gelesen</span>}
                  {claim.anchors.map((anchor) => (
                    <SourceButton
                      key={anchor.position}
                      label={amendmentPages([anchor])}
                      how="vom Brief geprüft"
                      onClick={() => onOpen(anchor)}
                      testId="agent-amendment"
                    />
                  ))}
                  {claim.citations.map((id) => {
                    const p = byId.get(id);
                    return p ? (
                      <SourceButton key={id} title={id} label={"Kommentar S. " + p.page} onClick={() => onPassage(p)} testId="agent-citation" />
                    ) : null; // an ID the run holds no passage for is no place to open
                  })}
                </span>
                {positionLinks.get(claim.index)?.map((line) => (
                  <span key={line.text} className="mt-0.5 block text-xs text-muted" data-testid="agent-position-link">
                    {line.text}
                  </span>
                ))}
              </li>
            ))}
          </ol>
        ) : (
          <p data-testid="agent-nothing">Keine Aussage wurde übernommen.</p>
        )}
      </AiContent>
      {claims.some((c) => c.judged) ? <p className="text-xs text-body" data-testid="agent-amount-note">{AMOUNT_NOTE}</p> : null}
      {claims.some((c) => positionLinks.has(c.index)) ? (
        <p className="text-xs text-muted" data-testid="agent-position-link-note">{POSITION_LINK_NOTE}</p>
      ) : null}
      {claims.length || run.replay ? null : <p className="text-sm text-body" data-testid="agent-nothing-meaning">{nothingReleasedText(v)}</p>}
      <NotReleased verification={v} openPoints={openPoints} />
      <div className="space-y-1 rounded-md border border-line px-3 py-2 text-xs text-body" data-testid="agent-verification">
        {verificationText(v) ? <p className="text-success" data-testid="agent-headline">{verificationText(v)}</p> : null}
        <p className="text-muted" data-testid="agent-code-checks">{codeChecksText(run.replay)}</p>
        <ul className="space-y-0.5">
          {v.checks.map((c) => (
            <li key={c.position} data-testid="agent-check">
              <span className="font-mono">{c.position}</span>: amtliche Änderung {CHECK_LABEL[c.official_change] ?? c.official_change}
              {c.commentary !== "n/a" ? ` · Kommentar ${CHECK_LABEL[c.commentary] ?? c.commentary}` : ""}
              {c.reason !== "n/a" ? ` · Begründung ${CHECK_LABEL[c.reason] ?? c.reason}` : ""}
              {unrelatedCitationsText(c) ? (
                <span className="block text-warning" data-testid="agent-unrelated-citations">
                  {unrelatedCitationsText(c)}
                </span>
              ) : null}
            </li>
          ))}
        </ul>
        <Legend claims={claims} verification={v} />
      </div>
    </>
  );
}

const MARK_TONE: Record<Exclude<StatementMark, "confirmed">, string> = {
  withheld: "text-error",
  unconfirmed: "text-warning",
  unchecked: "text-muted",
};

/** The statements that are not part of the answer: name, mark and plain reason, never a wording
 * (the API sends none); the model's hints at missing evidence as a count, with the way to the
 * cards' open points where the page has any. */
function NotReleased({ verification: v, openPoints }: { verification: AgentVerification; openPoints: boolean }) {
  if (!v.not_released.length && !v.missing_evidence.count) return null;
  return (
    <div className="space-y-1 rounded-md border border-line px-3 py-2 text-xs text-body" data-testid="agent-not-released">
      {v.not_released.length ? (
        <>
          <p className="font-medium text-navy">Nicht übernommen ({v.not_released.length})</p>
          <ul className="space-y-0.5">
            {v.not_released.map((s) => (
              <li key={s.where + s.index} data-testid="agent-refused">
                {s.name}: <span className={"font-medium " + refusedTone(s.mark)}>{refusedLabel(s.mark)}</span>. {s.reason}.
              </li>
            ))}
          </ul>
        </>
      ) : null}
      {v.missing_evidence.note ? (
        <p data-testid="agent-missing-evidence">
          {v.missing_evidence.note}.
          {openPoints ? " Wo die amtlichen Belege enden, steht in der Karte der Position unter «Offene Punkte»." : null}
        </p>
      ) : null}
    </div>
  );
}

// "confirmed" never reaches this list; were it to, it is shown as not checked, never as confirmed
const refusedLabel = (mark: StatementMark) => (mark === "confirmed" ? MARK_LABEL.unchecked : MARK_LABEL[mark]);
const refusedTone = (mark: StatementMark) => (mark === "confirmed" ? MARK_TONE.unchecked : MARK_TONE[mark]);

/** What each mark used in this answer means, and who set it. */
function Legend({ claims, verification }: { claims: AgentClaim[]; verification: AgentVerification }) {
  const marks = new Set(verification.not_released.map((s) => s.mark));
  const [mode, third] = [verification.second_check?.mode, verification.position_check?.mode];
  const rows: [string, string, string][] = [
    ...(["judges", "brief"] as const)
      .filter((by) => claims.some((c) => c.confirmed_by === by))
      .map((by): [string, string, string] => [by === "judges" ? "bestätigt (Prüfmodelle)" : "bestätigt (Code)", "text-success", markMeaning(by, mode, third)]),
    ...(["withheld", "unconfirmed", "unchecked"] as const)
      .filter((m) => marks.has(m))
      .map((m): [string, string, string] => [MARK_LABEL[m], MARK_TONE[m], markMeaning(m, mode, third)]),
  ];
  if (!rows.length) return null;
  return (
    <dl className="space-y-0.5 text-muted" data-testid="agent-marks-legend">
      {rows.map(([label, tone, meaning]) => (
        <div key={label} data-testid="agent-mark-meaning">
          <dt className={"inline font-medium " + tone}>{label}</dt>: <dd className="inline">{meaning}</dd>
        </div>
      ))}
    </dl>
  );
}

/** A button that opens an original at its page: a cited commentary passage, or the amendment the
 * code checked the statement against ("vom Brief geprüft" stands only there). */
function SourceButton({ label, how, title, onClick, testId }: { label: string; how?: string; title?: string; onClick: () => void; testId: string }) {
  return (
    <button
      type="button"
      title={title}
      onClick={onClick}
      className="rounded border border-line px-1.5 text-xs text-blue hover:text-navy"
      data-testid={testId}
    >
      {label}
      {how ? <span className="ml-1 text-muted">{how}</span> : null}
    </button>
  );
}
