"use client";

import type { ReactNode } from "react";

import { Footer, Head, Rail, type Tile, TITLE } from "@/components/ai/Frame";
import { StageHead } from "@/components/ai/PreparationView";
import { capital, inWords } from "@/lib/ai-words";
import { longDate } from "@/lib/analyst";
import { MEASURED as M } from "@/lib/measurements";

/**
 * The view «Messung»: what each step was measured to do, from finished evaluations. It runs nothing and measures nothing. Every
 * number stands in lib/measurements.json, which a generator reads from the committed evidence and a test holds to it; the words
 * around the numbers are Erhan's. Each measurement has its own basis, so no two are added up.
 */
const of = (n: number, all: number) => `${n} von ${all}`;
const passing = M.check.judges.filter((j) => j.meets).length;
const TILES: Tile[] = [
  { id: "suche", name: "Suche", term: "Context Recall", note: of(M.search.ours, M.search.of), look: "code", strong: true },
  { id: "agent", name: "Agent", term: "Gelöste Fälle", note: of(M.agent.large.agent, M.agent.large.of), look: "code", strong: true },
  { id: "entwurf", name: "Entwurf", term: "Faithfulness", note: of(M.draft.full, M.draft.statements), look: "code", strong: true },
  { id: "pruefung", name: "Prüfung", term: "Cohens Kappa", note: of(passing, M.check.judges.length), look: "code", strong: true },
  { id: "antwort", name: "Antwort", term: "Human Evaluation", note: "3 Runden", look: "code", strong: true },
  { id: "finetuning", name: "Finetuning", term: "LoRA-Experiment", note: "offen", look: "apart", strong: true },
];

const VALUE = "whitespace-nowrap font-mono text-lg font-semibold leading-6 tracking-[-0.03em] text-navy";

interface BarRow {
  name: string;
  part: number;
  value: string;
  best?: boolean;
}

/** One row: what it is, its picture and its number. In a narrow window the picture stands below the two. */
const rowOf = (columns: string) => "flex flex-wrap items-center gap-x-4 gap-y-1 text-[17px] leading-6 text-body " + columns;
const WIDE_ROW = rowOf("wide:grid wide:grid-cols-[266px_1fr_116px] wide:gap-x-5");
const NARROW_ROW = rowOf("sm:grid sm:grid-cols-[150px_1fr_92px]");

/** Bars with their numbers written beside them; the one the text speaks of in navy. */
function Bars({ rows, mark, narrow = false, tight = false }: { rows: BarRow[]; mark?: number; narrow?: boolean; tight?: boolean }) {
  return (
    <div className={"grid " + (tight ? "gap-y-[7px]" : "gap-y-2.5")} data-testid="bars">
      {rows.map((r) => (
        <div key={r.name} className={narrow ? NARROW_ROW : WIDE_ROW} data-testid="bar">
          <span className={"min-w-0 flex-1 " + (r.best ? "font-semibold text-navy" : "")}>{r.name}</span>
          <span aria-hidden className={"relative order-last h-[22px] w-full rounded bg-sky/5 " + (narrow ? "sm:order-none" : "wide:order-none")}>
            <i className={"ai-grow absolute inset-y-0 left-0 rounded " + (r.best ? "bg-navy" : "bg-sky/30")} style={{ width: 100 * r.part + "%" }} />
            {mark === undefined ? null : <u className="absolute -inset-y-[7px] w-0 border-l-[2.5px] border-sky no-underline" style={{ left: 100 * mark + "%" }} />}
          </span>
          <span className={VALUE}>{r.value}</span>
        </div>
      ))}
    </div>
  );
}
const share = (name: string, [n, all]: [number, number], best = false): BarRow => ({ name, part: n / all, value: of(n, all), best });

const B = ({ children }: { children: ReactNode }) => <b className="font-semibold text-navy">{children}</b>;

/** What limits a number stands beside it, and where it comes from below. */
function Notes({ notes, source, wide = false }: { notes: ReactNode[]; source: string; wide?: boolean }) {
  return (
    <>
      <div className={"mt-5 grid gap-x-12 gap-y-4 " + (notes.length > 1 ? (wide ? "wide:grid-cols-[2fr_3fr]" : "wide:grid-cols-2") : "max-w-[1060px]")}>
        {notes.map((note, i) => (
          <p key={i} className="border-l-4 border-sky pl-[18px] text-base leading-6 text-body" data-testid="limit">
            {note}
          </p>
        ))}
      </div>
      {/* tracked tighter: Linux sets this face wider than macOS, and a second line pushes a step past 1280 x 720 */}
      <p className="mt-2 pl-[22px] font-mono text-[13px] leading-5 tracking-[-0.02em] text-body [overflow-wrap:anywhere]" data-testid="source-path">
        Nachweis: {source}
      </p>
    </>
  );
}

