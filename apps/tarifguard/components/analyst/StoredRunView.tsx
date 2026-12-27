"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { AgentPanel } from "@/components/analyst/AgentPanel";
import { AgentSearchView } from "@/components/analyst/AgentSearchView";
import { EvidenceAnswerView } from "@/components/analyst/EvidenceAnswerView";
import { EvidenceSourceViewer } from "@/components/analyst/EvidenceSourceViewer";
import { OrderView } from "@/components/analyst/OrderView";
import { OpenPoints } from "@/components/analyst/PositionCard";
import { QuestionEvidence } from "@/components/analyst/QuestionEvidence";
import { SourceViewer } from "@/components/analyst/SourceViewer";
import { WhoWrites } from "@/components/analyst/WhoWrites";
import { ROUTE_LABELS } from "@/lib/agent-search";
import { type Anchor, longDate } from "@/lib/analyst";
import { problemTitle, type SourceRef } from "@/lib/evidence";
import {
  agentForView,
  APPROVALS_LINE,
  finalView,
  LATER_LINE,
  orderForView,
  pageAndWay,
  parseStoredRun,
  pathOfCell,
  RUN_UNREADABLE,
  STATE_TEXTS,
  STORED_NOTICE,
  STORED_ORIGIN,
  type StoredComparisonRun,
  type StoredPath,
  type StoredProductRun,
  type StoredRun,
} from "@/lib/stored-runs";

/**
 * One stored run of 20 December 2026, opened from the list /change-analyst/gespeichert. The page
 * asks the API for the run's files (GET /api/analyst/stored-runs/{cell}) and nothing else, and only
 * for a cell that opens under it: no model, provider or judge is asked, and no button starts
 * anything. It is drawn by the console's own answer components from the stored data, in the shape of
 * its day, under the label GESPEICHERT with route, model, the run's own date and its ID, and the
 * fixed line that says what opening it did not do.
 *
 * A product run (P01 to P08, under /change-analyst/gespeichert/) shows the page's end state of that
 * run: the model's order, the evidence answer and, for the way "Agent", the search decision. A
 * comparison run (V01 to V04, under /change-analyst/vergleichsarm/gespeichert/, the comparison
 * page's subtree, because a model wrote its statements) shows the question's evidence from the stored
 * briefs, the agent's panel with the stored run, its statements on the panel's AI surface, and last the
 * open points of the briefs.
 */
export function StoredRunPage({ path }: { path: StoredPath }) {
  const params = useParams<{ cell: string }>();
  const cell = params?.cell ?? "";
  const [run, setRun] = useState<StoredRun | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setRun(null);
    // a run of the other page is not asked for: the product page never receives a model's statements
    const own = pathOfCell(cell) === path;
    setFailure(own ? null : RUN_UNREADABLE);
    if (!own) return undefined;
    fetch("/api/analyst/stored-runs/" + encodeURIComponent(cell), { cache: "no-store" })
      .then(async (res) => {
        if (!live) return;
        if (!res.ok) return setFailure(problemTitle(res.status));
        const parsed = parseStoredRun(await res.json().catch(() => undefined));
        if (!parsed || parsed.cell !== cell) return setFailure(RUN_UNREADABLE);
        if (parsed.path !== undefined && parsed.path !== path) return setFailure(RUN_UNREADABLE);
        setRun(parsed);
      })
      .catch(() => live && setFailure(problemTitle(0)));
    return () => {
      live = false;
    };
  }, [cell, path]);

  return (
    <div className="space-y-6" lang="de" data-testid="stored-run-page" data-cell={cell}>
      <header className="space-y-1">
        <h1 className="text-xl font-semibold text-navy">Gespeicherter Lauf {cell}</h1>
        <p className="text-sm text-body">
          <Link href="/change-analyst/gespeichert" className="text-blue underline underline-offset-2 hover:text-navy" data-testid="stored-back">
            Alle gespeicherten Läufe
          </Link>
        </p>
      </header>
      {failure ? (
        <div className="blocked rounded-md px-4 py-3 text-sm" role="alert" data-testid="stored-failure">
          <p className="font-semibold">{failure}</p>
        </div>
      ) : null}
      {run && run.served === null ? (
        <div className="blocked rounded-md px-4 py-3 text-sm" role="alert" data-testid="stored-withheld" data-state={run.state}>
          <p className="font-semibold">{STATE_TEXTS[run.state]}</p>
        </div>
      ) : null}
      {run && run.served !== null ? <StoredRunView run={run} /> : null}
    </div>
  );
}

