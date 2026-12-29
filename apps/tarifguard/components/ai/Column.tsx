"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";

import { FOCUS, LINK } from "@/components/ai/Frame";
import type { Pick } from "@/components/ai/Picture";
import { linesOf, passagesOf, type ReadPassage, type RunView, type Statement, whyRead } from "@/lib/ai-run";
import { codeFound, givenFacts, givenPassages, inWords, longText, restOnPassage } from "@/lib/ai-words";
import { type Anchor, longDate } from "@/lib/analyst";

const Q = "text-base leading-6";
const H3 = "-mt-[3px] mb-0.5 text-lg font-semibold leading-[26px] text-navy";
const KIT = "mb-1.5 text-sm leading-5 text-body";

/** The column on the right of the picture. What is longer than the column scrolls in it, also by keyboard. */
function Scroll({ children, label }: { children: ReactNode; label: string }) {
  const box = useRef<HTMLDivElement>(null);
  const [longer, setLonger] = useState(false);
  useEffect(() => {
    const el = box.current;
    if (el) setLonger(el.scrollHeight > el.clientHeight + 1);
  }, [children]);
  return (
    <div
      ref={box}
      className={"min-h-0 flex-1 text-body wide:overflow-y-auto " + FOCUS}
      {...(longer ? { tabIndex: 0, role: "region", "aria-label": label } : {})}
      data-testid="column-text"
    >
      {children}
    </div>
  );
}

const placeOf = (p: Pick_) => `Seite ${p.page}${p.section ? `, Abschnitt ${p.section}` : ""}`;
type Pick_ = { page: number; section: string | null };

/** The original of a passage as today's viewer opens it: its own document, at its own words (AgentPanel.tsx). */
export function passageAnchor(p: ReadPassage): Anchor | null {
  if (!p.document_sha256) return null;
  return {
    position: "", claim: "commentary", role: "commentary", edition: p.edition, document_sha256: p.document_sha256, kind: "commentary_pdf",
    page: p.page, mode: "text", find: [p.text], status: null, stated: null, text: p.text, bag_url: null,
  };
}

/** One passage: the BAG's words, one true reason why the model has it, and which shown statements rest on it. */
export function PassageDetail({ passage, view, positions, onOpen }: { passage: ReadPassage; view: RunView; positions: string[]; onOpen: (a: Anchor) => void }) {
  const anchor = passageAnchor(passage);
  const numbers = linesOf(view).filter((l) => l.passage === passage.passage_id).map((l) => l.statement);
  return (
    <Scroll label={placeOf(passage)}>
      <div data-testid="passage-detail">
        <h3 className={H3}>{placeOf(passage)}</h3>
        <p className={KIT}>
          Wortlaut des BAG, <span data-testid="passage-why">{whyRead(passage, positions, view.code)}</span>
        </p>
        <p className="text-[15px] leading-[22px]" data-testid="passage-text">
          {longText(passage.text)}
        </p>
        <p className="mt-2.5 text-[15px] leading-[22px]">
          {view.statements ? <span data-testid="passage-cited">{restOnPassage(numbers)} </span> : null}
          {anchor ? (
            <button type="button" className={LINK} onClick={() => onOpen(anchor)} data-testid="open-original">
              Original öffnen
            </button>
          ) : null}
        </p>
      </div>
    </Scroll>
  );
}

/** The model's own search words, whole, on their labelled surface. */
export function WordsDetail({ view }: { view: RunView }) {
  return (
    <Scroll label="Suchwörter des Modells">
      <div data-testid="words-detail">
        <h3 className={H3}>Suchwörter des Modells</h3>
        <div className="ai-text" data-testid="ai-surface">
          <p className={KIT} data-testid="ai-label">KI-Text</p>
          {view.searches.map((s, i) => (
            <p key={i} className={Q + (i ? " mt-2" : "")} data-testid="words-text">
              {s.query ?? "–"}
            </p>
          ))}
        </div>
        <p className="mt-2.5 text-[15px] leading-[22px]">{codeFound(view.found.length)}</p>
      </div>
    </Scroll>
  );
}