function SearchStage() {
  const s = M.search;
  return (
    <>
      <StageHead who={`${s.of} Suchfragen, 25. Dezember 2026`} title={`Bei ${of(s.ours, s.of)} Fragen liegen alle Belege in den ersten fünf Stellen`} />
      <div className="mt-[26px]">
        <Bars rows={[share("Nur Wörter (BM25)", [s.words, s.of]), share("Unsere Suche, Wörter und Sinn", [s.ours, s.of], true), share("Zusätzlich mit Reranker", [s.reranked, s.of])]} />
      </div>
      <Notes
        notes={[<><B>Grenze:</B> Die Fragen waren leicht. Nach der vorher festgelegten Regel ist kein Verfahren klar besser, darum blieb unsere Suche unverändert.</>]}
        source="docs/evidence/2026-12-25-search-questions"
      />
    </>
  );
}

function AgentStage() {
  const { small, large, page } = M.agent;
  const LAB = "mb-2 text-[17px] font-semibold leading-6 text-navy";
  const SUB = "mt-2 text-base leading-6 text-navy";
  return (
    <>
      <StageHead who="Zwei Versuche mit Claude Opus 5.5 im November 2026, je ein Lauf" title="Im kleinen Versuch lag der Agent vorn, im grösseren gleichauf" />
      <div className="mt-[18px] grid gap-x-16 gap-y-6 wide:grid-cols-2">
        <div>
          <h3 className={LAB}>Kleiner Versuch: Belege gefunden, in {small.evidenceCases} Fällen</h3>
          <Bars narrow tight rows={["5 Stellen fest", "10 Stellen fest", "Agent"].map((name, i) => share(name, [small.evidence[i], small.evidenceOf], i === 2))} />
          <p className={SUB}>
            Gelöst: {small.solved[0]}, {small.solved[1]} und {small.solved[2]} von {small.cases} Fällen. Zum fünften Fall gibt es keinen Beleg.
          </p>
        </div>
        <div>
          <h3 className={LAB}>Grösserer Versuch: Fälle gelöst, von {large.of}</h3>
          <Bars narrow tight rows={[share("10 Stellen fest", [large.fixed, large.of]), share("Agent", [large.agent, large.of], true), share("Erweiterter Agent", [large.extended, large.of])]} />
          <p className={SUB}>Erweitert heisst: Das Modell schreibt zuerst auf, was die Frage braucht und was davon noch fehlt.</p>
        </div>
      </div>
      <Notes
        wide
        notes={[
          <><B>Folge:</B> Ein Vorteil ist nicht nachgewiesen, auch nicht für die Erweiterung. Standard ist die einfache Suche.</>,
          <><B>Die gültige Antwort</B> baut Code. Mit dem Agenten der Seite «Alle 174 Änderungen» blieb sie darum in {of(page.same, page.of)} Läufen gleich und kam nur später.</>,
        ]}
        source="docs/evidence/2026-11-21-phase3-E-comparison.md und 2026-12-21-search-ways, docs/architecture/10-quality-and-evaluation.md"
      />
    </>
  );
}

function DraftStage() {
  const d = M.draft;
  const row = (name: string, n: number, full: boolean) => (
    <div className={rowOf("wide:grid wide:grid-cols-[130px_auto_40px] wide:justify-start wide:gap-x-5 xl:grid-cols-[170px_auto_60px]")}>
      <span className="flex-1">{name}</span>
      <span aria-hidden className="order-last flex w-full flex-wrap gap-[5px] wide:order-none wide:w-[calc(36*var(--cell)+35*var(--gap))] wide:flex-nowrap wide:gap-[var(--gap)] wide:[--cell:16px] wide:[--gap:3px] xl:[--cell:19px] xl:[--gap:5px]">
        {Array.from({ length: n }, (_, i) => (
          <i key={i} className={"h-[26px] w-[19px] flex-none rounded wide:w-[var(--cell)] " + (full ? "bg-navy" : "border-2 border-muted bg-card")} />
        ))}
      </span>
      <span className={VALUE}>{n}</span>
    </div>
  );
  return (
    <>
      <StageHead
        who={`${d.statements} Aussagen aus ${inWords(d.selections)} Auswahlen, die beide Prüfungen bestanden hatten, am Original nachgelesen am 19. Dezember 2026`}
        title="Fast die Hälfte war nicht voll belegt"
      />
      <div className="mt-[26px] grid gap-y-3" data-testid="cells">
        {row("voll belegt", d.full, true)}
        {row("nicht voll belegt", d.notFull, false)}
      </div>
      <Notes
        notes={[
          <><B>Folge:</B> Was ein Sprachmodell schreibt, bleibt hier ein Entwurf. Die gültige Antwort baut Code aus Sätzen, die ein Mensch freigegeben hat.</>,
          <><B>Grenze:</B> Fragen aus der Entwicklung, Aussagen von Claude Opus 5.5 und einem kleinen lokalen Modell, beurteilt allein vom Autor. Bei {d.noLink} der {d.notFull} fehlte der Bezug zur gefragten Position oder war unklar.</>,
        ]}
        source="docs/evidence/human-ratings.md, Eintrag 14"
      />
    </>
  );
}

