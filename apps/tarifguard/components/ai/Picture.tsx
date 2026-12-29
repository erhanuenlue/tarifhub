"use client";

import { type CSSProperties, type ReactNode, useState } from "react";

import { FOCUS } from "@/components/ai/Frame";
import { type Line, linesOf, passagesOf, type ReadPassage, type RunView } from "@/lib/ai-run";
import { listed } from "@/lib/ai-words";

/** What the reader has chosen, or points at: a passage, the box with the model's search words, or a statement. */
export type Pick = { passage: string } | { words: true } | { statement: number };

/** The most statements the picture holds side by side. With more it stands below each other at every width. */
export const MOST_STATEMENTS = 20;

const HEIGHT = 320;
const ROW = 24;
const BOX_TOP = 126;
const FOUND_TOP = 200;
// of the picture's 1152 px: where the lines begin behind a passage and end before a number
const [FROM, TO, WIDTH] = [484, 656, 1152];
const share = (px: number) => (100 * px) / WIDTH + "%";
const LABEL = "text-sm leading-[19px] text-body/85";

/** Words of a passage on its line: a list's own bullet at its beginning is left out, nothing else. */
const opening = (text: string) => text.replace(/^[•\s]+/, "").replace(/\s+/g, " ");

/**
 * The one picture of a run: on the left the passages the model reads, the model's own search words between them, in the middle
 * a number per statement, and between them one thin line per citation of a released statement (lib/ai-run.ts, linesOf). While
 * the run goes on the numbers stand there empty. The lines are decoration: every number's label says the same in words.
 * `stage` decides what is lit; pointer and keyboard focus light their own lines and leave the column on the right as it is.
 */