export const AI_LABEL = "KI-Text, kein Abrechnungswert";
export const BY_CODE = "Code hat diese Aussage am amtlichen Änderungsdokument bestätigt.";
/** How the service begins each line about a source (position_link.PREFIX); two lines of one statement say it once. */
export const ABOUT_SOURCE = "Zur Quelle, nicht zur Aussage: ";
export const WITHHELD = "Das System gibt nur die Nummer und den Grund heraus, nicht den Wortlaut und nicht den Beleg.";

/** One statement after the gate: a released one whole, labelled as a model's text, with its sources and the service's lines about
 * them; of a withheld one the number and the reason alone. */
export function StatementDetail({ statement, onPassage, onOpen }: { statement: Statement; onPassage: (id: string) => void; onOpen: (a: Anchor) => void }) {
  if (!statement.released)
    return (
      <Scroll label={`Aussage ${statement.number}`}>
        <div data-testid="statement-detail" data-state="withheld">
          <h3 className={H3}>Aussage {statement.number}: zurückgehalten</h3>
          <p className={Q} data-testid="statement-reason">{statement.reason}.</p>
          <p className="mt-2.5 text-[15px] leading-[22px]">{WITHHELD}</p>
        </div>
      </Scroll>
    );
  const { amendment, links, sources, text } = statement;
  return (
    <Scroll label={`Aussage ${statement.number}`}>
      <div data-testid="statement-detail" data-state="released">
        <h3 className={H3}>Aussage {statement.number}: bestanden</h3>
        <div className="ai-text" data-testid="ai-surface">
          <p className={KIT} data-testid="ai-label">{AI_LABEL}</p>
          <p className={text.length < 240 ? Q : "text-[15px] leading-[22px]"} data-testid="statement-text">{text}</p>
        </div>
        <p className="mt-2.5 text-[15px] leading-[22px]" data-testid="statement-sources">
          {sources.length ? (
            <>
              Beleg:{" "}
              {sources.map((p, i) => (
                <span key={i}>
                  {i === 0 ? null : i === sources.length - 1 ? " und " : ", "}
                  <button type="button" className={LINK} onClick={() => onPassage(p.passage_id)} data-testid="statement-source">
                    {placeOf(p)}
                  </button>
                </span>
              ))}
            </>
          ) : (
            <>
              {BY_CODE}{" "}
              {amendment ? (
                <button type="button" className={LINK} onClick={() => onOpen(amendment)} data-testid="open-amendment">
                  Änderungsdokument, Seite {amendment.page}
                </button>
              ) : null}
            </>
          )}
        </p>
        {links.length ? (
          <p className="mt-1.5 text-sm leading-5" data-testid="statement-link">
            {links.map((line, i) => (i ? line.replace(ABOUT_SOURCE, "") : line)).join(" ")}
          </p>
        ) : null}
      </div>
    </Scroll>
  );
}

const Big = ({ children }: { children: ReactNode }) => <span className="block font-mono text-[30px] font-semibold leading-9 tracking-[-0.03em] text-navy">{children}</span>;

/** Suche: how many passages there are, how many the model gets, and how code chooses them. */
export function SearchColumn({ searchable, view, edition }: { searchable: number | null; view: RunView; edition: string }) {
  const start = view.start?.length ?? 0;
  return (
    <Scroll label="Suche">
      {searchable ? (
        <p className={Q} data-testid="searchable">
          <Big>{searchable}</Big>
          Stellen hat der Kommentar des BAG zum {longDate(edition)}.
        </p>
      ) : null}
      {start ? (
        <p className={Q + (searchable ? " mt-[18px]" : "")} data-testid="given-first">
          <Big>{start}</Big>
          davon bekommt das Sprachmodell zuerst zu lesen.
        </p>
      ) : null}
      <p className="mt-2.5 text-[15px] leading-[22px]">
        Zuerst nimmt Code Stellen, die eine Position oder das Datum nennen. Bleibt Platz, kommen die ähnlichsten dazu.
      </p>
      {start ? <p className="mt-2.5 text-[15px] leading-[22px]">Ein Klick auf eine Stelle zeigt ihren Wortlaut.</p> : null}
    </Scroll>
  );
}

