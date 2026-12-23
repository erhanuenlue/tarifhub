"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  type EditionsResponse,
  type ImportJob,
  type Problem,
  longDate,
  STEP_STATUS_LABELS,
  stepSummary,
} from "@/lib/analyst";

/**
 * The editions of the installation and the import of an approved one (ADR-035, accepted).
 *
 * The page shows which editions are in the tariff database and offers the next approved one
 * (listed and hash-pinned in the manifest, its originals already verified) for import. One click
 * starts the job on the Analyst API; from there everything runs by itself: the normal manifest
 * import of the records, the edition comparison, the passage index, a brief per affected position
 * and the section-wise reading of the commentary by the local model. The panel follows the job's
 * steps until it ends. "Erneut importieren" runs the same job again on unchanged files: its report
 * shows that nothing was written twice.
 *
 * When the API cannot list the editions or read the import jobs, the panel names the problem in
 * its error box, so the user can fix the cause (issue #157). It offers no import when the editions
 * are unknown or the API answers 503 (no store configured, "Speicher nicht eingerichtet"): a start
 * would be refused the same way. A 502 of the console's proxy (API unreachable) may pass, so the
 * import stays offered then.
 */
export function ImportPanel({
  editions,
  unavailable = null,
  onImported,
}: {
  editions: EditionsResponse["editions"];
  /** The problem of a failed editions request: shown here, and no import is offered. */
  unavailable?: Problem | null;
  /** Called once per finished job, with the job: its report names the comparison it built. */
  onImported: (job: ImportJob) => void;
}) {
  const [job, setJob] = useState<ImportJob | null>(null);
  const [error, setError] = useState<Problem | null>(null);
  // the problem of the first read of the import jobs (a missing store, for one)
  const [blocked, setBlocked] = useState<Problem | null>(null);
  const [starting, setStarting] = useState(false);
  const finished = useRef<string | null>(null);

  const poll = useCallback(async () => {
    const res = await fetch("/api/analyst/imports/latest", { cache: "no-store" });
    if (res.status === 404) return null;
    const body = await res.json();
    if (!res.ok) throw body as Problem;
    return body as ImportJob;
  }, []);

  useEffect(() => {
    poll()
      .then((found) => {
        setJob(found);
        if (found && found.status !== "running") finished.current = found.job_id;
      })
      .catch((err) => setBlocked(asProblem(err)));
  }, [poll]);

  useEffect(() => {
    if (job?.status !== "running") return;
    const timer = setInterval(() => {
      poll()
        .then((found) => {
          if (!found) return;
          setJob(found);
          if (found.status !== "running" && finished.current !== found.job_id) {
            finished.current = found.job_id;
            onImported(found);
          }
        })
        .catch((err: Problem) => setError(err));
    }, 3000);
    return () => clearInterval(timer);
  }, [job?.status, poll, onImported]);

  async function start(edition: string) {
    setStarting(true);
    setError(null);
    try {
      const res = await fetch("/api/analyst/imports", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ edition }),
      });
      const body = await res.json();
      if (!res.ok) setError(body as Problem);
      else setJob(body as ImportJob);
    } catch (err) {
      setError({ title: "Analyst-Dienst nicht erreichbar", status: 0, detail: (err as Error).message });
    } finally {
      setStarting(false);
    }
  }

  const problem = error ?? blocked ?? unavailable;
  const importable = !unavailable && blocked?.status !== 503;
  const stored = editions.filter((e) => e.stored);
  const next = importable ? editions.find((e, i) => !e.stored && i > 0 && editions[i - 1].stored) : undefined;
  const last = stored[stored.length - 1];
  const running = job?.status === "running";
  const added = (job?.report?.added ?? null) as Record<string, number> | null;

  return (
    <section className="space-y-3 rounded-lg border border-line bg-card p-5" data-testid="import-panel">
      <h2 className="flex flex-wrap items-baseline gap-2 text-sm font-semibold text-navy">
        Fassungen und Import
        <span className="text-xs font-normal text-muted">amtliche BAG-Dateien, per SHA-256 im Manifest festgelegt</span>
      </h2>
      <ul className="space-y-1 text-sm" data-testid="editions">
        {editions.map((e) => (
          <li key={e.effective_date} className="flex flex-wrap items-center gap-2" data-testid={"edition-" + e.effective_date}>
            <span className="w-40 font-medium text-navy">{longDate(e.effective_date)}</span>
            {e.stored ? (
              <span className="rounded-full bg-success/10 px-2 py-0.5 text-xs font-medium text-success">
                importiert · {e.positions} Positionen
              </span>
            ) : (
              <span className="rounded-full bg-warning/10 px-2 py-0.5 text-xs font-medium text-warning">
                freigegeben, nicht importiert
              </span>
            )}
            <span className="text-xs text-muted">{e.documents.length} Dokumente</span>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2">
        {next ? (
          <button
            type="button"
            onClick={() => start(next.effective_date)}
            disabled={running || starting}
            data-testid="import-start"
            className="rounded-md bg-blue px-4 py-2 text-sm font-medium text-white transition hover:bg-navy disabled:opacity-50"
          >
            Fassung {longDate(next.effective_date)} importieren
          </button>
        ) : null}
        {importable && !next && last && stored.length > 1 ? (
          <button
            type="button"
            onClick={() => start(last.effective_date)}
            disabled={running || starting}
            data-testid="import-again"
            className="rounded-md border border-line px-4 py-2 text-sm text-blue transition hover:border-blue hover:text-navy disabled:opacity-50"
          >
            Fassung {longDate(last.effective_date)} erneut importieren (Prüfung: nichts doppelt)
          </button>
        ) : null}
      </div>
      {problem ? (
        <div className="blocked space-y-1 rounded-md px-4 py-3 text-sm" role="alert" data-testid="import-error">
          <p className="font-semibold">{problem.title}</p>
          <p>{problem.detail}</p>
        </div>
      ) : null}
      {job ? (
        <div className="space-y-2" data-testid="import-job">
          <p className="flex flex-wrap items-center gap-2 text-xs text-muted">
            <span className="chip-version" title="Lauf-ID des Imports: dieselbe im Trace">
              {job.job_id}
            </span>
            <span>Fassung {longDate(job.edition)}</span>
            <span data-testid="import-status">{STEP_STATUS_LABELS[job.status] ?? job.status}</span>
          </p>
          <ol className="space-y-1 text-sm">
            {job.steps.map((s) => (
              <li key={s.step} className="grid grid-cols-[1.5rem_1fr] items-baseline gap-x-2 sm:grid-cols-[1.5rem_14rem_8rem_1fr] sm:gap-2" data-testid={"step-" + s.step}>
                <span className="text-xs text-muted">{STEPS_ORDER.indexOf(s.step) + 1}.</span>
                <span className="text-body">{s.label}</span>
                <span className={"max-sm:col-start-2 text-xs font-medium " + (TONE[s.status] ?? "text-muted")}>
                  {STEP_STATUS_LABELS[s.status] ?? s.status}
                  {s.seconds !== undefined ? " · " + s.seconds + " s" : ""}
                </span>
                <span className="max-sm:col-start-2 text-xs text-muted">
                  {stepSummary(s)}
                  {s.status === "failed" && typeof s.detail === "string" ? " " + s.detail : ""}
                </span>
              </li>
            ))}
          </ol>
          {added ? (
            <p className="rounded-md bg-bg px-3 py-2 text-xs text-body" data-testid="import-added">
              Neu geschrieben in diesem Lauf: {added.records ?? 0} Tarifdatensätze, {added.index_passage ?? 0} Passagen,{" "}
              {added.index_embedding ?? 0} Einbettungen, {added.index_revision ?? 0} Indexrevisionen, {added.store_section_reading ?? 0}{" "}
              Abschnittslesungen, {added.store_model_call ?? 0} Modellaufrufe, {added.store_comparison ?? 0} Vergleiche,{" "}
              {added.store_position_brief ?? 0} Briefs.
            </p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

/** A thrown problem document as it is, anything else (a network error) as an unreachable service. */
function asProblem(err: unknown): Problem {
  if (err && typeof err === "object" && "title" in err && "status" in err) return err as Problem;
  return { title: "Analyst-Dienst nicht erreichbar", status: 0, detail: String((err as Error)?.message ?? err) };
}

const STEPS_ORDER = ["tariffs", "comparison", "index", "briefs", "reading", "reasons"];

const TONE: Record<string, string> = {
  done: "text-success",
  already_present: "text-success",
  running: "text-blue",
  partial: "text-warning",
  failed: "text-error",
  pending: "text-muted",
};
