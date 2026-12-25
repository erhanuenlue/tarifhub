"use client";

import { type ReactNode, useEffect, useState } from "react";

import {
  type Anchor,
  type CellsView,
  type PageView,
  type Problem,
  bffPath,
  CLAIM_LABELS,
  longDate,
  ROLE_LABELS,
} from "@/lib/analyst";

/**
 * The drill-down drawer of the Change Analyst: one claim's original, opened from the brief.
 *
 * A PDF claim shows its page as rendered by the Analyst API from the hash-checked local copy,
 * with the region of the claim marked (the position's line on a sheet, or the quoted sentence),
 * the page number as the viewer shows it, and two links: the same original served by this
 * installation (works offline) and the official BAG download. A workbook claim shows the
 * position's row: each cell's reference, the text the file stores, and the TP value after the
 * decimal contract. A source whose bytes no longer match the manifest is shown as an error,
 * with no link to it.
 */
export function SourceViewer({ anchor, onClose }: { anchor: Anchor; onClose: () => void }) {
  const header = (
    <>
      <p className="text-xs font-medium uppercase tracking-wide text-muted">
        {ROLE_LABELS[anchor.role] ?? anchor.role}
      </p>
      <h2 className="text-base font-semibold text-navy">
        {CLAIM_LABELS[anchor.claim] ?? anchor.claim}, Fassung {longDate(anchor.edition)}
      </h2>
      <p className="font-mono text-xs text-muted" title={anchor.document_sha256}>
        SHA-256 {anchor.document_sha256.slice(0, 16)}…
      </p>
    </>
  );
  return (
    <SourceDrawer header={header} onClose={onClose}>
      <OriginalPlace anchor={anchor} />
    </SourceDrawer>
  );
}

/** The drawer: a fixed header (what the original is) and the original below it. */
export function SourceDrawer({ header, onClose, children }: { header: ReactNode; onClose: () => void; children: ReactNode }) {
  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-ink-black/30" onClick={onClose}>
      <aside
        role="dialog"
        aria-label="Originalquelle"
        data-testid="viewer"
        className="flex h-full w-full max-w-3xl flex-col overflow-y-auto bg-card shadow-xl"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-line bg-card px-5 py-4">
          <div className="space-y-1">{header}</div>
          <button
            type="button"
            onClick={onClose}
            className="rounded px-2 py-1 text-sm text-body hover:bg-bg hover:text-navy"
          >
            Schliessen
          </button>
        </header>
        <div className="space-y-4 px-5 py-4">{children}</div>
      </aside>
    </div>
  );
}

/**
 * How the drawer shows a failed request. "problem": the API's own title and detail (the brief's
 * drawer). "fixed": only the fixed title of its status (the evidence answer, which shows no text a
 * service wrote: lib/evidence.ts problemTitle).
 */
export type ErrorText = "problem" | ((status: number) => string);

/**
 * The original of one anchor: its page with the marked place, or its workbook row. marks: the
 * cells of the row to mark (the evidence answer names them); official: the BAG download of a
 * workbook, linked beside the local copy.
 */
export function OriginalPlace({
  anchor,
  errors = "problem",
  marks,
  official,
}: {
  anchor: Anchor;
  errors?: ErrorText;
  marks?: string[];
  official?: string | null;
}) {
  const [page, setPage] = useState<number | null>(anchor.page);
  useEffect(() => setPage(anchor.page), [anchor]);
  const marked = page === anchor.page;
  // the key: another row starts empty, so no cell of the first source stands under the second's heading (A-02)
  const row = anchor.document_sha256 + "/" + anchor.position;
  if (anchor.mode === "cells") return <Cells key={row} anchor={anchor} errors={errors} marks={marks} official={official} />;
  return page !== null ? <Page anchor={anchor} page={page} marked={marked} onPage={setPage} errors={errors} /> : null;
}

function ErrorBox({ error, errors }: { error: Problem; errors: ErrorText }) {
  return (
    <div className="blocked space-y-1 rounded-md px-4 py-3 text-sm" data-testid="viewer-error">
      {errors === "problem" ? (
        <>
          <p className="font-semibold">{error.title}</p>
          <p>{error.detail}</p>
        </>
      ) : (
        <p className="font-semibold">{errors(error.status)}</p>
      )}
    </div>
  );
}