export function StoredRunView({ run }: { run: StoredProductRun | StoredComparisonRun }) {
  return (
    <div className="space-y-5" data-testid="stored-run" data-path={run.path}>
      <section className="space-y-2 rounded-lg border border-line bg-card p-4 text-sm" data-testid="stored-head">
        <p className="flex flex-wrap items-center gap-2" data-testid="stored-label" data-origin={STORED_ORIGIN}>
          <span className="chip-version font-semibold" data-testid="stored-origin">
            {STORED_ORIGIN}
          </span>
          <span data-testid="stored-route">{ROUTE_LABELS[run.route]}</span>
          <span className="font-mono" data-testid="stored-model">
            {run.model}
          </span>
          <span data-testid="stored-date" data-date={run.date}>
            {longDate(run.date)}
          </span>
          <span className="font-mono" data-testid="stored-id">
            {run.run_id}
          </span>
        </p>
        <p className="text-xs text-muted" data-testid="stored-where">
          {pageAndWay(run)}, Paar {run.pair} ({(run.positions ?? []).join(" und ")})
        </p>
        <p className="text-body" data-testid="stored-notice">
          {STORED_NOTICE}
        </p>
        {run.path === "vergleich" ? (
          <p className="text-body" data-testid="who-writes">
            <span className="font-semibold text-navy">Diese Antwort hat ein Sprachmodell (KI) geschrieben.</span> Auch eine
            bestätigte Aussage kann falsch oder unvollständig belegt sein.
          </p>
        ) : null}
        {run.path === "produkt" ? (
          <p className="text-body" data-testid="stored-later">
            {LATER_LINE}
          </p>
        ) : null}
        {run.path === "produkt" && run.approvals_changed ? (
          <p className="rounded-md bg-warning/10 px-3 py-2 font-medium text-body" data-testid="stored-approvals">
            {APPROVALS_LINE}
          </p>
        ) : null}
      </section>
      {run.path === "produkt" ? <StoredProduct run={run} /> : <StoredComparison run={run} />}
    </div>
  );
}

function StoredProduct({ run }: { run: StoredProductRun }) {
  const [open, setOpen] = useState<SourceRef | null>(null);
  const view = finalView(run.served);
  return (
    <div className="space-y-5">
      <div className="space-y-2">
        <WhoWrites answer={view.answer} agent={view.agent ? agentForView(view.agent) : null} />
        <OrderView facts={view.order ? orderForView(view.order) : null} />
      </div>
      <EvidenceAnswerView answer={view.answer} onOpen={setOpen} />
      {view.agent ? <AgentSearchView facts={agentForView(view.agent)} /> : null}
      {open ? <EvidenceSourceViewer source={open} onClose={() => setOpen(null)} /> : null}
    </div>
  );
}

function StoredComparison({ run }: { run: StoredComparisonRun }) {
  const [open, setOpen] = useState<Anchor | null>(null);
  const { briefs } = run.served;
  const items = briefs.map((b) => b.item);
  const anchors = briefs.flatMap((b) => b.anchors);
  const { from_edition: from, to_edition: to, comparison_key: comparison } = briefs[0];
  return (
    <div className="space-y-5">
      <QuestionEvidence items={items} anchors={anchors} from={from} to={to} onOpen={setOpen} />
      <AgentPanel
        positions={briefs.map((b) => b.code)}
        from={from}
        to={to}
        comparison={comparison}
        recorded={0}
        items={items}
        anchors={anchors}
        onOpen={setOpen}
        wordingInQuestion={briefs.length > 1}
        stored={run.served.run}
      />
      {items
        .filter((item) => item.open_points.length)
        .map((item) => (
          <article
            key={item.bag_code}
            aria-label={"Position " + item.bag_code}
            className="space-y-3 rounded-lg border border-line bg-card p-5"
          >
            <h2 className="flex flex-wrap items-baseline gap-3">
              <span className="font-mono text-lg font-semibold text-navy">{item.bag_code}</span>
              <span className="text-sm text-body">{item.designation}</span>
            </h2>
            <OpenPoints points={item.open_points} />
          </article>
        ))}
      {open ? <SourceViewer anchor={open} onClose={() => setOpen(null)} /> : null}
    </div>
  );
}
