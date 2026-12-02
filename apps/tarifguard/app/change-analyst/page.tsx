"use client";

import { type FormEvent, useEffect, useState } from "react";

import { AgentPanel } from "@/components/analyst/AgentPanel";
import { PositionCard } from "@/components/analyst/PositionCard";
import { SourceViewer } from "@/components/analyst/SourceViewer";
import {
  type Anchor,
  type BriefResponse,
  type EditionsResponse,
  type Problem,
  longDate,
  parsePositions,
  ROLE_LABELS,
} from "@/lib/analyst";

/**
 * Change Analyst (ADR-030, proposed; UC1 of Zwischenbericht 1, goal Z7): what changed for some
 * positions between two editions of the BAG Analysenliste, and where it stands.
 *
 * The brief comes from the read-only Analyst API (one request, no generative model). The page
 * shows the official values, the documents that state them, the commentary's own words and what
 * stays open, each with a button to the original page or cell. The run ID of the brief is shown
 * so the same run can be found in the trace and in the notebook.
 */

const EXAMPLE = "4700.00, 1368.00, 6107.35";

export default function ChangeAnalystPage() {
  const [editions, setEditions] = useState<string[]>([]);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [raw, setRaw] = useState(EXAMPLE);
  const [result, setResult] = useState<BriefResponse | null>(null);
  const [error, setError] = useState<Problem | null>(null);
  const [loading, setLoading] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [open, setOpen] = useState<Anchor | null>(null);

  useEffect(() => {
    fetch("/api/analyst/editions")
      .then(async (res) => {
        const body = await res.json();
        if (!res.ok) throw body as Problem;
        const dates = (body as EditionsResponse).editions.map((e) => e.effective_date);
        setEditions(dates);
        setFrom(dates.length > 1 ? dates[dates.length - 2] : dates[0] ?? "");
        setTo(dates[dates.length - 1] ?? "");
      })
      .catch((err: Problem | Error) =>
        setError("title" in err && "status" in err ? (err as Problem) : { title: "Analyst-Dienst nicht erreichbar", status: 0, detail: String((err as Error).message) }),
      );
  }, []);

  useEffect(() => {
    if (!loading) return;
    const started = Date.now();
    const timer = setInterval(() => setElapsed(Math.round((Date.now() - started) / 1000)), 500);
    return () => clearInterval(timer);
  }, [loading]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setElapsed(0);
    setError(null);
    setResult(null);
    const query = new URLSearchParams({ from, to });
    parsePositions(raw).forEach((p) => query.append("position", p));
    try {
      const res = await fetch("/api/analyst/brief?" + query);
      const body = await res.json();
      if (!res.ok) setError(body as Problem);
      else setResult(body as BriefResponse);
    } catch (err) {
      setError({ title: "Analyst-Dienst nicht erreichbar", status: 0, detail: (err as Error).message });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6" lang="de">
      <header className="space-y-1">
        <h1 className="text-xl font-semibold text-navy">Change Analyst</h1>
        <p className="max-w-3xl text-sm leading-relaxed text-body">
          Was hat sich zwischen zwei Fassungen der Analysenliste für bestimmte Positionen geändert,
          und wo steht es? Die offiziellen Werte stammen aus dem deterministischen Fassungsvergleich
          der eingefrorenen Datensätze. Jede Aussage führt zu ihrem Original: amtliche Änderung,
          Liste, Arbeitsmappe oder Kommentar des BAG. Der Brief entsteht ohne Sprachmodell; eine
          KI-Antwort des begrenzten Agenten lässt sich darunter zusätzlich erzeugen.
        </p>
      </header>

      <form onSubmit={submit} className="grid gap-3 rounded-lg border border-line bg-card p-4 sm:grid-cols-[auto_auto_1fr_auto] sm:items-end">
        <label className="space-y-1 text-sm">
          <span className="block text-xs font-medium text-muted">Von Fassung</span>
          <select
            value={from}
            onChange={(e) => setFrom(e.target.value)}
            aria-label="Von Fassung"
            className="rounded-md border border-line bg-card px-2 py-1.5 text-navy"
          >
            {editions.map((d) => (
              <option key={d} value={d}>
                {longDate(d)}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-sm">
          <span className="block text-xs font-medium text-muted">Bis Fassung</span>
          <select
            value={to}
            onChange={(e) => setTo(e.target.value)}
            aria-label="Bis Fassung"
            className="rounded-md border border-line bg-card px-2 py-1.5 text-navy"
          >
            {editions.map((d) => (
              <option key={d} value={d}>
                {longDate(d)}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-sm">
          <span className="block text-xs font-medium text-muted">Positionen (BAG-Notation)</span>
          <input
            value={raw}
            onChange={(e) => setRaw(e.target.value)}
            aria-label="Positionen"
            required
            className="w-full rounded-md border border-line bg-card px-2 py-1.5 font-mono text-navy outline-none focus:border-sky"
          />
        </label>
        <button
          type="submit"
          disabled={loading || !from || !to}
          className="rounded-md bg-blue px-4 py-2 text-sm font-medium text-white transition hover:bg-navy disabled:opacity-50"
        >
          {loading ? "Brief wird erstellt…" : "Brief erstellen"}
        </button>
      </form>

      {loading ? (
        <p className="text-sm text-body" data-testid="loading" role="status">
          Der Brief wird erstellt ({elapsed} s). Der Dienst vergleicht die Fassungen, liest die amtlichen
          Seiten und die Kommentarstellen.
        </p>
      ) : null}

      {error ? (
        <div className="blocked space-y-1 rounded-md px-4 py-3 text-sm" data-testid="error" role="alert">
          <p className="font-semibold">{error.title}</p>
          <p>{error.detail}</p>
        </div>
      ) : null}

      {result ? (
        <div className="space-y-5" data-testid="brief">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="chip-version" data-testid="run-id" title="Lauf-ID: dieselbe im Trace und im Notebook">
              Lauf {result.run_id}
            </span>
            <span className="chip-version" data-testid="timing">
              erstellt in {(result.timings.total_ms / 1000).toFixed(1)} s{result.timings.cold ? " (Kaltstart)" : ""}
            </span>
            <span className="text-muted">
              {longDate(result.brief.from_edition.effective_date)} → {longDate(result.brief.to_edition.effective_date)}
            </span>
          </div>
          {result.brief.positions.map((item) => (
            <PositionCard
              key={item.code}
              item={item}
              anchors={result.anchors}
              excerpts={result.excerpts[item.bag_code] ?? []}
              records={result.records?.[item.bag_code] ?? []}
              onOpen={setOpen}
            />
          ))}
          <AgentPanel
            positions={result.request.positions}
            from={result.request.from}
            to={result.request.to}
            briefRunId={result.run_id}
            recorded={(result.brief as { recorded_answers?: unknown[] }).recorded_answers?.length ?? 0}
            onOpen={setOpen}
          />
          <Sources result={result} />
        </div>
      ) : null}

      {open ? <SourceViewer anchor={open} onClose={() => setOpen(null)} /> : null}
    </div>
  );
}

function Sources({ result }: { result: BriefResponse }) {
  return (
    <section className="space-y-2 rounded-lg border border-line bg-card p-5" data-testid="sources">
      <h2 className="text-sm font-semibold text-navy">Quellen dieses Briefs</h2>
      <table className="w-full text-left text-xs">
        <thead className="uppercase text-muted">
          <tr>
            <th className="py-1 pr-3">Rolle</th>
            <th className="py-1 pr-3">Fassung</th>
            <th className="py-1 pr-3">Datei und SHA-256</th>
            <th className="py-1">Daten laut Dokument</th>
          </tr>
        </thead>
        <tbody>
          {result.brief.sources.map((s) => (
            <tr key={s.sha256} className="border-t border-line align-top">
              <td className="py-1.5 pr-3 text-body">{ROLE_LABELS[s.role] ?? s.role}</td>
              <td className="py-1.5 pr-3 text-body">{longDate(s.edition)}</td>
              <td className="py-1.5 pr-3">
                <a href={"/api/analyst/sources/" + s.sha256} className="text-blue underline underline-offset-2 hover:text-navy">
                  {s.path.split("/").pop()}
                </a>
                <span className="block font-mono text-muted" title={s.sha256}>
                  {s.sha256.slice(0, 16)}…
                </span>
              </td>
              <td className="py-1.5 text-body">
                {Object.entries(s.dates)
                  .map(([k, v]) => (DATE_LABELS[k] ?? k) + " " + longDate(v))
                  .join(" · ")}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

const DATE_LABELS: Record<string, string> = {
  decided: "beschlossen",
  published: "veröffentlicht",
  effective: "in Kraft",
  edition: "Fassung",
  published_in: "Fundstelle",
};