function CheckStage() {
  const { answers, least, judges, specialist, remeasured, fresh, claude, statements, alone } = M.check;
  const [good, gaps, wrong] = claude.author;
  const [good2, gaps2, wrong2] = claude.specialist;
  const later = (remeasured.day === fresh.day ? "" : `${Number(remeasured.day.slice(8))}. und `) + longDate(fresh.day); // of one month, the source checks it
  return (
    <>
      <StageHead
        who={`${capital(inWords(judges.length))} Prüfmodelle beurteilen ${answers} ganze Antworten, Massstab ist das Urteil des Autors, 11. Dezember 2026. Nachgemessen: ${later.replaceAll(" ", "\u00a0")}`}
        title="Nur eines von vier Prüfmodellen urteilt ähnlich genug wie der Autor"
      />
      <p className="mt-1.5 text-base leading-6 text-navy">
        Diese {answers} Antworten und {claude.answers - answers} weitere schrieb Claude. Der Autor fand {good} richtig, {gaps} mit Lücken, {wrong} falsch oder irreführend, eine Fachperson {good2}, {gaps2} und {wrong2}.
      </p>
      <div className="mt-2.5 grid gap-y-[7px]">
        <Bars tight mark={least} rows={judges.map((j) => ({ name: j.model, part: j.kappa, value: j.kappa.toFixed(2), best: j.meets }))} />
        <div className="border-t border-line pt-[7px] [&_u]:top-0 wide:[&_u]:-top-[7px]" data-testid="remeasured">
          <Bars
            tight
            mark={least}
            rows={[{ name: `${remeasured.model}, nachgemessen`, part: Math.max(0, remeasured.kappas[0]), value: remeasured.kappas[0].toFixed(2), best: remeasured.meets === remeasured.kappas.length }]}
          />
        </div>
      </div>
      <Notes
        wide
        notes={[
          <>
            <B>Grenze:</B> 1 heisst gleiches Urteil, 0 Zufall. Verlangt: {least} (blaue Linie). Gegen eine Fachperson kommt {specialist.model} nur auf {specialist.kappa}. {capital(inWords(remeasured.kappas.length))}mal nachgemessen, als die{" "}
            {inWords(judges.length)} Werte bekannt waren: {remeasured.kappas.map((k) => k.toFixed(2)).join(", ")}. <B>An {fresh.answers} neuen Antworten</B> waren es nur {fresh.kappas.map((k) => k.toFixed(2)).join(", ")}.
          </>,
          <>
            <B>Im Betrieb</B> prüfen Code, {statements.models[0].split("-").pop()} und {statements.models[1]} zusammen jede Aussage. {statements.falseThrough === 0 ? "Keine" : statements.falseThrough} von {statements.falseOnes} absichtlich
            falschen Begründungen kam durch, aber auch {statements.trueHeld} von {statements.trueOnes} richtigen nicht. Allein nahm {alone.model.split("-").pop()} in {inWords(alone.passes)} von {inWords(alone.of)} Durchgängen an: {alone.text}{" "}
            Wahrer Grund ist die gekürzte Auftragstaxe.
          </>,
        ]}
        source="docs/evidence/2026-12-11-z4-primary-run.md, …-25-causal-judges.md, …-26-second-rating, …-28-judge-remeasure, …-29-judge-more-answers"
      />
    </>
  );
}

