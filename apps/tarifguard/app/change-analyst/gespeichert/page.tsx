"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ROUTE_LABELS, usd } from "@/lib/agent-search";
import { longDate } from "@/lib/analyst";
import { problemTitle } from "@/lib/evidence";
import {
  DURATION_NOTE,
  LIST_UNREADABLE,
  parseStoredList,
  PATH_LABELS,
  STATE_TEXTS,
  STORED_ORIGIN,
  type StoredList,
  type StoredRow,
  storedHref,
  WAY_LABELS,
} from "@/lib/stored-runs";

/**
 * The stored runs of 20 December 2026 side by side (GET /api/analyst/stored-runs): the twelve live
 * runs of docs/evidence/2026-12-20-agent-live/, eight of the product page and four of the comparison
 * page, each with its cell, page and way, pair, route, model, searches, tokens, cost and duration as
 * the stored files hold them, and a link that opens it. A run whose file differs from its pin, whose
 * commentary sentence is no longer approved or whose shape is not that day's is listed with a fixed
 * reason and cannot be opened. Nothing on this page was generated now, and no word of it is a model's.
 */
export default function StoredRunsPage() {
  const [list, setList] = useState<StoredList | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    fetch("/api/analyst/stored-runs", { cache: "no-store" })
      .then(async (res) => {
        if (!live) return;
        if (!res.ok) return setFailure(res.status === 503 ? LIST_UNREADABLE : problemTitle(res.status));
        const parsed = parseStoredList(await res.json().catch(() => undefined));
        if (!parsed) return setFailure(LIST_UNREADABLE);
        setList(parsed);
      })
      .catch(() => live && setFailure(problemTitle(0)));
    return () => {
      live = false;
    };
  }, []);

  return (
    <div className="space-y-6" lang="de">
      <header className="space-y-2">
        <h1 className="text-xl font-semibold text-navy">
          Gespeicherte Vergleichsläufe{list ? " vom " + longDate(list.date) : ""}
        </h1>
        <p className="max-w-3xl text-sm leading-relaxed text-body">
          Zwölf Läufe, die an diesem Tag live liefen, auf beiden Routen: acht auf der Produktseite (Belegantwort) und vier
          auf dem Vergleichsweg, auf dem ein Modell die Antwort schreibt. Sie sind{" "}
          <span className="font-semibold">{STORED_ORIGIN}</span>: aus gespeicherten, per SHA-256 festgehaltenen Dateien
          gezeigt, nicht jetzt erzeugt. Beim Öffnen wird kein Modell, kein Anbieter und keine Prüfung gefragt.
        </p>
        <p className="text-sm text-body">
          <Link href="/change-analyst" className="text-blue underline underline-offset-2 hover:text-navy">
            Zur Produktseite
          </Link>
          {" · "}
          <Link href="/change-analyst/vergleichsarm" className="text-blue underline underline-offset-2 hover:text-navy">
            Zum Vergleichsweg
          </Link>
        </p>
      </header>

      {failure ? (
        <div className="blocked rounded-md px-4 py-3 text-sm" role="alert" data-testid="stored-list-failure">
          <p className="font-semibold">{failure}</p>
        </div>
      ) : null}

      {list ? (
        <div className="overflow-x-auto rounded-lg border border-line bg-card">
          <table className="w-full text-left text-xs" data-testid="stored-list">
            <thead className="text-muted">
              <tr>
                <th className="px-3 py-2 font-medium">Lauf</th>
                <th className="px-3 py-2 font-medium">Seite und Weg</th>
                <th className="px-3 py-2 font-medium">Paar</th>
                <th className="px-3 py-2 font-medium">Route</th>
                <th className="px-3 py-2 font-medium">Modell</th>
                <th className="px-3 py-2 font-medium">Nachsuchen (ausgeführt / Aufträge)</th>
                <th className="px-3 py-2 font-medium">Tokens ein / aus</th>
                <th className="px-3 py-2 font-medium">Kosten</th>
                <th className="px-3 py-2 font-medium">Dauer</th>
                <th className="px-3 py-2 font-medium">Öffnen</th>
              </tr>
            </thead>
            <tbody>
              {list.runs.map((row) => (
                <Row key={row.cell} row={row} />
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      {list ? (
        <p className="text-xs text-muted" data-testid="stored-duration-note">
          {DURATION_NOTE}
        </p>
      ) : null}
    </div>
  );
}

function Row({ row }: { row: StoredRow }) {
  const f = row.figures;
  // the comparison page has one way, which its label names already
  const way = !row.path
    ? "–"
    : row.path === "vergleich"
      ? PATH_LABELS.vergleich
      : `${PATH_LABELS.produkt}, ${WAY_LABELS[row.search_way ?? ""] ?? row.search_way}`;
  return (
    <tr className="border-t border-line align-top" data-testid="stored-row" data-cell={row.cell} data-state={row.state}>
      <td className="px-3 py-2 font-mono text-navy" data-testid="stored-row-cell">{row.cell}</td>
      <td className="px-3 py-2" data-testid="stored-row-way">{way}</td>
      <td className="px-3 py-2" data-testid="stored-row-pair">
        {row.pair ? `${row.pair} (${(row.positions ?? []).join(" und ")})` : "–"}
      </td>
      <td className="px-3 py-2" data-testid="stored-row-route">{row.route ? ROUTE_LABELS[row.route] : "–"}</td>
      <td className="px-3 py-2 font-mono" data-testid="stored-row-model">{row.model ?? "–"}</td>
      <td className="px-3 py-2 font-mono" data-testid="stored-row-searches">
        {f && f.model_searches !== null ? `${f.model_searches} / ${f.model_requests}` : "–"}
      </td>
      <td className="whitespace-nowrap px-3 py-2 font-mono" data-testid="stored-row-tokens">
        {f ? `${f.input_tokens} / ${f.output_tokens}` : "–"}
      </td>
      <td className="px-3 py-2 font-mono" data-testid="stored-row-cost">
        {f ? usd(f.model_usd) + (f.cost_complete ? "" : " (unvollständig)") : "–"}
        {f && f.judges_usd > 0 ? <span className="block">Prüfmodelle {usd(f.judges_usd)}</span> : null}
      </td>
      <td className="whitespace-nowrap px-3 py-2 font-mono" data-testid="stored-row-duration">
        {f ? `${(f.elapsed_ms / 1000).toFixed(1)} s` : "–"}
      </td>
      <td className="px-3 py-2" data-testid="stored-row-open">
        {row.state === "shown" && row.path ? (
          <Link href={storedHref(row)} className="text-blue underline underline-offset-2 hover:text-navy" data-testid="stored-open">
            {STATE_TEXTS.shown}
          </Link>
        ) : (
          <span className="text-error" data-testid="stored-row-reason">{STATE_TEXTS[row.state]}</span>
        )}
      </td>
    </tr>
  );
}
