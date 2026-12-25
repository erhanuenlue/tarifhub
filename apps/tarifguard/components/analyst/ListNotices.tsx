import { Fragment, useId } from "react";

import { Sources } from "@/components/analyst/EvidenceAnswerView";
import type { SourceRef } from "@/lib/evidence";
import {
  inCell,
  type ListCheck,
  type ListColumn,
  type ListPart,
  type ListPlace,
  NOT_COMPARED,
  notCompared,
  NOTICE_HEADING,
  NOTICE_SCOPE,
  noticeSentence,
  onPages,
  WHOLE_LIST_TEXTS,
} from "@/lib/list-check";

/**
 * Below the answer and never part of it: where the BAG's Excel file and its PDF of the list do not say the same of a position
 * asked, both wordings with their places. It stands only where something differs or could not be compared, and it is a neutral
 * notice, no warning: TarifHub does not decide which file is right. The server says what differs (tools/commentary_rag/list_check.py).
 */
export function ListNotices({ check, onOpen }: { check: ListCheck; onOpen: (source: SourceRef) => void }) {
  const id = useId();
  const shown = check.positions.filter((p) => p.state === NOT_COMPARED || p.columns.length > 0);
  if (!shown.length) return null;
  const several = check.positions.length > 1; // with a pair each notice stands under its position
  const Heading = several ? "h3" : "h2";
  return (
    <section className="space-y-5 rounded-lg border border-line bg-card p-5" lang="de" aria-labelledby={id + "0"} data-testid="list-notices">
      {shown.map((p, i) => (
        <div key={p.position} className="space-y-5" data-testid="list-position" data-position={p.position} data-state={p.state}>
          {p.state === NOT_COMPARED ? (
            <p id={id + i} className="text-sm text-body">
              {notCompared(p.position)}
            </p>
          ) : (
            <>
              {several ? <h2 className="font-mono text-sm font-semibold text-navy">{p.position}</h2> : null}
              {p.columns.map((c, n) => (
                <article key={c.column} className="space-y-3" data-testid="list-column" data-column={c.column}>
                  <Heading id={n === 0 ? id + i : undefined} className="text-base font-semibold text-navy">
                    {NOTICE_HEADING}
                  </Heading>
                  <p className="max-w-3xl text-sm leading-relaxed text-body">{noticeSentence(check.edition, c.column)}</p>
                  <Places column={c} onOpen={onOpen} />
                </article>
              ))}
            </>
          )}
        </div>
      ))}
      {shown.some((p) => p.columns.length) ? (
        <p className="text-xs text-body" data-testid="list-scope">
          {NOTICE_SCOPE}
        </p>
      ) : null}
    </section>
  );
}

function Places({ column, onOpen }: { column: ListColumn; onOpen: (source: SourceRef) => void }) {
  const { workbook, pdf } = column;
  const cells = workbook.places.flatMap((p) => p.source.cells);
  return (
    <>
      {workbook.places.map((place, i) => (
        <PlaceView key={i} file="workbook" where={inCell(place.source.cells)} place={place} onOpen={onOpen} />
      ))}
      {pdf.places.map((place, i) => (
        <PlaceView key={i} file="pdf" where={onPages([place.source.page!])} place={place} onOpen={onOpen} />
      ))}
      <details data-testid="list-whole">
        <summary className="cursor-pointer text-xs text-blue">{WHOLE_LIST_TEXTS}</summary>
        <div className="mt-2 grid gap-3 sm:grid-cols-2">
          <Whole where={inCell(cells)} parts={workbook.whole} />
          <Whole where={onPages(pdf.pages)} parts={pdf.whole} />
        </div>
      </details>
    </>
  );
}

function PlaceView({ file, where, place, onOpen }: { file: string; where: string; place: ListPlace; onOpen: (source: SourceRef) => void }) {
  return (
    <div className="space-y-1.5 rounded-md border border-line px-4 py-3" data-testid="list-place" data-file={file}>
      <p className="text-xs text-body" data-testid="list-where">
        {where}
      </p>
      <p className="break-words text-sm leading-relaxed text-navy" data-testid="list-excerpt">
        {place.cut_before ? "… " : null}
        {place.windows.map((parts, i) => (
          <Fragment key={i}>
            {i ? " … " : null}
            <Marked parts={parts} />
          </Fragment>
        ))}
        {place.cut_after ? " …" : null}
      </p>
      <Sources sources={[place.source]} live onOpen={onOpen} />
    </div>
  );
}

function Whole({ where, parts }: { where: string; parts: ListPart[] }) {
  return (
    <div className="min-w-0 space-y-1">
      <p className="text-xs text-body" data-testid="list-where">
        {where}
      </p>
      <p className="whitespace-pre-wrap break-words text-sm text-navy" data-testid="list-text">
        <Marked parts={parts} />
      </p>
    </div>
  );
}

/** The words that differ are marked, underlined and bold: not by colour alone. */
function Marked({ parts }: { parts: ListPart[] }) {
  return parts.map((part, i) =>
    part.differs ? (
      <mark key={i} className="rounded-sm bg-sky-tint px-0.5 font-semibold text-navy underline decoration-2 underline-offset-2">
        {part.text}
      </mark>
    ) : (
      <Fragment key={i}>{part.text}</Fragment>
    ),
  );
}
