"use client";

import { type KeyboardEvent, type ReactNode, useEffect, useState } from "react";

import { Logo } from "@/components/ai/Logo";
import { PROJECT_MARK } from "@/components/NavBar";

/** The three views of /change-analyst, in the order of the header; the key is the value of ?ansicht=. */
export const VIEWS = [
  { id: "vorbereitung", name: "Vorbereitung", terms: "Chunking, Embedding, Index" },
  { id: "frage", name: "Frage", terms: "Retrieval, Agent, Generation, Prüfung" },
  { id: "messung", name: "Messung", terms: "Evaluation je Schritt, Finetuning" },
] as const;
export type ViewId = (typeof VIEWS)[number]["id"];

const [WIDTH, HEIGHT, MOST] = [1280, 720, 1.3];
/** Below this width the picture has no lines and everything stands below each other. */
export const WIDE = 1000;

/** How the window holds the page: whether it has room for the picture side by side, and how much larger than 1280 x 720 the
 * page is drawn. It grows where both sides leave room for it, never beyond 1.3, and is never drawn smaller. */
export function useRoom(): { wide: boolean; zoom: number } {
  const [room, setRoom] = useState({ wide: true, zoom: 1 });
  useEffect(() => {
    const measure = () =>
      setRoom({ wide: window.innerWidth >= WIDE, zoom: Math.max(1, Math.min(MOST, window.innerWidth / WIDTH, window.innerHeight / HEIGHT)) });
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, []);
  return room;
}

/** The header in place of the navigation bar: the logo once, where the page comes from, and the views as tabs. */
export function Header({ view, onView }: { view: ViewId; onView: (view: ViewId) => void }) {
  function move(event: KeyboardEvent<HTMLElement>) {
    const at = VIEWS.findIndex((v) => v.id === view);
    const next = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: VIEWS.length - 1 }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    const to = VIEWS[(next + VIEWS.length) % VIEWS.length].id;
    onView(to);
    document.getElementById("ansicht-" + to)?.focus();
  }
  return (
    <header className="flex flex-wrap items-center justify-between border-b border-line wide:h-[72px]">
      <p className="flex items-center py-4 wide:-ml-1 wide:py-0">
        <Logo className="h-8 w-auto" />
        <span className="-ml-1.5 border-l border-line pl-5 text-[15px] leading-6 text-body" data-testid="page-origin" data-origin="project">
          {PROJECT_MARK}
        </span>
      </p>
      <nav role="tablist" aria-label="Ansichten" className="flex gap-6 self-stretch xl:gap-11" onKeyDown={move}>
        {VIEWS.map((v) => {
          const chosen = v.id === view;
          return (
            <button
              key={v.id}
              id={"ansicht-" + v.id}
              type="button"
              role="tab"
              aria-selected={chosen}
              aria-controls="ansicht"
              tabIndex={chosen ? 0 : -1}
              onClick={() => onView(v.id)}
              data-testid={"tab-" + v.id}
              className={
                "relative flex flex-col justify-center whitespace-nowrap py-2 text-left " + FOCUS +
                " after:absolute after:inset-x-0 after:-bottom-px after:h-1 after:rounded-t-sm after:bg-sky after:transition-transform after:duration-200 " +
                (chosen ? "after:scale-x-100" : "after:scale-x-0")
              }
            >
              <span className={"text-lg font-semibold leading-6 tracking-[-0.01em] " + (chosen ? "text-navy" : "text-body")}>{v.name}</span>
              <span className="hidden text-sm leading-[19px] text-body md:block">{v.terms}</span>
            </button>
          );
        })}
      </nav>
    </header>
  );
}

export const FOCUS = "focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-offset-[3px] focus-visible:outline-blue";
/** A link within a text: navy, underlined. */
export const LINK = "font-semibold text-navy underline decoration-1 underline-offset-[3px] hover:text-blue " + FOCUS;
/** A link that stands by itself. */
export const LEAD_LINK = "font-semibold text-blue underline decoration-[1.5px] underline-offset-[3px] hover:text-navy " + FOCUS;

/** The question or title of a view, what it is about, and what stands on its right. */
export function Head({ title, about, children }: { title: ReactNode; about: ReactNode; children?: ReactNode }) {
  return (
    <section className="relative mt-3.5 flex flex-wrap items-start justify-between gap-x-6 gap-y-3 wide:block wide:min-h-[62px]">
      <div className="min-w-0">
        {title}
        <p className="mt-1 text-base text-body">{about}</p>
      </div>
      {children ? <div className="flex min-h-12 items-center gap-[26px] wide:absolute wide:right-0 wide:top-0 wide:max-xl:gap-2.5">{children}</div> : null}
    </section>
  );
}
export const TITLE = "text-[26px] font-semibold leading-[34px] tracking-[-0.02em] text-navy wide:leading-10 xl:text-[30px]";

export interface Tile {
  id: string;
  name: string;
  /** What the step is called in AI engineering. */
  term: string;
  note: string;
  /** Filled light blue is code, dashed is a model, plain is what stands apart. */
  look: "code" | "model" | "apart";
  state?: "running" | "waiting";
  /** The step before has just ended: a point hops to this one. */
  hop?: boolean;
  disabled?: boolean;
  /** Navy when chosen: the one valid answer. */
  answer?: boolean;
  /** The numbers of a measurement stand in navy. */
  strong?: boolean;
}

