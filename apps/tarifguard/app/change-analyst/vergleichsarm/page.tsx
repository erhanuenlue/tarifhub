"use client";

import Link from "next/link";
import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";

import { AgentPanel } from "@/components/analyst/AgentPanel";
import { AskWith } from "@/components/analyst/AskWith";
import { ComparisonOverview } from "@/components/analyst/ComparisonOverview";
import { ImportPanel } from "@/components/analyst/ImportPanel";
import { PositionCard } from "@/components/analyst/PositionCard";
import { QuestionEvidence } from "@/components/analyst/QuestionEvidence";
import { ReasonPanel } from "@/components/analyst/ReasonPanel";
import { SourceViewer } from "@/components/analyst/SourceViewer";
import { WhyPanel } from "@/components/analyst/WhyPanel";
import {
  type Anchor,
  type BriefResponse,
  type ComparisonInfo,
  type ComparisonView,
  type EditionsResponse,
  type ImportJob,
  type PositionView,
  type Problem,
  longDate,
  parsePositions,
  ROLE_LABELS,
} from "@/lib/analyst";

/**
 * "Modell schreibt (Vergleichsweg)": the old answer path of the Change Analyst, kept as the
 * comparison arm of the evidence answer (the product page /change-analyst/alle-aenderungen answers with the
 * Belegantwort, which no model writes, and links here). This page is the Change Analyst as it stood
 * before (ADR-030; ADR-035, accepted; UC1 of Zwischenbericht 1, goal Z7): what changed between two
 * editions of the BAG Analysenliste, why, and where it stands. Its behaviour is unchanged; each run
 * of the agent carries its label (LIVE or GESPEICHERT, route, model, date, run ID) on the AI
 * surface, and the fixed panel "Warum die Belegantwort" (components/analyst/WhyPanel.tsx) gives the
 * measured counts from committed evidence beside it.
 *
 * The journey: the installation holds the first edition; one click imports the next approved one,
 * and the Analyst API processes it by itself (records, comparison, passage index, a brief per
 * affected position, the commentary read section by section). The page then shows the comparison's
 * coverage and every affected position; a position opens its brief: the official values from the
 * deterministic comparison, the official documents, the reason the section reading found (AI
 * assignment of verbatim sentences, on the labelled AI surface), each with a button to the
 * original page or cell, and the bounded agent for a follow-up question.
 */

async function getJson<T>(url: string): Promise<T> {
  const res = await fetch(url, { cache: "no-store" });
  const body = await res.json();
  if (!res.ok) throw body as Problem;
  return body as T;
}

function asProblem(err: unknown): Problem {
  if (err && typeof err === "object" && "title" in err && "status" in err) return err as Problem;
  return { title: "Analyst-Dienst nicht erreichbar", status: 0, detail: String((err as Error)?.message ?? err) };
}