function AnswerStageMeasured() {
  const a = M.answer;
  return (
    <>
      <StageHead who="Der Autor beurteilt gezielt gewählte Antworten von Code am Original, 25. Dezember 2026" title="Ein Mensch fand Lücken und einen Fehler, danach wurde korrigiert" />
      <h3 className="mb-2.5 mt-4 text-[17px] font-semibold leading-6 text-navy">Korrekt, vollständig und brauchbar: dreimal «ja» vom Autor (Runde 2 strenger beurteilt als Runde 1)</h3>
      <Bars rows={[share("Runde 1", a.first), share(`Runde 2, dieselben ${a.again[1]}`, a.again), share(`Runde 2, ${inWords(a.fresh[1])} neue`, a.fresh), share("Runde 3", a.third, true)]} />
      <Notes
        notes={[
          <><B>Befund:</B> In Runde 1 war {a.wrongInFirst === 1 ? "eine Antwort" : `${a.wrongInFirst} Antworten`} fachlich falsch. In Runde 2 waren die {inWords(a.fresh[1])} neuen alle unvollständig.</>,
          <><B>Grenze:</B> Viele Antworten kamen nach der Korrektur wieder, geurteilt hat allein der Autor, und über alle 174 Änderungen sagt das nichts.</>,
        ]}
        source="docs/evidence/2026-12-26-product-answers"
      />
    </>
  );
}

function TrainingStage() {
  const t = M.training;
  const at = (n: number) => (100 * n) / t.of + "%";
  return (
    <>
      <StageHead who="Getrennter Versuch mit einem kleinen lokalen Modell (Qwen3-4B), 23. Dezember 2026" title="Ob korrigierte Trainingsdaten helfen, lässt sich nicht entscheiden" />
      <div className="mt-[18px] grid gap-y-3" data-testid="training">
        {t.runs.map(([rule, hand], i) => (
          <div key={i} className={WIDE_ROW}>
            <span className="flex-1">{i + 1}. Paar</span>
            <span aria-hidden className="relative order-last mx-[9px] h-[26px] w-[calc(100%-18px)] before:absolute before:inset-x-0 before:top-3 before:h-0.5 before:bg-line wide:order-none wide:mx-0 wide:w-full">
              <s className="absolute top-[11px] h-1 bg-sky/30" style={{ left: at(Math.min(rule, hand)), width: at(Math.abs(rule - hand)) }} />
              <i className="absolute top-1 -ml-[9px] h-[18px] w-[18px] rounded-full border-[3px] border-navy bg-card" style={{ left: at(rule) }} />
              <i className="absolute top-1 -ml-[9px] h-[18px] w-[18px] rounded-full bg-navy" style={{ left: at(hand) }} />
            </span>
            <span className={VALUE} data-testid="training-run">
              {rule} → {hand}
            </span>
          </div>
        ))}
      </div>
      <p className="mt-2.5 text-[15px] leading-[22px] text-body">
        Gefundene Einträge von {t.of}: Ein Eintrag ist eine Position in einem Satz, gefunden heisst, das Modell nennt ihre Nummer. Ein Paar sind zwei getrennt trainierte Modelle. Leerer Kreis: Trainingsdaten nach einer Regel. Voller Kreis: von Hand korrigierte.
      </p>
      <Notes
        notes={[
          <><B>Grenze:</B> Drei Paare, die sich nur im Zufall unterscheiden, schwanken stark, und {t.of} Einträge sind wenig. Das Produkt benutzt kein selbst trainiertes Modell.</>,
          <><B>Ohne Training</B> fand das Modell {of(t.untrained, t.of)}, bei nachsichtig gelesenem Format {t.untrainedForgiven}. Auch ob Training überhaupt hilft, ist damit offen.</>,
        ]}
        source="docs/evidence/2026-12-23-z3-dataset-v2.md"
      />
    </>
  );
}

const STAGES: Record<string, () => ReactNode> = {
  suche: SearchStage, agent: AgentStage, entwurf: DraftStage, pruefung: CheckStage, antwort: AnswerStageMeasured, finetuning: TrainingStage,
};
export const MEASUREMENT_STEPS = Object.keys(STAGES);

export function MeasurementView({ step, onStep }: { step: string | null; onStep: (id: string) => void }) {
  const chosen = step !== null && step in STAGES ? step : "suche";
  const Stage = STAGES[chosen];
  return (
    <>
      <Head title={<h1 className={TITLE}>Wie gut ist jeder Teil?</h1>} about="Jede Zahl hat ihre eigene Grundlage. Sie lassen sich nicht zusammenzählen." />
      <Rail tiles={TILES} chosen={chosen} onChoose={onStep} arrows={false} label="Messungen je Schritt" />
      <section key={chosen} className="mt-7 min-w-0 wide:mt-6" data-testid="measurement" data-step={chosen}>
        <Stage />
      </section>
      <Footer>Abgeschlossene Messungen. Sie laufen hier nicht neu.</Footer>
    </>
  );
}