function Page({
  anchor,
  page,
  marked,
  onPage,
  errors,
}: {
  anchor: Anchor;
  page: number;
  marked: boolean;
  onPage: (page: number) => void;
  errors: ErrorText;
}) {
  const [view, setView] = useState<PageView | null>(null);
  const [error, setError] = useState<Problem | null>(null);
  useEffect(() => {
    let live = true;
    setView(null);
    setError(null);
    const query = new URLSearchParams();
    if (marked && anchor.find.length) {
      query.set("mode", anchor.mode);
      anchor.find.forEach((term) => query.append("find", term));
      // the occurrence the brief counted of a text printed more than once on the page (F05)
      if (anchor.mode === "text" && anchor.occurrence != null) query.set("occurrence", String(anchor.occurrence));
    }
    fetch("/api/analyst/sources/" + anchor.document_sha256 + "/pages/" + page + "?" + query)
      .then(async (res) => {
        const body = await res.json();
        if (!live) return;
        if (res.ok) setView(body as PageView);
        else setError({ ...(body as Problem), status: res.status });
      })
      .catch((err: Error) => live && setError({ title: "Nicht erreichbar", status: 0, detail: err.message }));
    return () => {
      live = false;
    };
  }, [anchor, page, marked]);

  // not found: the warning alone, no mark that could stand somewhere else on the page (F05)
  const missing = view !== null && marked && view.mode !== "none" && !view.found;
  const local = "/api/analyst/sources/" + anchor.document_sha256 + "#page=" + page;
  const official = anchor.bag_url ? anchor.bag_url.replace(/#page=\d+$/, "") + "#page=" + page : null;

  if (error) return <ErrorBox error={error} errors={errors} />;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <span className="font-medium text-navy" data-testid="viewer-page">
          Seite {page}
          {view ? " von " + view.pages : ""}
        </span>
        <span className="flex items-center gap-1">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => onPage(page - 1)}
            className="rounded border border-line px-2 py-1 text-xs text-body hover:text-navy disabled:opacity-40"
          >
            vorherige
          </button>
          <button
            type="button"
            disabled={view !== null && page >= view.pages}
            onClick={() => onPage(page + 1)}
            className="rounded border border-line px-2 py-1 text-xs text-body hover:text-navy disabled:opacity-40"
          >
            nächste
          </button>
          {!marked && anchor.page ? (
            <button
              type="button"
              onClick={() => onPage(anchor.page as number)}
              className="rounded border border-line px-2 py-1 text-xs text-blue hover:text-navy"
            >
              zur markierten Stelle (S. {anchor.page})
            </button>
          ) : null}
        </span>
      </div>
      {marked && anchor.text ? (
        <blockquote className="break-words rounded-md border-l-4 border-sky bg-bg px-3 py-2 text-sm text-body">
          {anchor.text}
        </blockquote>
      ) : null}
      {marked && anchor.stated ? (
        <p className="text-sm text-body">
          Auf der Seite: <span className="value-certified">{anchor.stated}</span>
        </p>
      ) : null}
      {missing ? (
        <p className="rounded-md bg-warning/10 px-3 py-2 text-sm text-warning" data-testid="viewer-not-found">
          Die Stelle wurde auf dieser Seite nicht vollständig gefunden; die Seite wird ohne Markierung
          gezeigt.
        </p>
      ) : null}
      {view ? (
        <div className="relative w-full border border-line" data-testid="viewer-image">
          {/* eslint-disable-next-line @next/next/no-img-element -- a page rendered by the Analyst API */}
          <img
            src={bffPath(view.image)}
            alt={"Seite " + page + " des Originals"}
            className="block w-full"
          />
          {/* A mark is the box of a word on the page. Its frame is an outline, drawn around the box:
              a border would lie inside it, on the first and last characters and the top of the digits.
              The corners are square: a browser smooths a rounded corner differently when it repaints
              the page than when it first paints it, and the marks have to be drawn the same every time
              (e2e-live/original-page.ts compares the row with reference screenshots, pixel for pixel). */}
          {(missing ? [] : view.boxes).map((box, i) => (
            <span
              key={i}
              data-testid="viewer-mark"
              className="pointer-events-none absolute bg-sky/20 outline outline-2 outline-sky"
              style={{
                left: box.x0 * 100 + "%",
                top: box.y0 * 100 + "%",
                width: (box.x1 - box.x0) * 100 + "%",
                height: (box.y1 - box.y0) * 100 + "%",
              }}
            />
          ))}
        </div>
      ) : (
        <p className="text-sm text-muted" data-testid="viewer-loading">
          Seite wird geladen…
        </p>
      )}
      <p className="flex flex-wrap gap-4 text-sm">
        <a href={local} target="_blank" rel="noreferrer" className="text-blue underline underline-offset-2 hover:text-navy">
          Original öffnen (lokal, hash-geprüft)
        </a>
        {official ? (
          <a href={official} target="_blank" rel="noreferrer" className="text-blue underline underline-offset-2 hover:text-navy">
            BAG-Original (bag.admin.ch)
          </a>
        ) : null}
      </p>
    </div>
  );
}

