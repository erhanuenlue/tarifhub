"use client";

import { useEffect, useState } from "react";

import { AiContent } from "@/components/brand";
import {
  type AgentPassage,
  type AgentRunResponse,
  type Anchor,
  type Problem,
  CHECK_LABEL,
  HOW_LABEL,
  MARK_LABEL,
  MARK_MEANING,
  type StatementMark,
  answerProblemsText,
  attemptText,
  checksRanText,
  longDate,
  searchesText,
  shownWithIndex,
  statementMarks,
  statementName,
  unrelatedCitationsText,
  verificationText,
} from "@/lib/analyst";

/**
 * A fresh answer of the bounded agent (ADR-026's loop) to the question of the brief on screen.
 *
 * The answer is generated text and sits on the console's labelled AI surface (.ai-content); it
 * is never a value. The agent starts from the brief's own evidence: the verified official changes
 * stated beside the question and the commentary passages the brief has checked, with a follow-up
 * search for a position no passage names. Before a statement is shown the service checks it
 * against the brief (a deterministic check, shown outside the AI surface): a negative statement
 * the verified evidence contradicts is withheld with its reason, never rewritten, and stays visible
 * as withheld: the statement on its own AI surface (it is generated text too), the service's
 * reason outside it. Beside it the panel shows everything the run did: the provider and model, who
 * searched (the model's own searches and the service's follow-ups share one budget), how each
 * passage came, each search with what it found, each generation call with its tokens and cost, and
 * the run ID that names the same run in the run record and the trace. On the Claude route it lists
 * each attempt (effort, how it ended, cost), and a run that ends without an answer although it was
 * asked again, or with an answer that says nothing, shows the service's notice instead. Every
 * statement of the answer carries one mark outside the AI surface (confirmed by the source check,
 * withheld, not confirmed, or not read by it), with what each mark used means in plain words. A
 * mock run (the console's test data) is labelled as such. What the model asked its own
 * search for is generated text too and sits on an AI surface of its own; the service's follow-up
 * and the search tool's record are the service's and stay outside. A cited passage opens at its
 * page.
 */