export function Picture({
  view,
  stage,
  chosen,
  onChoose,
  stacked,
  draw,
  children,
}: {
  view: RunView;
  stage: "suche" | "agent" | "entwurf" | "pruefung";
  chosen: Pick | null;
  onChoose: (pick: Pick) => void;
  stacked: boolean;
  /** Once, when a run has just ended: the lines draw themselves. */
  draw: boolean;
  children: ReactNode;
}) {
  const [near, setNear] = useState<Pick | null>(null);
  const over = view.statements !== null;
  const start = view.start ?? [];
  const passages = passagesOf(view);
  const lines = linesOf(view);
  const found = new Set(view.found.map((p) => p.passage_id));
  const pointed = over ? (near ?? chosen) : null;

  const lit = (l: { passage: string; statement: number }): boolean => {
    if (pointed) return "words" in pointed ? found.has(l.passage) : "passage" in pointed ? pointed.passage === l.passage : pointed.statement === l.statement;
    return stage === "suche" ? !found.has(l.passage) : stage === "agent" ? found.has(l.passage) : true;
  };
  const strong = pointed !== null || stage === "agent"; // sky only for what is chosen or what the model found
  const litLines = lines.filter(lit);
  const litPassages = new Set(litLines.map((l) => l.passage));
  const litNumbers = new Set(litLines.map((l) => l.statement));

  const isPassage = (p: Pick | null, id: string) => p !== null && "passage" in p && p.passage === id;
  const isStatement = (p: Pick | null, n: number) => p !== null && "statement" in p && p.statement === n;
  const words = (p: Pick | null) => p !== null && "words" in p;

  const dimPassage = (id: string): boolean => {
    if (!over) return false;
    if (pointed) return !(isPassage(pointed, id) || litPassages.has(id) || (words(pointed) && found.has(id)));
    return stage === "suche" ? found.has(id) : stage === "agent" ? !found.has(id) : false;
  };
  const dimWords =
    over &&
    (pointed
      ? !words(pointed) && !(isPassage(pointed, "") || [...litPassages].some((id) => found.has(id)) || ("passage" in pointed && found.has(pointed.passage)))
      : stage === "suche");

  // pointer and focus reach a line's two ends; a finger chooses at once
  const reach = (pick: Pick) =>
    over
      ? {
          onPointerEnter: (e: { pointerType: string }) => (e.pointerType === "touch" ? undefined : setNear(pick)),
          onPointerLeave: () => setNear(null),
          onFocus: (e: { target: Element }) => (e.target.matches(":focus-visible") ? setNear(pick) : undefined),
          onBlur: () => setNear(null),
        }
      : {};

  const top = new Map(passages.map((p, i) => [p.passage_id, i < start.length ? i * ROW : FOUND_TOP + (i - start.length) * ROW]));
  const count = view.written ?? 0;
  const gap = Math.min(21.5, (HEIGHT + 1) / Math.max(count, 1));
  const tall = Math.min(19, Math.floor(gap - 1.5));
  const middle = (n: number) => (n - 1) * gap + tall / 2;

  const row = (p: ReadPassage, i: number) => {
    const own = isPassage(over ? pointed : chosen, p.passage_id);
    const bright = own || (pointed !== null && litPassages.has(p.passage_id)) || (words(pointed) && found.has(p.passage_id));
    return (
      <button
        key={p.passage_id}
        type="button"
        onClick={() => onChoose({ passage: p.passage_id })}
        {...reach({ passage: p.passage_id })}
        aria-pressed={isPassage(chosen, p.passage_id)}
        data-testid="passage"
        data-passage={p.passage_id}
        data-dim={dimPassage(p.passage_id)}
        className={
          "flex h-6 items-center gap-3.5 whitespace-nowrap rounded text-left text-[15px] leading-6 transition-opacity duration-200 " + FOCUS + " focus-visible:outline-offset-1 " +
          (stacked ? "w-full " : "absolute -left-2.5 pl-2.5 pr-0.5 ") + (over ? "" : "ai-come ") + (own ? "bg-sky/10 " : "") + (dimPassage(p.passage_id) ? "opacity-[.42]" : "")
        }
        style={{ "--i": i % 5, ...(stacked ? {} : { top: top.get(p.passage_id), width: `calc(${share(468)} + 12px)` }) } as CSSProperties}
      >
        <span className="w-[52px] flex-none font-semibold text-navy">Seite {p.page}</span>
        <span className={"min-w-0 flex-1 truncate " + (bright ? "text-navy" : "text-body")}>{opening(p.text)}</span>
        {stacked ? null : <i aria-hidden className={"absolute -right-3 top-2.5 h-1 w-1 rounded-full " + (bright ? "bg-sky" : "bg-muted/50")} />}
      </button>
    );
  };

  const box = view.searches.length ? (
    <button
      type="button"
      onClick={() => onChoose({ words: true })}
      {...reach({ words: true })}
      aria-pressed={words(chosen)}
      data-testid="search-words"
      data-dim={dimWords}
      className={
        "ai-text block rounded-lg px-3.5 pb-1 pt-1 text-left outline-dashed outline-[1.2px] outline-body transition-opacity duration-200 " + FOCUS + " " +
        (stacked ? "my-2 w-full " : "absolute -left-3.5 h-[68px] ") + (over ? "" : "ai-come ") + (words(over ? pointed : chosen) ? "bg-sky/10 " : "") + (dimWords ? "opacity-[.42]" : "")
      }
      style={stacked ? undefined : { top: BOX_TOP, width: `calc(${share(468)} + 26px)` }}
    >
      <span className={"block " + LABEL}>
        {view.searches.length > 1 ? "Das Modell sucht zweimal mit eigenen Wörtern weiter (KI-Text)" : "Das Modell sucht mit eigenen Wörtern weiter (KI-Text)"}
      </span>
      {view.searches.map((s, i) => (
        <span key={i} className={"text-[15px] leading-5 " + (view.searches.length > 1 ? "block truncate" : "line-clamp-2")}>
          {s.query ?? "–"}
        </span>
      ))}
    </button>
  ) : null;

  const numbers = Array.from({ length: count }, (_, i) => i + 1).map((n) => {
    const statement = view.statements?.[n - 1];
    const held = statement !== undefined && !statement.released;
    const own = isStatement(pointed, n);
    const on = !own && over && litNumbers.has(n) && strong;
    const dim = over && !own && !litNumbers.has(n) && (pointed ? !("statement" in pointed) : stage === "suche" || stage === "agent");
    const look = own
      ? held ? "bg-card text-navy ring-2 ring-inset ring-navy outline outline-2 outline-offset-[1.5px] outline-sky" : "bg-navy text-white outline outline-2 outline-offset-[1.5px] outline-sky"
      : on ? "bg-navy text-white"
      : !statement || held ? "bg-card text-body/85 ring-[1.2px] ring-inset ring-muted/50"
      : "bg-sky/10 text-navy";
    return (
      <button
        key={n}
        type="button"
        disabled={!over}
        onClick={() => onChoose({ statement: n })}
        {...reach({ statement: n })}
        aria-pressed={isStatement(chosen, n)}
        aria-label={numberLabel(n, statement)}
        data-testid="statement"
        data-number={n}
        data-state={!statement ? "open" : held ? "withheld" : "released"}
        className={
          "w-[30px] rounded text-center font-mono text-sm font-semibold transition-[opacity,background-color,color] duration-200 disabled:cursor-default " + FOCUS + " " +
          (stacked ? "h-8 leading-8 " : "absolute ") + (over ? "" : "ai-come ") + look + (dim ? " opacity-[.42]" : "")
        }
        style={{ "--i": n * 0.5, ...(stacked ? {} : { left: share(TO), top: (n - 1) * gap, height: tall, lineHeight: tall + "px" }) } as CSSProperties}
      >
        <span className={held ? "line-through" : ""}>{n}</span>
      </button>
    );
  });

  if (stacked) {
    return (
      <div className="mt-5 space-y-6" data-testid="picture" data-form="stacked">
        <div>
          {passages.length ? <p className={"mb-1 " + LABEL}>Stellen im Kommentar des BAG, die das Modell liest</p> : null}
          {start.map(row)}
          {box}
          {view.found.map(row)}
        </div>
        {count ? (
          <div>
            <p className={"mb-2 " + LABEL}>Aussagen</p>
            <div className="flex flex-wrap gap-2">{numbers}</div>
          </div>
        ) : null}
        <div data-testid="column">{children}</div>
      </div>
    );
  }
  const step = Math.min(90, 1400 / Math.max(lines.length, 1)); // all of them within two seconds
  const path = (l: Line, i: number) => {
    const [y1, y2] = [(top.get(l.passage) ?? 0) + ROW / 2, middle(l.statement)];
    const on = lit(l);
    return (
      <path
        key={l.passage + "/" + l.statement}
        pathLength={1}
        data-testid="line"
        data-passage={l.passage}
        data-statement={l.statement}
        data-lit={on}
        className={"fill-none " + (draw ? "ai-draw " : "") + (on ? (strong ? "stroke-sky" : "stroke-navy opacity-55") : "stroke-muted")}
        style={{ "--i": i * step } as CSSProperties}
        strokeWidth={on ? (strong ? 2 : 1.1) : 1.25}
        d={`M${FROM} ${y1}C572 ${y1} 568 ${y2} ${TO} ${y2}`}
      />
    );
  };
  return (
    <div className="relative mt-[34px]" style={{ height: HEIGHT }} data-testid="picture" data-form="lines">
      {passages.length ? <p className={"absolute -top-[23px] left-0 " + LABEL}>Stellen im Kommentar des BAG, die das Modell liest</p> : null}
      {count ? <p className={"absolute -top-[23px] " + LABEL} style={{ left: share(TO) }}>Aussagen</p> : null}
      <svg aria-hidden viewBox={`0 0 ${WIDTH} ${HEIGHT}`} preserveAspectRatio="none" className="pointer-events-none absolute inset-0 h-full w-full overflow-visible">
        {/* the quiet lines as one group, so that where two cross neither grows darker */}
        <g className="opacity-50">{lines.map((l, i) => (lit(l) ? null : path(l, i)))}</g>
        {lines.map((l, i) => (lit(l) ? path(l, i) : null))}
      </svg>
      {start.map(row)}
      {box}
      {view.found.map(row)}
      {numbers}
      <div className="absolute -top-[22px] flex h-[342px] flex-col" style={{ left: share(740), right: 0 }} data-testid="column">
        {children}
      </div>
    </div>
  );
}

/** What a number says to somebody who does not see the lines: the same sources, in words. */
export function numberLabel(n: number, statement: NonNullable<RunView["statements"]>[number] | undefined): string {
  if (!statement) return `Aussage ${n}, noch nicht geprüft`;
  if (!statement.released) return `Aussage ${n}, zurückgehalten`;
  const places = statement.sources.length ? listed(statement.sources.map((p) => "Seite " + p.page)) : "im Änderungsdokument";
  return `Aussage ${n}, bestanden, Beleg ${places}`;
}