export default function ComparisonArmPage() {
  const [editions, setEditions] = useState<EditionsResponse["editions"]>([]);
  const [comparisons, setComparisons] = useState<ComparisonInfo[]>([]);
  const [key, setKey] = useState("");
  const [view, setView] = useState<ComparisonView | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [position, setPosition] = useState<PositionView | null>(null);
  // a second position of the comparison the agent is asked about with the open one (a pair)
  const [withCode, setWithCode] = useState("");
  const [partner, setPartner] = useState<PositionView | null>(null);
  const [partnerProblem, setPartnerProblem] = useState<string | null>(null);
  const [loadingPosition, setLoadingPosition] = useState(false);
  const [error, setError] = useState<Problem | null>(null);
  // a failed editions request (a missing store, for one): named in the import panel (issue #157)
  const [editionsError, setEditionsError] = useState<Problem | null>(null);
  const [open, setOpen] = useState<Anchor | null>(null);

  // bumped on every reload, so a comparison a retry replaced under the same key is fetched again
  const [version, setVersion] = useState(0);

  /** Reloads editions and comparisons; prefer: the key a finished import built, selected when listed. */
  const reload = useCallback((prefer?: string) => {
    getJson<EditionsResponse>("/api/analyst/editions")
      .then((body) => {
        setEditions(body.editions);
        setEditionsError(null);
      })
      .catch((err) => setEditionsError(asProblem(err)));
    getJson<ComparisonInfo[]>("/api/analyst/comparisons")
      .then((found) => {
        setComparisons(found);
        setKey((current) => {
          if (prefer && found.some((c) => c.comparison_key === prefer)) return prefer;
          return found.some((c) => c.comparison_key === current) ? current : (found[0]?.comparison_key ?? "");
        });
        setVersion((v) => v + 1);
      })
      .catch(() => setComparisons([]));
  }, []);

  useEffect(() => reload(), [reload]);

  const imported = useCallback(
    (job: ImportJob) => reload(typeof job.report?.comparison_key === "string" ? job.report.comparison_key : undefined),
    [reload],
  );

  // A response that arrives after the comparison or the position changed is dropped. A refresh of
  // the comparison on screen keeps it (and the open position, with its agent's answer) until the
  // new answer arrives, and keeps the same objects when nothing changed.
  const shownKey = useRef("");
  useEffect(() => {
    if (!key) return;
    let active = true;
    if (shownKey.current !== key) setView(null);
    getJson<ComparisonView>("/api/analyst/comparisons/" + key)
      .then((found) => {
        if (!active) return;
        shownKey.current = key;
        setView((current) => (current && same(current, found) ? current : found));
        // a position the comparison does not have is closed, never requested
        setSelected((code) => (code && found.positions.some((p) => p.code === code) ? code : null));
      })
      .catch((err) => active && setError(asProblem(err)));
    return () => {
      active = false;
    };
  }, [key, version]);

  useEffect(() => {
    const comparison = view?.comparison.comparison_key;
    if (!view || !comparison || !selected || !view.positions.some((p) => p.code === selected)) {
      setPosition(null);
      setLoadingPosition(false);
      return;
    }
    let active = true;
    setLoadingPosition(true);
    setPosition((current) => (current && current.comparison_key === comparison && current.code === selected ? current : null));
    getJson<PositionView>("/api/analyst/comparisons/" + comparison + "/positions/" + selected)
      .then((found) => active && setPosition((current) => (current && same(current, found) ? current : found)))
      .catch((err) => active && setError(asProblem(err)))
      .finally(() => active && setLoadingPosition(false));
    return () => {
      active = false;
    };
  }, [view, selected]);

  // the pair: a code of the comparison other than the open position loads its brief
  useEffect(() => {
    setPartner(null);
    setPartnerProblem(null);
    const comparison = view?.comparison.comparison_key;
    if (!withCode || !view || !comparison || !selected) return;
    if (withCode === selected) {
      setPartnerProblem("Das ist die offene Position.");
      return;
    }
    if (!view.positions.some((p) => p.code === withCode)) {
      if (/^\d{4}\.\d{2}$/.test(withCode)) setPartnerProblem("Diese Position steht nicht in diesem Vergleich.");
      return;
    }
    let active = true;
    getJson<PositionView>("/api/analyst/comparisons/" + comparison + "/positions/" + withCode)
      .then((found) => active && setPartner(found))
      .catch((err) => active && setPartnerProblem(asProblem(err).title));
    return () => {
      active = false;
    };
  }, [view, selected, withCode]);
  useEffect(() => setWithCode(""), [selected]);
  const pair = position && partner && partner.comparison_key === position.comparison_key ? partner : null;
  // a second position of the comparison whose brief is on its way: the agent waits for it, so a
  // click in between asks no run about the open position alone that the pair's answer then drops
  const waiting =
    position && !pair && !partnerProblem && withCode !== position.code && view?.positions.some((p) => p.code === withCode)
      ? withCode
      : null;

  return (
    <div className="space-y-6" lang="de">
      <header className="space-y-1">
        <h1 className="text-xl font-semibold text-navy">Modell schreibt (Vergleichsweg)</h1>
        <p className="max-w-3xl text-sm font-medium leading-relaxed text-body" data-testid="comparison-notice">
          Vergleichsweg: hier schreibt ein Sprachmodell die Antwort (KI-Text, gekennzeichnet). Die Produktseite{" "}
          <a href="/change-analyst/alle-aenderungen" className="text-blue underline underline-offset-2 hover:text-navy">
            Alle 174 Änderungen
          </a>{" "}
          zeigt die Belegantwort ohne Modelltext.
        </p>
        <p className="max-w-3xl text-sm text-body" data-testid="stored-link">
          Gespeicherte Vergleichsläufe vom 20. Dezember 2026 (gekennzeichnet, ohne Modellaufruf):{" "}
          <Link href="/change-analyst/gespeichert" className="text-blue underline underline-offset-2 hover:text-navy">
            Gespeicherte Läufe
          </Link>
        </p>
        <p className="max-w-3xl text-sm leading-relaxed text-body">
          Was hat sich zwischen zwei Fassungen der Analysenliste geändert, warum, und wo steht es? Eine neue,
          freigegebene Fassung wird hier importiert; danach läuft alles von selbst: Import der Datensätze,
          deterministischer Fassungsvergleich, Suchindex, ein Brief pro betroffener Position und das abschnittsweise
          Lesen des BAG-Kommentars durch ein lokales Sprachmodell. Werte stammen immer aus dem Vergleich der
          eingefrorenen Datensätze; jede Aussage führt zu ihrem Original.
        </p>
      </header>

      <WhyPanel />

      <ImportPanel editions={editions} unavailable={editionsError} onImported={imported} />

      {error ? (
        <div className="blocked space-y-1 rounded-md px-4 py-3 text-sm" data-testid="error" role="alert">
          <p className="font-semibold">{error.title}</p>
          <p>{error.detail}</p>
        </div>
      ) : null}

      {comparisons.length > 1 ? (
        <label className="block space-y-1 text-sm">
          <span className="block text-xs font-medium text-muted">Gespeicherter Vergleich</span>
          <select
            value={key}
            onChange={(e) => {
              setKey(e.target.value);
              setSelected(null);
            }}
            aria-label="Gespeicherter Vergleich"
            className="max-w-full rounded-md border border-line bg-card px-2 py-1.5 text-navy"
          >
            {comparisons.map((c) => (
              <option key={c.comparison_key} value={c.comparison_key}>
                {longDate(c.from_edition)} → {longDate(c.to_edition)} · {c.created_at} · {c.comparison_key.slice(0, 8)}
              </option>
            ))}
          </select>
        </label>
      ) : null}

      {view ? (
        <ComparisonOverview view={view} selected={selected} onSelect={setSelected} />
      ) : comparisons.length === 0 ? (
        <p className="text-sm text-body" data-testid="no-comparison">
          Noch kein Vergleich gespeichert. Importieren Sie oben die nächste freigegebene Fassung.
        </p>
      ) : null}

      {loadingPosition ? (
        <p className="text-sm text-body" role="status" data-testid="loading">
          Brief der Position {selected} wird geladen…
        </p>
      ) : null}

      {position ? (
        <div className="space-y-5" data-testid="brief">
          <PositionCard
            item={position.item}
            anchors={position.anchors}
            excerpts={position.excerpts}
            records={position.records}
            onOpen={setOpen}
            stale={position.current === false}
          />
          <ReasonPanel position={position.code} reason={position.reason} judged={position.reading_judged} onOpen={setOpen} />
          <AskWith
            codes={view ? view.positions.map((p) => p.code).filter((code) => code !== position.code) : []}
            value={withCode}
            onChange={setWithCode}
            loaded={pair ? pair.code : null}
            problem={partnerProblem}
          />
          {pair ? (
            <QuestionEvidence
              items={[position.item, pair.item]}
              anchors={[...position.anchors, ...pair.anchors]}
              from={position.from_edition}
              to={position.to_edition}
              onOpen={setOpen}
            />
          ) : null}
          <AgentPanel
            key={position.code + (pair ? "+" + pair.code : "")}
            positions={pair ? [position.code, pair.code] : [position.code]}
            from={position.from_edition}
            to={position.to_edition}
            comparison={position.comparison_key}
            recorded={0}
            items={pair ? [position.item, pair.item] : [position.item]}
            anchors={pair ? [...position.anchors, ...pair.anchors] : position.anchors}
            onOpen={setOpen}
            waiting={waiting}
            wordingInQuestion={pair !== null}
            carded={[position.item]}
          />
        </div>
      ) : null}

      <AdHocBrief editions={editions.filter((e) => e.stored).map((e) => e.effective_date)} onOpen={setOpen} />

      {open ? <SourceViewer anchor={open} onClose={() => setOpen(null)} /> : null}
    </div>
  );
}

