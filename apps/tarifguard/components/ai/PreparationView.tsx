"use client";

import { type ReactNode, useEffect, useRef } from "react";

import { Footer, Head, LEAD_LINK, Rail, type Tile, TITLE } from "@/components/ai/Frame";
import { longText } from "@/lib/ai-words";
import { longDate } from "@/lib/analyst";
import data from "@/lib/preparation.json";

/**
 * The view «Vorbereitung»: what an import does once so that a question can be searched later. Everything is the real index of
 * 1 July 2026, read from lib/preparation.json, which tools/commentary_rag/console_preparation.py makes from the pinned originals and
 * the product's own cut. Nothing runs here.
 */
const [before, now] = data.documents;
const name = data.vector.model.split("/")[1];
const TILES: Tile[] = [
  { id: "dokument", name: "Dokument", term: "Parsing", note: `${data.documents.length} Kommentare`, look: "code" },
  { id: "stellen", name: "Stellen", term: "Chunking", note: `${before.passages + now.passages} Textstellen`, look: "code" },
  { id: "vektoren", name: "Vektoren", term: "Embedding", note: `je ${data.vector.dimensions} Zahlen`, look: "model" },
  { id: "index", name: "Index", term: "Vektorindex und BM25", note: "Wörter und Sinn", look: "code" },
];
export const PREPARATION_STEPS = TILES.map((t) => t.id);
const BY_CODE = "Code, lokal und ohne Sprachmodell";
const SHOT = "block flex-none self-start rounded-md border border-line";

export function StageHead({ who, title }: { who: string; title: string }) {
  return (
    <>
      <p className="text-[15px] leading-[22px] text-body">{who}</p>
      <h2 className="text-[22px] font-semibold leading-8 tracking-[-0.02em] text-navy wide:text-[26px]" data-testid="headline">
        {title}
      </h2>
    </>
  );
}