const LOOKS = {
  code: "bg-sky/10 text-navy",
  model: "bg-card text-body outline-dashed outline-[1.2px] -outline-offset-1 outline-body",
  apart: "bg-card text-navy outline outline-[1.2px] -outline-offset-1 outline-line",
};

/** The steps of a view in a row, each under its term; the last one behind a line stands apart. */
export function Rail({ tiles, chosen, onChoose, arrows, label }: { tiles: Tile[]; chosen: string | null; onChoose: (id: string) => void; arrows: boolean; label: string }) {
  const last = tiles.length - 1;
  // only a rail whose last step differs from the others in kind sets it apart
  const apart = tiles[last].answer || tiles[last].look === "apart";
  return (
    <nav aria-label={label} className="mt-6 grid grid-cols-2 gap-x-4 gap-y-9 pt-6 sm:grid-cols-3 wide:mt-[7px] wide:flex wide:items-stretch wide:gap-0" data-testid="rail">
      {tiles.map((tile, i) => (
        <span key={tile.id} className="contents">
          <TileButton tile={tile} chosen={tile.id === chosen} onChoose={onChoose} />
          {i === last ? null : apart && i === last - 1 ? (
            <span aria-hidden className="hidden w-[30px] flex-none place-items-center wide:grid xl:w-[45px]">
              <i className="h-full w-px bg-muted" />
            </span>
          ) : (
            <span aria-hidden className={"relative hidden flex-none place-items-center wide:grid " + (arrows ? "w-4 xl:w-8" : "w-2 xl:w-[12.6px]")}>
              {arrows ? (
                <svg viewBox="0 0 24 14" className="h-3.5 w-[9px] fill-navy">
                  <path d="M0 5.75h14v2.5H0zM13 0l11 7-11 7z" />
                </svg>
              ) : null}
              {tiles[i + 1].hop ? <i className="ai-hop absolute left-0 top-1/2 -mt-1.5 h-3 w-3 rounded-full bg-sky" data-testid="hop" /> : null}
            </span>
          )}
        </span>
      ))}
    </nav>
  );
}

function TileButton({ tile, chosen, onChoose }: { tile: Tile; chosen: boolean; onChoose: (id: string) => void }) {
  const { state } = tile;
  const filled = chosen && tile.answer;
  return (
    <button
      type="button"
      onClick={() => onChoose(tile.id)}
      disabled={tile.disabled}
      aria-pressed={chosen}
      data-testid={"tile-" + tile.id}
      data-state={state ?? "still"}
      data-look={tile.look}
      className={
        "relative min-h-11 min-w-0 rounded-lg px-3 py-1.5 text-left transition-colors duration-300 disabled:cursor-default wide:flex-1 wide:px-2 xl:px-3.5 " + FOCUS + " " +
        (filled ? "bg-navy text-white" : state === "running" && tile.look === "model" ? "bg-card text-body" : LOOKS[tile.look]) +
        " after:absolute after:inset-x-0 after:-bottom-[9px] after:h-[3px] after:origin-left after:rounded-sm after:bg-sky after:transition-transform after:duration-300 " +
        (chosen ? "after:scale-x-100" : "after:scale-x-0")
      }
    >
      <span className="absolute -top-[25px] left-0 whitespace-nowrap text-sm text-body/85">{tile.term}</span>
      {state === "running" ? (
        <svg aria-hidden className="pointer-events-none absolute inset-0 h-full w-full">
          <rect x="1" y="1" rx="8" className="ai-march fill-none stroke-sky" strokeWidth="2" style={{ width: "calc(100% - 2px)", height: "calc(100% - 2px)" }} />
        </svg>
      ) : null}
      <span className={"flex flex-wrap items-baseline justify-between gap-x-2 " + (state === "waiting" ? "opacity-50" : "")}>
        <span className="text-[17px] font-semibold leading-[22px] tracking-[-0.01em]">{tile.name}</span>
        <span
          className={"whitespace-nowrap text-sm " + (filled ? "" : tile.strong ? "font-semibold" : "text-body")}
          data-testid={"tile-note-" + tile.id}
        >
          {tile.note}
        </span>
      </span>
    </button>
  );
}

/** The foot of the page: what this view shows, and the ways out. */
export function Footer({ children }: { children?: ReactNode }) {
  return (
    <footer className="mt-10 flex flex-wrap justify-between gap-x-6 gap-y-3 pb-3.5 text-sm leading-[22px] text-body wide:mt-auto wide:pt-3">
      <p className="min-w-0" data-testid="footer">{children}</p>
      <nav aria-label="Weitere Seiten" className="flex flex-wrap gap-x-[26px] gap-y-1">
        {[
          ["/change-analyst/gespeichert", "Frühere Läufe"],
          ["/change-analyst/alle-aenderungen", "Alle 174 Änderungen"],
          ["/", "Übernommene Basis"],
        ].map(([href, name]) => (
          <a key={href} href={href} className={"underline decoration-muted underline-offset-[3px] hover:text-navy " + FOCUS}>
            {name}
          </a>
        ))}
      </nav>
    </footer>
  );
}

/** One quiet message for a screen reader. */
export function Announce({ children }: { children: string }) {
  return (
    <p className="sr-only" role="status" aria-live="polite" data-testid="announce">
      {children}
    </p>
  );
}