const EXAMPLE = "4700.00, 1368.00, 6107.35";

/** Two API answers with the same content (a refresh that changed nothing). */
function same(a: unknown, b: unknown): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

/**
 * A brief for freely chosen positions between two stored editions, built on request (ADR-029, no
 * model): the path of the first milestone, kept beside the persisted comparison.
 */
function AdHocBrief({ editions, onOpen }: { editions: string[]; onOpen: (anchor: Anchor) => void }) {
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const picked = useRef(false);
  const [raw, setRaw] = useState(EXAMPLE);
  const [result, setResult] = useState<BriefResponse | null>(null);
  const [error, setError] = useState<Problem | null>(null);
  const [loading, setLoading] = useState(false);
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    // until the user picks, the pair follows the editions: after an import the newest two
    if (picked.current) return;
    setFrom(editions.length > 1 ? editions[editions.length - 2] : (editions[0] ?? ""));
    setTo(editions[editions.length - 1] ?? "");
  }, [editions]);

  useEffect(() => {
    if (!loading) return;
    const started = Date.now();
    const timer = setInterval(() => setElapsed(Math.round((Date.now() - started) / 1000)), 500);
    return () => clearInterval(timer);
  }, [loading]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    picked.current = true; // the submitted pair stays with its result, also after a later import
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

  if (editions.length < 2) return null;
  return (
    <details className="space-y-4 rounded-lg border border-line bg-card p-4" data-testid="adhoc">
      <summary className="cursor-pointer text-sm font-semibold text-navy">
        Brief für frei gewählte Positionen (ohne gespeicherten Vergleich, ohne Sprachmodell)
      </summary>
      <form onSubmit={submit} className="mt-3 grid gap-3 sm:grid-cols-[auto_auto_1fr_auto] sm:items-end">
        <label className="space-y-1 text-sm">
          <span className="block text-xs font-medium text-muted">Von Fassung</span>
          <select value={from} onChange={(e) => {
              picked.current = true;
              setFrom(e.target.value);
            }} aria-label="Von Fassung" className="rounded-md border border-line bg-card px-2 py-1.5 text-navy">
            {editions.map((d) => (
              <option key={d} value={d}>
                {longDate(d)}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-sm">
          <span className="block text-xs font-medium text-muted">Bis Fassung</span>
          <select value={to} onChange={(e) => {
              picked.current = true;
              setTo(e.target.value);
            }} aria-label="Bis Fassung" className="rounded-md border border-line bg-card px-2 py-1.5 text-navy">
            {editions.map((d) => (
              <option key={d} value={d}>
                {longDate(d)}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-sm">
          <span className="block text-xs font-medium text-muted">Positionen (BAG-Notation)</span>
          <input value={raw} onChange={(e) => setRaw(e.target.value)} aria-label="Positionen" required className="w-full rounded-md border border-line bg-card px-2 py-1.5 font-mono text-navy outline-none focus:border-sky" />
        </label>
        <button type="submit" disabled={loading || !from || !to} className="rounded-md bg-blue px-4 py-2 text-sm font-medium text-white transition hover:bg-navy disabled:opacity-50">
          {loading ? "Brief wird erstellt…" : "Brief erstellen"}
        </button>
      </form>
      {loading ? (
        <p className="text-sm text-body" data-testid="adhoc-loading" role="status">
          Der Brief wird erstellt ({elapsed} s).
        </p>
      ) : null}
      {error ? (
        <div className="blocked space-y-1 rounded-md px-4 py-3 text-sm" data-testid="adhoc-error" role="alert">
          <p className="font-semibold">{error.title}</p>
          <p>{error.detail}</p>
        </div>
      ) : null}
      {result ? (
        <div className="space-y-5" data-testid="adhoc-brief">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="chip-version" data-testid="run-id">
              Lauf {result.run_id}
            </span>
            <span className="chip-version" data-testid="timing">
              erstellt in {(result.timings.total_ms / 1000).toFixed(1)} s{result.timings.cold ? " (Kaltstart)" : ""}
            </span>
          </div>
          {result.brief.positions.map((item) => (
            <PositionCard
              key={item.code}
              item={item}
              anchors={result.anchors}
              excerpts={result.excerpts[item.bag_code] ?? []}
              records={result.records?.[item.bag_code] ?? []}
              onOpen={onOpen}
            />
          ))}
          <AgentPanel
            positions={result.request.positions}
            from={result.request.from}
            to={result.request.to}
            briefRunId={result.run_id}
            recorded={(result.brief as { recorded_answers?: unknown[] }).recorded_answers?.length ?? 0}
            items={result.brief.positions}
            anchors={result.anchors}
            onOpen={onOpen}
          />
          <Sources result={result} />
        </div>
      ) : null}
    </details>
  );
}

function Sources({ result }: { result: BriefResponse }) {
  return (
    <section className="space-y-2 rounded-lg border border-line bg-card p-5" data-testid="sources">
      <h2 className="text-sm font-semibold text-navy">Quellen dieses Briefs</h2>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="uppercase text-muted">
            <tr>
              <th className="py-1 pr-3">Rolle</th>
              <th className="py-1 pr-3">Fassung</th>
              <th className="py-1">Datei und SHA-256</th>
            </tr>
          </thead>
          <tbody>
            {result.brief.sources.map((s) => (
              <tr key={s.sha256} className="border-t border-line align-top">
                <td className="py-1.5 pr-3 text-body">{ROLE_LABELS[s.role] ?? s.role}</td>
                <td className="py-1.5 pr-3 text-body">{longDate(s.edition)}</td>
                <td className="py-1.5">
                  <a href={"/api/analyst/sources/" + s.sha256} className="text-blue underline underline-offset-2 hover:text-navy">
                    {s.path.split("/").pop()}
                  </a>
                  <span className="block font-mono text-muted" title={s.sha256}>
                    {s.sha256.slice(0, 16)}…
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