function Facts({ rows }: { rows: [string, ReactNode, "strong" | "plain"][] }) {
  return (
    <dl className="grid flex-1 content-start gap-x-4 gap-y-[9px] text-base leading-6 text-body sm:grid-cols-[130px_1fr]">
      {rows.map(([term, value, look], i) => (
        <div key={i} className="contents">
          <dt>{term}</dt>
          <dd className={(look === "strong" ? "font-semibold text-navy" : "") + " mb-1.5 max-w-[600px] sm:mb-0 xl:max-w-none"}>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
const MONO = "font-mono text-[15px] tracking-[-0.02em] [overflow-wrap:anywhere]";

function DocumentStage() {
  return (
    <>
      <StageHead who={BY_CODE} title="Nur der amtliche Kommentar des BAG kommt hinein" />
      <div className="mt-[26px] flex flex-col gap-8 wide:flex-row wide:gap-[52px]">
        {/* eslint-disable-next-line @next/next/no-img-element -- a committed picture of the original's first page */}
        <img src="/vorbereitung/titelseite.png" alt="Titelseite des Kommentars" className={SHOT + " w-[250px]"} />
        <Facts
          rows={[
            ["Dokument", `Kommentar des BAG zum ${longDate(now.edition)}, ${now.pages} Seiten`, "strong"],
            ["Prüfsumme", <code key="sha" className={MONO} title={now.sha256}>{now.sha256.slice(0, 8)} … {now.sha256.slice(-4)}</code>, "strong"],
            ["", "Stimmt die Prüfsumme nicht mit der hinterlegten überein, liest Code das Dokument nicht ein.", "plain"],
            ["Dazu", `Kommentar des BAG zum ${longDate(before.edition)}`, "strong"],
          ]}
        />
      </div>
    </>
  );
}

function PassagesStage() {
  const { shown } = data;
  return (
    <>
      <StageHead who={BY_CODE} title="Jede Seite wird in kurze Stellen geschnitten" />
      <div className="mt-5 flex flex-col gap-8 wide:flex-row wide:items-center">
        {/* eslint-disable-next-line @next/next/no-img-element -- a committed picture of page 6 with the product's own passages coloured */}
        <img
          src="/vorbereitung/seite-6.png"
          alt={`Seite ${shown.page} des Kommentars, jede ihrer ${data.coloured.length} Stellen farbig markiert`}
          className={SHOT + " w-[172px]"}
        />
        <svg aria-hidden viewBox="0 0 24 14" className="hidden h-3.5 w-6 flex-none fill-navy wide:block">
          <path d="M0 5.75h14v2.5H0zM13 0l11 7-11 7z" />
        </svg>
        <Facts
          rows={[
            ["Kennung", <code key="id" className={MONO}>{shown.passage_id}</code>, "strong"],
            ["Ort", `Seite ${shown.page}, Abschnitt ${shown.section}`, "strong"],
            ["Gültig ab", longDate(shown.edition), "strong"],
            ["Text", longText(shown.text, 118), "plain"],
            ["", "Eine Stelle bleibt immer in einem Abschnitt und auf einer Seite. Darum öffnet jeder Beleg das Original am richtigen Ort.", "plain"],
          ]}
        />
      </div>
    </>
  );
}

const COLUMNS = 64;
const CELL = 20;

/** The recorded vector as one field per number: sky below zero, navy above, the stronger the further from zero. */
function Heat() {
  const canvas = useRef<HTMLCanvasElement>(null);
  const rows = data.vector.dimensions / COLUMNS;
  useEffect(() => {
    const paint = canvas.current?.getContext("2d");
    if (!paint) return;
    const bytes = atob(data.vector.values);
    for (let i = 0; i < bytes.length; i++) {
      const value = ((bytes.charCodeAt(i) << 24) >> 24) / 127;
      const strength = Math.pow(Math.abs(value), 0.8);
      const tone = value < 0 ? [14, 165, 233] : [12, 74, 110];
      paint.fillStyle = `rgb(${tone.map((c) => Math.round(248 - (248 - c) * strength)).join()})`;
      paint.fillRect((i % COLUMNS) * CELL, Math.floor(i / COLUMNS) * CELL, CELL - 1.5, CELL - 1.5);
    }
  }, []);
  return (
    <canvas
      ref={canvas}
      width={COLUMNS * CELL}
      height={rows * CELL}
      role="img"
      aria-label={`Der echte Vektor der Frage als ${data.vector.dimensions} Farbfelder`}
      className="block h-auto w-full"
      data-testid="vector"
    />
  );
}

function VectorsStage() {
  return (
    <>
      <StageHead who={`Suchmodell ${name}, lokal`} title={`Ein Suchmodell macht aus jedem Text ${data.vector.dimensions} Zahlen`} />
      <div className="mt-[26px] grid gap-8 text-body wide:grid-cols-[640fr_468fr] wide:gap-11">
        <figure className="min-w-0">
          <Heat />
          <figcaption className="mt-2.5 text-[15px] leading-[22px]">
            Der Vektor der Frage nach {data.vector.positions.join(" und ")}. Jedes Feld ist eine Zahl, kräftig heisst weit weg von null.
          </figcaption>
        </figure>
        <div className="text-lg leading-[27px]">
          <p>
            <b className="font-semibold text-navy">Ähnlicher Sinn ergibt ähnliche Zahlen.</b> So kann die Suche auch Stellen finden, die etwas mit anderen Wörtern sagen.
          </p>
          <p className="mt-4">Die Stellen wurden beim Import umgerechnet. Die Frage geht beim Klick durch dasselbe Modell.</p>
        </div>
      </div>
    </>
  );
}

function IndexStage() {
  const box = "rounded-xl px-[18px] pb-4 pt-3.5 text-base leading-[25px] wide:w-[170px] wide:flex-none xl:w-[214px]";
  const head = "mb-1 block text-lg font-semibold leading-[26px]";
  const relation = (text: string) => (
    <p className="flex items-center gap-2 py-2 pl-4 text-sm leading-[19px] text-body wide:min-w-[60px] wide:flex-1 wide:flex-col wide:justify-center wide:gap-0 wide:p-0">
      {text}
      <i aria-hidden className="block h-[2.5px] w-8 bg-navy wide:my-[5px] wide:w-full" />
    </p>
  );
  return (
    <>
      <StageHead who={BY_CODE} title="Texte sind suchbar, Tarifwerte liegen getrennt davon" />
      <div className="mt-[26px] flex flex-col text-body wide:flex-row wide:items-stretch">
        <p className={box + " bg-sky/5"}>
          <b className={head + " text-navy"}>Dokument</b>Prüfsumme<br />Quelle beim BAG<br />gültig ab
        </p>
        {relation("hat viele")}
        <p className={box + " bg-sky/5"}>
          <b className={head + " text-navy"}>Stelle</b>Kennung<br />Seite, Abschnitt<br />Text
        </p>
        {relation("hat einen")}
        <p className={box + " border-2 border-dashed border-body bg-card"}>
          <b className={head}>Vektor</b>{data.vector.dimensions} Zahlen<br />Name des Modells
        </p>
        <span aria-hidden className="my-4 h-px w-full bg-muted wide:mx-7 wide:my-0 wide:h-auto wide:w-px wide:flex-none" />
        <p className={box.replace("wide:w-[170px]", "wide:w-[210px]").replace("xl:w-[214px]", "xl:w-[284px]") + " bg-navy text-white"}>
          <b className={head}>Tarifwert</b>Position, Taxpunkte<br />gültig ab<br />amtliche Liste
        </p>
      </div>
      <p className="mt-6 max-w-[720px] text-[17px] leading-[26px] text-body">
        Die Suche vergleicht Wörter (BM25) und Vektoren (Kosinus) und legt beide Ranglisten zusammen. Einen Tarifwert liest Code direkt nach, nie über Ähnlichkeit.
      </p>
    </>
  );
}

const STAGES: Record<string, () => ReactNode> = { dokument: DocumentStage, stellen: PassagesStage, vektoren: VectorsStage, index: IndexStage };

export function PreparationView({ step, onStep }: { step: string | null; onStep: (id: string) => void }) {
  const chosen = step !== null && step in STAGES ? step : "stellen";
  const Stage = STAGES[chosen];
  return (
    <>
      <Head title={<h1 className={TITLE}>Wie wird ein PDF durchsuchbar?</h1>} about="Das geschieht einmal beim Import, nicht bei jeder Frage.">
        <a href="/change-analyst/vergleichsarm" className={"text-base " + LEAD_LINK} data-testid="new-edition">
          Neue Ausgabe importieren
        </a>
      </Head>
      <Rail tiles={TILES} chosen={chosen} onChoose={onStep} arrows label="Schritte der Vorbereitung" />
      <section className="mt-7 min-w-0 wide:mt-6" data-testid="preparation" data-step={chosen}>
        <Stage />
      </section>
      <Footer>Echte Daten aus dem Suchindex, Stand {longDate(now.edition)}</Footer>
    </>
  );
}