export function AgentPanel({
  positions,
  from,
  to,
  briefRunId,
  recorded,
  comparison,
  onOpen,
}: {
  positions: string[];
  from: string;
  to: string;
  briefRunId?: string;
  recorded: number;
  /** A persisted comparison (ADR-035): the agent reads its briefs and searches the passage index. */
  comparison?: string;
  onOpen: (anchor: Anchor) => void;
}) {
  const [run, setRun] = useState<AgentRunResponse | null>(null);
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

  return (
    <section className="space-y-3 rounded-lg border border-line bg-card p-5" data-testid="agent-panel">
      <h2 className="flex flex-wrap items-baseline gap-2 text-sm font-semibold text-navy">
        Antwort des begrenzten Agenten
        <span className="text-xs font-normal text-muted">KI-generiert · zitiert nur BAG-Kommentarpassagen · keine Tarifquelle</span>
      </h2>
      <p className="text-sm text-body">
        Der Agent erhält die Frage dieses Briefs mit den verifizierten amtlichen Angaben und den
        Kommentarstellen, die der Brief geprüft hat; nennt keine Stelle eine Position, sucht der Dienst nach
        (höchstens zwei Suchen insgesamt). Jede Aussage muss mit einer erhaltenen Passage belegt sein; Werte
        entscheidet er nie. Vor der Anzeige prüft der Dienst verneinende Aussagen gegen die Belege des Briefs.
      </p>
      {recorded > 0 ? (
        <p className="text-xs text-muted" data-testid="agent-replay-note">
          Zu genau dieser Frage gibt es eine aufgezeichnete Antwort aus der Entwicklung (Wiedergabe, hier nicht
          gezeigt).{run?.replay || run?.mock ? "" : " Die Antwort unten wird jetzt neu erzeugt."}
        </p>
      ) : null}
      <button
        type="button"
        onClick={start}
        disabled={loading}
        data-testid="agent-start"
        className="rounded-md bg-blue px-4 py-2 text-sm font-medium text-white transition hover:bg-navy disabled:opacity-50"
      >
        {loading ? "Antwort wird erzeugt…" : "Frische Antwort erzeugen"}
      </button>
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
            <span className="chip-version" data-testid="agent-searches">
              {searchesText(run)}
            </span>
          </p>
          {run.notice ? (
            <p className="rounded-md bg-warning/10 px-3 py-2 text-sm font-medium text-warning" role="status" data-testid="agent-notice">
              {run.notice}
            </p>
          ) : null}
          {run.attempts?.length ? (
            <div className="text-xs text-body" data-testid="agent-attempts">
              <p className="font-medium">Versuche auf der Claude-Route (jeder ist verbucht):</p>
              <ol className="pl-1">
                {run.attempts.map((a, i) => (
                  <li key={i} className="font-mono" data-testid="agent-attempt">
                    {attemptText(a, i + 1)}
                  </li>
                ))}
              </ol>
            </div>
          ) : null}
          {run.outcome !== "answer" && !run.notice ? (
            <p className="rounded-md bg-warning/10 px-3 py-2 text-sm text-warning" data-testid="agent-outcome">
              Keine angenommene Antwort: {run.outcome}
              {run.detail ? " (" + run.detail + ")" : ""}. Der Lauf ist trotzdem vollständig verbucht und
              aufgezeichnet.
              {answerProblemsText(run.answer_problems) ? (
                <span className="block" data-testid="agent-answer-problems">
                  {answerProblemsText(run.answer_problems)}
                </span>
              ) : null}
            </p>
          ) : null}
          {run.verification ? (
            <p className="text-xs text-muted" data-testid="agent-checks-ran">
              {checksRanText(run.verification.source_check, run.replay, run.mock)}
            </p>
          ) : null}
          {run.answer ? <StatementMarks run={run} /> : null}
          {run.verification && run.verification.status !== "not_checked" ? (
            <div className="space-y-1 rounded-md border border-line px-3 py-2 text-xs" data-testid="agent-verification">
              <p className={run.verification.status === "consistent" ? "text-success" : "font-medium text-warning"}>
                {verificationText(run.verification)}
              </p>
              <ul className="space-y-0.5">
                {run.verification.checks.map((c) => (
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
            </div>
          ) : null}
          {run.verification?.withheld.length ? (
            <div className="space-y-1 rounded-md bg-warning/10 px-3 py-2 text-xs text-body" data-testid="agent-withheld">
              <p className="font-medium text-warning">Zurückgehaltene Aussagen des Modells (nicht als Antwort gezeigt):</p>
              <ul className="list-disc space-y-1 pl-5">
                {run.verification.withheld.map((w) => (
                  <li key={w.where + w.index}>
                    <StatementNumber where={w.where} index={w.index} />
                    <AiContent className="ai-content-compact align-top">
                      <span className="line-through">{w.text}</span>
                    </AiContent>
                    {(w.passage_ids ?? (w.passage_id ? [w.passage_id] : [])).map((id) =>
                      byId.get(id) ? (
                        <PassageButton key={id} passage={byId.get(id)!} onOpen={open} testId="agent-withheld-passage" />
                      ) : null,
                    )}
                    <span className="block not-italic">Grund: {w.reason}</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {run.verification?.unconfirmed?.length ? (
            <div className="space-y-1 rounded-md border border-line px-3 py-2 text-xs text-body" data-testid="agent-unconfirmed">
              <p className="font-medium text-warning">
                Nicht durch die Quelle bestätigt (nicht als belegt gezeigt; die Quellenprüfung fand keine Bestätigung):
              </p>
              <ul className="list-disc space-y-1 pl-5">
                {run.verification.unconfirmed.map((u) => (
                  <li key={u.where + u.index}>
                    <StatementNumber where={u.where} index={u.index} />
                    <AiContent className="ai-content-compact align-top">
                      <span>{u.text}</span>
                    </AiContent>
                    {(u.where === "claims" ? run.answer?.claims[u.index]?.citations ?? [] : []).map((id) =>
                      byId.get(id) ? (
                        <PassageButton key={id} passage={byId.get(id)!} onOpen={open} testId="agent-unconfirmed-passage" />
                      ) : null,
                    )}
                    <span className="block not-italic">Grund: {u.reason}</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {run.answer ? (
            <AiContent className="space-y-2 text-sm">
              <p data-testid="agent-status">Status: {STATUS[run.answer.status] ?? run.answer.status}</p>
              <ol className="list-decimal space-y-1 pl-5">
                {shownWithIndex(run).claims.map(({ claim, index }) => (
                  <li key={index} value={index + 1} data-testid="agent-claim">
                    {claim.text}{" "}
                    {claim.citations.map((id) => {
                      const passage = byId.get(id);
                      return passage ? (
                        <PassageButton key={id} passage={passage} onOpen={open} testId="agent-citation" />
                      ) : (
                        <span key={id} className="ml-1 text-xs">[{id}]</span>
                      );
                    })}
                  </li>
                ))}
              </ol>
              {shownWithIndex(run).missing.length ? (
                <div>
                  <p className="font-medium">Fehlende Evidenz laut Agent:</p>
                  <ol className="list-decimal pl-5">
                    {shownWithIndex(run).missing.map(({ text, index }) => (
                      <li key={index} value={index + 1}>{text}</li>
                    ))}
                  </ol>
                </div>
              ) : null}
            </AiContent>
          ) : null}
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
            <p className="mt-2 font-medium">Suchen des Modells: {run.searches.length}</p>
            {run.evidence?.search ? (
              <p data-testid="agent-search-source">
                Gesucht in:{" "}
                {run.evidence.search.source === "passage_index"
                  ? "Passagen-Index (PostgreSQL/pgvector), Revision " + run.evidence.search.revision
                  : "Kommentarkorpus im Speicher"}
                ; höchstens {run.evidence.agent_search_rounds} Suchen; Ende des Laufs: {run.outcome}
                {run.status ? " (" + run.status + ")" : ""}
              </p>
            ) : null}
            {run.searches.map((s, i) =>
              s.arguments != null ? (
                <div key={i} className="mt-1">
                  <AiContent className="ai-content-compact font-mono">{JSON.stringify(s.arguments)}</AiContent>
                </div>
              ) : (
                <p key={i} className="font-mono">
                  {JSON.stringify(s.record)}
                </p>
              ),
            )}
            {run.passages.filter((p) => p.how === "search").length ? (
              <ul className="list-disc pl-5">
                {run.passages.filter((p) => p.how === "search").map((p) => (
                  <li key={p.passage_id}>gefunden: {p.passage_id} (S. {p.page})</li>
                ))}
              </ul>
            ) : null}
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

/** A statement's name in the answer, outside the AI surface: "Aussage 4". */
function StatementNumber({ where, index }: { where: "claims" | "missing_evidence"; index: number }) {
  return (
    <span className="mr-1 font-medium text-navy" data-testid="agent-statement-number">
      {statementName(where, index)}
    </span>
  );
}

const MARK_TONE: Record<StatementMark, string> = {
  confirmed: "text-success",
  withheld: "text-error",
  unconfirmed: "text-warning",
  unchecked: "text-muted",
};

/** One mark per statement of the answer, in its order, and what each mark used means. The checks'
 * result, so it stays outside the AI surface; the statements themselves are named by number. */
function StatementMarks({ run }: { run: AgentRunResponse }) {
  const marks = statementMarks(run);
  if (!marks.length) return null;
  const used = (Object.keys(MARK_LABEL) as StatementMark[]).filter((m) => marks.some((s) => s.mark === m));
  return (
    <div className="space-y-1 rounded-md border border-line px-3 py-2 text-xs text-body" data-testid="agent-marks">
      <p className="font-medium text-navy">Prüfergebnis je Aussage</p>
      <ul className="flex flex-wrap gap-x-4 gap-y-0.5">
        {marks.map((s) => (
          <li key={s.where + s.index} data-testid="agent-mark" title={MARK_MEANING[s.mark]}>
            {s.name}: <span className={"font-medium " + MARK_TONE[s.mark]}>{MARK_LABEL[s.mark]}</span>
          </li>
        ))}
      </ul>
      <dl className="space-y-0.5 text-muted" data-testid="agent-marks-legend">
        {used.map((m) => (
          <div key={m} data-testid="agent-mark-meaning">
            <dt className={"inline font-medium " + MARK_TONE[m]}>{MARK_LABEL[m]}</dt>: <dd className="inline">{MARK_MEANING[m]}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

const STATUS: Record<string, string> = {
  answered: "beantwortet",
  partial: "teilweise beantwortet",
  insufficient_evidence: "Evidenz reicht nicht",
};

/** A button that opens a supplied passage on its page in the original (a citation of the answer,
 * or the passage the source check read). */
function PassageButton({
  passage,
  onOpen,
  testId,
}: {
  passage: AgentPassage;
  onOpen: (p: AgentPassage) => void;
  testId: string;
}) {
  return (
    <button
      type="button"
      onClick={() => onOpen(passage)}
      className="ml-1 rounded border border-line px-1.5 text-xs text-blue hover:text-navy"
      data-testid={testId}
    >
      S. {passage.page}
      <span className="ml-1 text-muted">{HOW_LABEL[passage.how] ?? passage.how}</span>
    </button>
  );
}
