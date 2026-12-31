"use client";

import { Fragment, useEffect, useMemo, useState } from "react";

import { LEAD_LINK, LINK } from "@/components/ai/Frame";
import { shortHash } from "@/lib/api";
import { commentaryPlaces, excerptOf, type QuotationCard } from "@/lib/ai-answer";
import { bffPath, longDate, type PageView } from "@/lib/analyst";
import { type CommentaryCard, type EvidenceAnswer, type FrozenRecord, isList, LIST_NOTE, type NewCard, type Selection, type SourceRef, statementParts, type ValueCard } from "@/lib/evidence";
import { askedPositions } from "@/lib/ai-words";

export const FROM_CODE = "Code, ohne Sprachmodell. Ein Taxpunkt (TP) ist ein Franken.";
const APPROVED = "Diese Sätze hat ein Mensch freigegeben. Fehlt die Freigabe, gibt es zur Begründung nur den Entwurf des Modells.";

/** The stage «Antwort»: an excerpt of the answer that code built, and nothing of a model. The values stand in navy mono with
 * version and record hash (the visual law). Beside them stand the approved sentences that say why, each with its page of the BAG;
 * where the headline says it itself, the real page is cut to the sentence it rests on. */
export function AnswerStage({ answer, selection, onOpen }: { answer: EvidenceAnswer; selection: Selection; onOpen: (source: SourceRef) => void }) {
  const { headline, total, values, frozen, sentences, proof, notices } = useMemo(() => excerptOf(answer, selection.positions), [answer, selection]);
  const names = new Map(askedPositions(selection).map((p) => [p.position, p.name]));
  const title = headline?.text.replace(/\.$/, "") ?? notices[0] ?? null;
  const said = headline ? notices : notices.slice(1);
  return (
    <div data-testid="stage-antwort" className="text-body">
      <div className="flex flex-wrap justify-between gap-x-6 gap-y-1 text-[15px] leading-[22px]">
        <p>{FROM_CODE}</p>
        <a href={"/change-analyst/alle-aenderungen?frage=" + encodeURIComponent(selection.id)} className={LEAD_LINK} data-testid="whole-answer">
          Ganze Antwort mit allen Belegen
        </a>
      </div>
      {title ? (
        <h2
          className={"font-semibold tracking-[-0.02em] text-navy " + (title.length > 90 ? "text-[22px] leading-[30px]" : "text-[22px] leading-8 wide:text-[26px]")}
          data-testid="answer-headline"
        >
          {title}
        </h2>
      ) : null}
      <div className="mt-[26px] grid gap-x-12 gap-y-8 wide:grid-cols-[500fr_604fr]">
        <div>
          {values.map((card) => (
            <ValueRow key={card.position} card={card} name={names.get(card.position) || card.position} />
          ))}
          {total ? (
            <p className="text-base leading-6" data-testid="answer-total">
              {statementParts(total.text).map((part, i) => (i % 2 ? <span key={i} className="value-certified text-[15px]">{part}</span> : part))}
            </p>
          ) : null}
          {frozen.length ? (
            <p className="mt-1.5">
              <Records records={frozen} />
            </p>
          ) : null}
          {said.map((text) => (
            <p key={text} className="mt-3 border-l-4 border-sky pl-[18px] text-base leading-6" data-testid="answer-notice">
              {text}
            </p>
          ))}
        </div>
        {proof ? (
          <div>
            <Original source={proof} />
            <p className="mt-2 flex flex-wrap justify-between gap-x-4 text-[15px] leading-[22px]">
              <span>
                Kommentar des BAG zum {longDate(proof.edition)}, Seite {proof.page}
              </span>
              <button type="button" className={LINK + " !text-blue"} onClick={() => onOpen(proof)} data-testid="answer-original">
                Original öffnen
              </button>
            </p>
            <p className="mt-[22px] text-base leading-6">{APPROVED}</p>
          </div>
        ) : null}
        {sentences.length ? (
          <div>
            <Sentences cards={sentences} asked={selection.positions} onOpen={onOpen} />
            <p className="text-base leading-6">{APPROVED}</p>
          </div>
        ) : null}
      </div>
    </div>
  );
}

const PARTIAL_LIST_NOTE = "Aus einer Aufzählung des Kommentars: Hier steht nur der Teil zu dieser Position. Die übrigen Punkte stehen in der ganzen Antwort.";

/** Verbatim quotations under the headings of the whole answer. A partial list keeps its introduction and whole points.
 * Its link opens the same marker as the full list.
 * None of the six questions has a sentence that was approved only together with an official text, a note or a table: the full answer
 * shows those (tests/unit/ai-answer.test.ts). */
