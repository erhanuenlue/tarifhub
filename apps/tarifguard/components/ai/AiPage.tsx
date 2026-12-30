"use client";

import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Header, useRoom, type ViewId, VIEWS } from "@/components/ai/Frame";
import { MeasurementView } from "@/components/ai/MeasurementView";
import { PreparationView } from "@/components/ai/PreparationView";
import { QuestionView } from "@/components/ai/QuestionView";
import { useQuestion } from "@/components/ai/useQuestion";
import { type Health, parseHealth } from "@/lib/ai-health";
import type { ComparisonInfo } from "@/lib/analyst";
import { problemTitle, SELECTIONS } from "@/lib/evidence";

const PATH = "/change-analyst";
const NONE = "Noch kein vorbereiteter Vergleich gespeichert.";

async function load(url: string): Promise<{ status: number; body: unknown }> {
  try {
    const res = await fetch(url, { cache: "no-store" });
    return { status: res.status, body: await res.json().catch(() => undefined) };
  } catch {
    return { status: 0, body: undefined };
  }
}

/**
 * /change-analyst: how an AI system works, on one page, with the names its steps have in AI engineering (ADR-013, ADR-037, notes of
 * 28 December 2026). Three views, chosen in the address (?ansicht=): «Vorbereitung», «Frage» (without it) and «Messung»; ?teil= names
 * the step of «Vorbereitung» or «Messung» that is open, so that a link can lead to it. The run of
 * a question lives here, above the views, so that changing the view neither stops nor loses it.
 */
export function AiPage() {
  const params = useSearchParams();
  const named = params.get("ansicht");
  const view: ViewId = VIEWS.find((v) => v.id === named)?.id ?? "frage";
  const { wide, zoom } = useRoom();

  const [health, setHealth] = useState<Health | null>(null);
  const [comparison, setComparison] = useState<ComparisonInfo | null>(null);
  const [missing, setMissing] = useState<string | null>(null);
  const [selection, setSelection] = useState(SELECTIONS[0]);
  useEffect(() => {
    let live = true;
    void load("/api/analyst/health").then((said) => live && setHealth(parseHealth(said.body) ?? { mock: false, route: null, model: null, configured: false }));
    void load("/api/analyst/comparisons").then((said) => {
      if (!live) return;
      const found = Array.isArray(said.body) ? (said.body as ComparisonInfo[]) : null;
      const current = found?.find((c) => c.current !== false) ?? found?.[0] ?? null;
      setComparison(current);
      setMissing(current ? null : found ? NONE : problemTitle(said.status));
    });
    return () => {
      live = false;
    };
  }, []);

  const question = useQuestion(health, comparison);
  const show = useCallback((next: ViewId, step?: string) => {
    const query = new URLSearchParams(next === "frage" ? {} : { ansicht: next, ...(step ? { teil: step } : {}) }).toString();
    window.history.pushState(null, "", PATH + (query ? "?" + query : ""));
  }, []);

  // Leave room for the mock banner above the training chart and its footer.
  const fitNotice = health?.mock && view === "messung" && params.get("teil") === "finetuning";
  return (
    <div lang="de" className={`ai-page bg-card ${fitNotice ? "" : "min-h-screen"}`} data-testid="ai-page" data-view={view}>
      <div className={`relative mx-auto flex max-w-[1280px] flex-col px-4 sm:px-8 xl:px-16 ${fitNotice ? "" : "wide:min-h-[720px]"}`} style={{ zoom }}>
        <Header view={view} onView={(next) => show(next)} />
        <main id="ansicht" role="tabpanel" aria-labelledby={"ansicht-" + view} className="flex min-w-0 flex-1 flex-col">
          {/* never taken away: its run, the chosen step and what is open stay while another view is looked at */}
          <div hidden={view !== "frage"} className={view === "frage" ? "flex min-w-0 flex-1 flex-col" : undefined}>
            <QuestionView
              health={health}
              comparison={comparison}
              missing={missing}
              selection={selection}
              onSelect={(s) => {
                if (s.id === selection.id) return;
                question.clear();
                setSelection(s);
              }}
              answer={question.answer}
              run={question.run}
              onAsk={() => void question.ask(selection)}
              onStored={() => void question.openStored(selection)}
              wide={wide}
              go={show}
            />
          </div>
          {view === "vorbereitung" ? <PreparationView step={params.get("teil")} onStep={(id) => show(view, id)} /> : null}
          {view === "messung" ? <MeasurementView step={params.get("teil")} onStep={(id) => show(view, id)} /> : null}
        </main>
      </div>
    </div>
  );
}
