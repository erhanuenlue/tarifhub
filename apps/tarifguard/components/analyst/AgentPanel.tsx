"use client";

import { useEffect, useState } from "react";

import { AiContent } from "@/components/brand";
import { type AgentPassage, type AgentRunResponse, type Anchor, type Problem, longDate } from "@/lib/analyst";

/**
 * A fresh answer of the bounded agent (ADR-026's loop) to the question of the brief on screen.
 *
 * The answer is generated text and sits on the console's labelled AI surface (.ai-content); it
 * is never a value. Beside it the panel shows everything the run did: the provider and model,
 * the fixed initial passages, each search the agent made with what it found, each generation
 * call with its tokens and cost, and the run ID that names the same run in the run record and
 * the trace. A cited passage opens at its page in the original, like any quote of the brief.
 */
export function AgentPanel({
  positions,
  from,
  to,
  briefRunId,
  recorded,
  onOpen,
}: {
  positions: string[];
  from: string;
  to: string;
  briefRunId: string;
  recorded: number;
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
        body: JSON.stringify({ positions, from, to, brief_run_id: briefRunId }),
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
        Der Agent erhält die Frage dieses Briefs mit den fünf bestplatzierten Kommentarpassagen, darf bis zu
        zweimal nachsuchen und muss jede Aussage mit einer erhaltenen Passage belegen. Werte entscheidet er nie.
      </p>
      {recorded > 0 ? (
        <p className="text-xs text-muted" data-testid="agent-replay-note">
          Zu genau dieser Frage gibt es eine aufgezeichnete Antwort aus der Entwicklung (Wiedergabe, hier nicht
          gezeigt). Die Antwort unten wird jetzt neu erzeugt.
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
            <span className="chip-version">neu erzeugt</span>
            <span className="chip-version" data-testid="agent-provider">
              {run.provider.route === "local" ? "lokal" : "Claude"}: {run.provider.model}
            </span>
            <span className="chip-version" data-testid="agent-cost">USD {run.cost_usd.toFixed(6)}</span>
            <span className="chip-version">{(run.elapsed_ms / 1000).toFixed(1)} s</span>
          </p>
          {run.outcome !== "answer" ? (
            <p className="rounded-md bg-warning/10 px-3 py-2 text-sm text-warning" data-testid="agent-outcome">
              Keine angenommene Antwort: {run.outcome}
              {run.detail ? " (" + run.detail + ")" : ""}. Der Lauf ist trotzdem vollständig verbucht und
              aufgezeichnet.
            </p>
          ) : null}
          {run.answer ? (
            <AiContent className="space-y-2 text-sm">
              <p data-testid="agent-status">Status: {STATUS[run.answer.status] ?? run.answer.status}</p>
              <ul className="list-disc space-y-1 pl-5">
                {run.answer.claims.map((claim, i) => (
                  <li key={i} data-testid="agent-claim">
                    {claim.text}{" "}
                    {claim.citations.map((id) => {
                      const passage = byId.get(id);
                      return passage ? (
                        <button
                          key={id}
                          type="button"
                          onClick={() => open(passage)}
                          className="ml-1 rounded border border-line px-1.5 text-xs text-blue hover:text-navy"
                          data-testid="agent-citation"
                        >
                          S. {passage.page}
                        </button>
                      ) : (
                        <span key={id} className="ml-1 text-xs">[{id}]</span>
                      );
                    })}
                  </li>
                ))}
              </ul>
              {run.answer.missing_evidence.length ? (
                <div>
                  <p className="font-medium">Fehlende Evidenz laut Agent:</p>
                  <ul className="list-disc pl-5">
                    {run.answer.missing_evidence.map((m, i) => (
                      <li key={i}>{m}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </AiContent>
          ) : null}
          <details className="text-xs text-body" data-testid="agent-tools">
            <summary className="cursor-pointer text-sm text-navy">Werkzeugaufrufe und Quellen dieses Laufs</summary>
            <p className="mt-2 font-medium">Frage</p>
            <p>{run.question}</p>
            <p className="mt-2 font-medium">Ausgangsauswahl (hybride Suche, Top 5, Fassung {run.editions.map(longDate).join(", ")})</p>
            <ol className="list-decimal pl-5">
              {run.passages.filter((p) => p.how === "initial").map((p) => (
                <li key={p.passage_id}>
                  <button type="button" onClick={() => open(p)} className="text-blue hover:text-navy">
                    {p.passage_id}
                  </button>{" "}
                  S. {p.page} {p.section_title ?? ""}
                </li>
              ))}
            </ol>
            <p className="mt-2 font-medium" data-testid="agent-searches">
              Suchen des Agenten: {run.searches.length}
            </p>
            {run.searches.map((s, i) => (
              <p key={i} className="font-mono">
                {JSON.stringify(s.arguments ?? s.record)}
              </p>
            ))}
            {run.passages.filter((p) => p.how === "search").length ? (
              <ul className="list-disc pl-5">
                {run.passages.filter((p) => p.how === "search").map((p) => (
                  <li key={p.passage_id}>gefunden: {p.passage_id} (S. {p.page})</li>
                ))}
              </ul>
            ) : null}
            <p className="mt-2 font-medium">Generierungsaufrufe</p>
            <ul className="pl-1">
              {run.calls.map((c) => (
                <li key={c.call} className="font-mono">
                  Aufruf {c.call}: {c.usage?.input_tokens ?? c.counted_input_tokens} Tokens ein,{" "}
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

const STATUS: Record<string, string> = {
  answered: "beantwortet",
  partial: "teilweise beantwortet",
  insufficient_evidence: "Evidenz reicht nicht",
};