function Sentences({ cards, asked, onOpen }: { cards: QuotationCard[]; asked: string[]; onOpen: (source: SourceRef) => void }) {
  const heading = (c: CommentaryCard) => c.role_heading + (asked.every((p) => c.positions.includes(p)) ? "" : ", Position " + c.positions.join(", "));
  const groups: { title: string; said: QuotationCard[] }[] = [];
  for (const c of cards)
    if (groups.at(-1)?.title === heading(c)) groups.at(-1)!.said.push(c);
    else groups.push({ title: heading(c), said: [c] });
  return groups.map(({ title, said }) => (
    <section key={said[0].approval} className="mb-2 text-base leading-6" data-testid="answer-sentences">
      <h3 className="text-lg font-semibold leading-6 text-navy">{title}</h3>
      <div className="space-y-2">
        {said.map((c) => (
          <div key={c.approval} data-testid="answer-sentence" data-role={c.role} data-position={c.positions.join(" ")}>
            <p className="whitespace-pre-line">
              <Quotation card={c} onOpen={onOpen} />
            </p>
            {isList(c.text) ? <p className="text-[15px] leading-[22px]">{c.partialList ? PARTIAL_LIST_NOTE : LIST_NOTE}</p> : null}
          </div>
        ))}
      </div>
    </section>
  ));
}

/** Each segment has its own marker, even when two are on the same page. The search terms can differ from
 * the printed words. Separate a footnote only at an exact match inside the approved text. */
function Quotation({ card, onOpen }: { card: CommentaryCard; onOpen: (source: SourceRef) => void }) {
  const places = commentaryPlaces(card.sources);
  const notes = card.segments.map((s) => /\/fn(\d+)$/.exec(s.passage_id)?.[1]);
  const points = (text: string) => text.replaceAll(" • ", "\n• ");
  const parts = [];
  let start = 0;
  for (const [i, number] of notes.entries()) {
    if (!number) continue;
    const words = places[i]?.find.join(" ");
    if (!words) continue;
    const at = card.text.indexOf(words, start);
    if (at < 0) continue;
    parts.push(points(card.text.slice(start, at)));
    parts.push(
      <span key={i} role="doc-footnote" data-marker={`[${number}] `} className="block text-[15px] before:content-[attr(data-marker)]">
        {points(words)}
      </span>,
    );
    start = at + words.length;
  }
  return (
    <>
      <span data-testid="answer-sentence-text">{parts}{points(card.text.slice(start))}</span>
      {places.map((source, i) => {
        const samePage = places.filter((s) => s.page === source.page);
        const number = notes[i];
        const suffix = number ? ` [${number}]` : samePage.length > 1 ? ` (${samePage.indexOf(source) + 1}/${samePage.length})` : "";
        return (
          <Fragment key={i}>
            {" "}
            <button type="button" className={LINK + " whitespace-nowrap text-[15px] !text-blue"} onClick={() => onOpen(source)} data-testid="answer-place">
              Kommentar des BAG, Seite {source.page}{suffix}
            </button>
          </Fragment>
        );
      })}
    </>
  );
}

/** Version and record hash of the frozen records a value comes from, the earlier edition first. */
function Records({ records }: { records: FrozenRecord[] }) {
  return (
    <span className="font-mono text-xs font-medium leading-4 tracking-[-0.02em]" data-testid="frozen-records">
      {records.map((r, i) => (
        <span key={r.record_hash + i}>
          {i ? " → " : ""}
          <span title={`${longDate(r.edition)}, record_hash ${r.record_hash}`} data-testid="frozen-chip">
            v{r.version} {shortHash(r.record_hash)}
          </span>
        </span>
      ))}
    </span>
  );
}

function ValueRow({ card, name }: { card: ValueCard | NewCard; name: string }) {
  const change = card.kind === "value" && card.state === "geändert";
  return (
    <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4 border-b border-line pb-2.5" data-testid="answer-value" data-position={card.position}>
      <div className="min-w-0 flex-1 basis-[210px]">
        <p className="text-lg leading-[26px]">{name}</p>
        <Records records={card.frozen} />
      </div>
      <p className="whitespace-nowrap">
        <span className="value-certified text-[32px] leading-10 tracking-[-0.03em]">
          {card.kind === "new" ? card.value : change ? `${card.from_value} → ${card.to_value}` : card.to_value}
        </span>
        <span className="ml-2.5 text-base">{card.kind === "new" ? "TP, neu in der Liste" : change ? "TP" : "TP, unverändert"}</span>
      </p>
    </div>
  );
}