/** Agent: what the model decides and what code does for it. */
export function AgentColumn({ limits, onPanel, onVectors, onMeasured }: { limits: { searches: number; passages: number }; onPanel: () => void; onVectors: () => void; onMeasured: () => void }) {
  return (
    <Scroll label="Agent">
      <h3 className={H3}>Weitersuchen oder schreiben?</h3>
      <p className={Q}>
        Das entscheidet das Modell selbst, nachdem es gelesen hat. Erlaubt sind höchstens {inWords(limits.searches)} Suchen und {inWords(limits.passages)} Stellen.
      </p>
      <p className={Q + " mt-3.5"}>
        Code führt die Suche aus, nach Wörtern und nach Sinn.{" "}
        <button type="button" className={LINK} onClick={onVectors}>Wie ein Computer nach Sinn sucht</button>
      </p>
      <p className={Q + " mt-3.5"}>
        <button type="button" className={LINK} onClick={onPanel} data-testid="open-given">Was das Modell bekommt</button>
      </p>
      <p className={Q + " mt-3.5"}>
        Dass der Agent besser ist als die einfache Suche, ist nicht nachgewiesen.{" "}
        <button type="button" className={LINK} onClick={onMeasured}>Zur Messung</button>
      </p>
    </Scroll>
  );
}

/** Entwurf: what the model got for it. Question and facts come with the response, so before the end only the rules and the
 * passages stand here. */
export function DraftColumn({ view, sent, onPanel }: { view: RunView; sent: { question: string; facts: string } | null; onPanel: () => void }) {
  const rows: [string, string][] = [
    ["Regeln", "Nur diese Stellen benutzen, zu jeder Aussage den Beleg nennen."],
    ...(sent
      ? ([
          ["Frage", sent.question.includes("? ") ? sent.question.slice(0, sent.question.indexOf("? ") + 1) + " …" : sent.question],
          ["Angaben", givenFacts(sent.facts)],
        ] as [string, string][])
      : []),
    ...(passagesOf(view).length ? ([["Stellen", givenPassages(view)]] as [string, string][]) : []),
  ];
  return (
    <Scroll label="Was das Modell dafür bekommt">
      <h3 className={H3}>Was das Modell dafür bekommt</h3>
      <dl className="mt-1.5 text-[15px] leading-[22px]" data-testid="given-list">
        {rows.map(([term, text]) => (
          <div key={term} className="grid grid-cols-[92px_1fr] border-t border-line py-[7px] xl:grid-cols-[112px_1fr]">
            <dt className="font-semibold text-navy">{term}</dt>
            <dd>{text}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-2 text-[15px] leading-[22px]">
        <button type="button" className={LINK} onClick={onPanel} data-testid="open-given">Alles im Wortlaut ansehen</button>
      </p>
    </Scroll>
  );
}

/** Prüfung while it runs: the replies that have come, each a point, and never how many are missing. */
export function CheckingColumn({ replies }: { replies: number }) {
  return (
    <Scroll label="Prüfung">
      {replies ? (
        <>
          <p className={Q} data-testid="replies">
            <span className="font-mono text-[30px] font-semibold leading-9 tracking-[-0.03em] text-navy">{replies}</span>{" "}
            {replies === 1 ? "Antwort der Prüfmodelle ist da" : "Antworten der Prüfmodelle sind da"}
          </p>
          <p aria-hidden className="mb-5 mt-3.5 flex flex-wrap gap-[7px]">
            {Array.from({ length: replies }, (_, i) => (
              <i key={i} className="ai-come h-3 w-3 rounded-full bg-sky" />
            ))}
          </p>
        </>
      ) : null}
      <p className={Q}>Den Wortlaut und die Belege zeigt die Seite erst, wenn alle Prüfungen fertig sind.</p>
    </Scroll>
  );
}

export type { Pick };