function Cells({
  anchor,
  errors,
  marks,
  official,
}: {
  anchor: Anchor;
  errors: ErrorText;
  marks?: string[];
  official?: string | null;
}) {
  const [view, setView] = useState<CellsView | null>(null);
  const [error, setError] = useState<Problem | null>(null);
  useEffect(() => {
    let live = true;
    setError(null); // the same row asked again, after a failure
    // the cells to mark are named: the row's view adds their columns where it does not show them anyway
    const named = (marks ?? []).map((cell) => "&cell=" + encodeURIComponent(cell)).join("");
    fetch(
      "/api/analyst/sources/" + anchor.document_sha256 + "/cells?position=" + encodeURIComponent(anchor.position) + named,
    )
      .then(async (res) => {
        const body = await res.json();
        if (!live) return;
        if (res.ok) setView(body as CellsView);
        else setError({ ...(body as Problem), status: res.status });
      })
      .catch((err: Error) => live && setError({ title: "Nicht erreichbar", status: 0, detail: err.message }));
    return () => {
      live = false;
    };
  }, [anchor, marks]);
  if (error) return <ErrorBox error={error} errors={errors} />;
  if (!view) return <p className="text-sm text-muted" data-testid="viewer-loading">Zeile wird gelesen…</p>;
  return (
    <div className="space-y-3" data-testid="cell-view">
      <p className="text-sm text-body">
        Blatt <span className="font-mono text-navy">{view.sheet}</span>, Zeile{" "}
        <span className="font-mono text-navy">{view.row}</span>, Position{" "}
        <span className="font-mono text-navy">{view.position}</span>
      </p>
      <table className="w-full text-left text-sm">
        <thead className="text-xs uppercase text-muted">
          <tr>
            <th className="py-1 pr-3">Spalte</th>
            <th className="py-1 pr-3">Zelle</th>
            <th className="py-1 pr-3">In der Datei gespeichert</th>
            <th className="py-1">Wert nach Dezimalvertrag</th>
          </tr>
        </thead>
        <tbody>
          {view.cells.map((cell) => (
            <tr
              key={cell.cell}
              className={"border-t border-line align-top" + (marks?.includes(cell.cell) ? " bg-sky/10 outline outline-2 outline-sky" : "")}
              data-testid={"cell-" + cell.cell}
              data-marked={marks ? String(marks.includes(cell.cell)) : undefined}
            >
              <td className="py-1.5 pr-3 text-body">{cell.column}</td>
              <td className="py-1.5 pr-3 font-mono text-navy">{cell.cell}</td>
              <td className="whitespace-pre-wrap break-words py-1.5 pr-3 font-mono text-xs text-body">
                {cell.raw ?? "leer"}
              </td>
              <td className="py-1.5">
                {cell.contract_value !== null ? <span className="value-certified">{cell.contract_value}</span> : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-xs text-muted">
        Die gespeicherte Zahl ist der Text der Arbeitsmappe; der Wert nach Dezimalvertrag ist die
        Umwandlung der Import-Pipeline (ADR-016), mit der auch die eingefrorenen Datensätze entstehen.
      </p>
      <a
        href={"/api/analyst/sources/" + anchor.document_sha256}
        className="text-sm text-blue underline underline-offset-2 hover:text-navy"
      >
        Arbeitsmappe herunterladen (lokal, hash-geprüft)
      </a>
      {official ? (
        <a
          href={official}
          target="_blank"
          rel="noreferrer"
          className="ml-4 text-sm text-blue underline underline-offset-2 hover:text-navy"
        >
          BAG-Original (bag.admin.ch)
        </a>
      ) : null}
    </div>
  );
}