type Box = PageView["boxes"][number];

/** The boxes of the words as one band per printed line. */
export function lineBands(boxes: Box[]): Box[] {
  const lines: Box[] = [];
  for (const b of [...boxes].sort((a, c) => a.y0 - c.y0 || a.x0 - c.x0)) {
    const same = lines.find((l) => Math.min(l.y1, b.y1) - Math.max(l.y0, b.y0) > 0.5 * Math.min(l.y1 - l.y0, b.y1 - b.y0));
    if (!same) lines.push({ ...b });
    else Object.assign(same, { x0: Math.min(same.x0, b.x0), x1: Math.max(same.x1, b.x1), y0: Math.min(same.y0, b.y0), y1: Math.max(same.y1, b.y1) });
  }
  // the boxes of two lines overlap by a hair: a band ends where the next one begins, so that none is painted twice
  lines.forEach((l, i) => i && (lines[i - 1].y1 = Math.min(lines[i - 1].y1, l.y0)));
  return lines;
}

/** What of the page is shown: the text column's width and the marked lines, with as much of the page below them as fits whole
 * lines, so that no line is cut in two: two after a marked paragraph, one after a single marked line. */
export function cropOf(bands: Box[]): Box {
  const [top, bottom] = [Math.min(...bands.map((b) => b.y0)), Math.max(...bands.map((b) => b.y1))];
  const pitch = (bottom - top) / bands.length;
  const [left, right] = [Math.min(...bands.map((b) => b.x0)), Math.max(...bands.map((b) => b.x1))];
  const below = (bands.length > 1 ? 2 : 1) * pitch + 0.004;
  return { x0: Math.max(0, Math.min(left - 0.02, 0.12)), x1: Math.min(1, Math.max(right + 0.02, 0.9)), y0: Math.max(0, top - 0.008), y1: Math.min(1, bottom + below) };
}

/** The page of the BAG as the sources route renders it from the hash-checked original, cut to the marked sentence. */
function Original({ source }: { source: SourceRef }) {
  const [view, setView] = useState<PageView | null>(null);
  const [failed, setFailed] = useState(false);
  const [drawn, setDrawn] = useState(false); // the marks come with the page, never over an empty one
  useEffect(() => {
    let live = true;
    setView(null);
    setFailed(false);
    setDrawn(false);
    const query = new URLSearchParams({ mode: source.mode });
    source.find.forEach((term) => query.append("find", term));
    if (source.occurrence !== null) query.set("occurrence", String(source.occurrence));
    fetch(`/api/analyst/sources/${source.document_sha256}/pages/${source.page}?${query}`)
      .then(async (res) => {
        const body = (await res.json()) as PageView;
        if (!live) return;
        if (res.ok && body.found && body.boxes.length) setView(body);
        else setFailed(true);
      })
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, [source]);
  if (failed)
    return (
      <p className="rounded-md border border-line px-4 py-3 text-base leading-6" data-testid="answer-page-missing">
        Darstellung nicht verfügbar
      </p>
    );
  const bands = view ? lineBands(view.boxes) : [];
  const crop = view ? cropOf(bands) : { x0: 0, x1: 1, y0: 0, y1: 0.2 };
  const [w, h] = [crop.x1 - crop.x0, crop.y1 - crop.y0];
  const ratio = view ? (w * view.width) / (h * view.height) : 5;
  return (
    <div className="relative w-full overflow-hidden rounded-md border border-line bg-card" style={{ aspectRatio: String(ratio) }} data-testid="answer-page">
      {view ? (
        <>
          {/* eslint-disable-next-line @next/next/no-img-element -- a page rendered by the Analyst API */}
          <img
            src={bffPath(view.image)}
            alt={`Ausschnitt aus Seite ${source.page} des Kommentars, der belegende Satz ist markiert`}
            onLoad={() => setDrawn(true)}
            onError={() => setFailed(true)}
            className="absolute left-0 top-0 max-w-none"
            style={{ width: 100 / w + "%", transform: `translate(${-100 * crop.x0}%, ${-100 * crop.y0}%)` }}
          />
          {(drawn ? bands : []).map((b, i) => (
            <span
              key={i}
              data-testid="answer-mark"
              className="absolute bg-sky/30 mix-blend-multiply"
              style={{ left: (100 * (b.x0 - crop.x0)) / w + "%", top: (100 * (b.y0 - crop.y0)) / h + "%", width: (100 * (b.x1 - b.x0)) / w + "%", height: (100 * (b.y1 - b.y0)) / h + "%" }}
            />
          ))}
        </>
      ) : null}
    </div>
  );
}
