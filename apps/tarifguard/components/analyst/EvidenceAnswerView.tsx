import { HashChip, VersionChip } from "@/components/brand";
import { longDate } from "@/lib/analyst";
import {
  type Bridge,
  type Check,
  CHECK_COUNTS,
  CHECK_FOUND_ONE,
  CHECK_HEADING,
  CHECK_SCOPE,
  type CheckCountKey,
  type CommentaryCard,
  DIFFERENCE_HEADING,
  type Element,
  type EvidenceAnswer,
  FOUND_LABEL,
  isList,
  LIST_NOTE,
  type Notice,
  type SourceRef,
  STORED_FOUND_LABEL,
  type TextCard,
  type ValueCard,
} from "@/lib/evidence";
import type { StoredAnswer } from "@/lib/stored-shape";

/** A live answer, or a stored one of 20 December 2026 (lib/stored-shape.ts): that day's answer has no
 * check on its blocks and notices and no computed difference on its text cards, so none is drawn. */
type AnyAnswer = EvidenceAnswer | StoredAnswer;
type AnyElement = AnyAnswer["positions"][number]["elements"][number];
type AnyText = Extract<AnyElement, { kind: "text" }>;
type AnyCommentary = Extract<AnyElement, { kind: "commentary" }>;
type AnyNotice = Extract<AnyElement, { kind: "notice" }>;

/**
 * The evidence answer (Belegantwort) as the reader sees it, rendered only from an object that
 * lib/evidence.ts parsed: no text of this view comes from anywhere else, and no model wrote any of
 * it. The order is the server's: per position block its elements as given, the pair block last.
 * Official values stand in navy mono with the version and record hash chips of the frozen records
 * they come from (the visual law of frozen values); the commentary sentences
 * are approved verbatim quotes of the BAG commentary, each under its role and with the bridge that
 * links it to the asked position. A neighbouring sentence that its block has already shown in full, as a
 * card of its own further up, is only pointed to (BridgeView). Every source opens its original at the
 * marked place (onOpen).
 * Each block ends with the state of its check: how many sentences the approval sheet holds for the
 * target and how each was decided, or why it could not be put before the author, as counts and
 * reason classes only, never a sentence, page or row that is not approved; a role without an
 * approved sentence names the same state as its case. The details hold only identifiers and numbers.
 * Two fixed lines say what the reader must not read into it: a decided approval sheet does not make the
 * answer complete, because the sheet is not the whole commentary, and not every item of a quoted list has
 * to concern the asked position.
 * A stored answer of 20 December 2026 is drawn in the shape of its day: without the states of the
 * checks, the differences of the wording and these two lines, which came after it, with every
 * neighbouring sentence whole, and with that day's label of the search.
 */
export function EvidenceAnswerView({ answer, onOpen }: { answer: AnyAnswer; onOpen: (source: SourceRef) => void }) {
  const { question, search } = answer;
  return (
    <section
      className="space-y-5"
      lang="de"
      data-testid="evidence-answer"
      data-answer-id={answer.answer_id}
      data-revision={answer.revision}
    >
      <header className="space-y-2 rounded-lg border border-line bg-card p-5" data-testid="answer-header">
        <h2 className="text-base font-semibold text-navy">Belegantwort</h2>
        <p className="text-sm text-body">
          <span data-testid="answer-positions">
            {question.positions.length > 1 ? "Positionen " : "Position "}
            <span className="font-mono text-navy">{question.positions.join(" und ")}</span>
          </span>
          {", "}
          <span data-testid="answer-editions">
            Fassung {longDate(question.from_edition)} → Fassung {longDate(question.to_edition)}
          </span>
        </p>
        <p className="flex flex-wrap gap-2 text-xs">
          <span className="chip-version max-sm:whitespace-normal" data-testid="answer-search-way">
            {search.way}
          </span>
          <span className="chip-version" data-testid="answer-mode">
            {answer.mode}
          </span>
          <span className="chip-version" data-testid="answer-model">
            {answer.model}
          </span>
        </p>
      </header>

      {answer.notices.length ? (
        <div className="space-y-2" data-testid="answer-notices">
          {answer.notices.map((notice, i) => (
            <NoticeCard key={i} notice={notice} />
          ))}
        </div>
      ) : null}

      {/* a live answer's block has the state of its check (null where it is withheld), a stored one none */}
      {answer.positions.map((block) => (
        <section
          key={block.position}
          className="space-y-3 rounded-lg border border-line bg-card p-5"
          data-testid="block"
          data-block={block.position}
        >
          <h3 className="text-sm font-semibold text-navy">
            Position <span className="font-mono">{block.position}</span>
          </h3>
          <Elements elements={block.elements} live={"check" in block} onOpen={onOpen} />
          {"check" in block && block.check ? <CheckView check={block.check} /> : null}
        </section>
      ))}

      {answer.pair ? (
        <section className="space-y-3 rounded-lg border border-line bg-card p-5" data-testid="block" data-block="pair">
          <h3 className="text-sm font-semibold text-navy">
            Beide Positionen: <span className="font-mono">{answer.pair.positions.join(" und ")}</span>
          </h3>
          <Elements elements={answer.pair.elements} live={"check" in answer.pair} onOpen={onOpen} />
          {"check" in answer.pair && answer.pair.check ? <CheckView check={answer.pair.check} /> : null}
        </section>
      ) : null}

      <Details answer={answer} />
    </section>
  );
}

function Elements({
  elements,
  live,
  onOpen,
}: {
  elements: (Element | AnyElement)[];
  live: boolean;
  onOpen: (source: SourceRef) => void;
}) {
  return (
    <div className="space-y-3">
      {elements.map((element, i) => {
        switch (element.kind) {
          case "value":
            return <ValueView key={i} card={element} onOpen={onOpen} />;
          case "text":
            return <TextView key={i} card={element} onOpen={onOpen} />;
          case "commentary":
            return (
              <CommentaryView
                key={i}
                card={element}
                live={live}
                above={live ? elements.slice(0, i).flatMap((e) => (e.kind === "commentary" ? [e.text] : [])) : []}
                onOpen={onOpen}
              />
            );
          case "notice":
            return <NoticeCard key={i} notice={element} />;
        }
      })}
    </div>
  );
}

function ValueView({ card, onOpen }: { card: ValueCard; onOpen: (source: SourceRef) => void }) {
  return (
    <article
      className="space-y-2 rounded-md border border-line px-4 py-3"
      data-testid="card"
      data-kind="value"
      data-position={card.position}
    >
      <p className="flex flex-wrap items-center gap-2 text-xs font-medium text-muted">
        Taxpunkte <span className="chip-version" data-testid="value-state">{card.state}</span>
      </p>
      <p className="text-base" data-testid="value-values">
        <span className="value-certified">{card.from_value} {card.unit}</span>
        {" → "}
        <span className="value-certified">{card.to_value} {card.unit}</span>
      </p>
      <p className="text-xs text-body" data-testid="value-editions">
        Fassung {longDate(card.from_edition)} → Fassung {longDate(card.to_edition)}
      </p>
      {card.frozen.length ? (
        <p className="flex flex-wrap items-center gap-2 text-xs text-muted" data-testid="frozen-records">
          {card.frozen.map((record) => (
            <span
              key={record.edition}
              className="flex flex-wrap items-center gap-1"
              data-testid="frozen-record"
              data-edition={record.edition}
              data-version={record.version}
              data-hash={record.record_hash}
            >
              <span className="whitespace-nowrap">eingefroren {longDate(record.edition)}:</span>{" "}
              <span className="flex items-center gap-1 whitespace-nowrap">
                <VersionChip version={record.version} />
                <HashChip hash={record.record_hash} />
              </span>
            </span>
          ))}
        </p>
      ) : null}
      {card.difference !== null ? (
        <p className="text-sm text-body" data-testid="value-difference">
          Differenz <span className="font-mono text-navy">{card.difference} {card.unit}</span>
          {card.difference_label ? <span className="chip-version ml-2">{card.difference_label}</span> : null}
        </p>
      ) : null}
      <Sources sources={card.sources} onOpen={onOpen} />
    </article>
  );
}

function TextView({ card, onOpen }: { card: TextCard | AnyText; onOpen: (source: SourceRef) => void }) {
  return (
    <article
      className="space-y-2 rounded-md border border-line px-4 py-3"
      data-testid="card"
      data-kind="text"
      data-position={card.position}
      data-column={card.column}
    >
      <p className="text-xs font-medium text-muted">
        Spalte <span className="text-navy" data-testid="text-column">{card.column}</span>
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="space-y-1">
          <p className="text-xs text-muted" data-testid="text-from-cell">
            Fassung {longDate(card.change.from_edition)}, Zelle <span className="font-mono text-navy">{card.from_cell}</span>
          </p>
          <p className="whitespace-pre-wrap break-words text-sm text-navy" data-testid="text-from">
            {card.from_text}
          </p>
        </div>
        <div className="space-y-1">
          <p className="text-xs text-muted" data-testid="text-to-cell">
            Fassung {longDate(card.change.to_edition)}, Zelle <span className="font-mono text-navy">{card.to_cell}</span>
          </p>
          <p className="whitespace-pre-wrap break-words text-sm text-navy" data-testid="text-to">
            {card.to_text}
          </p>
        </div>
      </div>
      <p className="text-xs text-muted" data-testid="text-label">
        {card.label}
      </p>
      {"difference" in card ? (
        <div className="space-y-1 text-sm text-body" data-testid="text-difference" data-state={card.difference.state}>
          <p className="flex flex-wrap items-center gap-2 text-xs font-medium text-muted">
            {DIFFERENCE_HEADING} <span className="chip-version">{card.difference.label}</span>
          </p>
          {card.difference.runs.length ? (
            <ul className="space-y-0.5">
              {card.difference.runs.map((run, i) => (
                <li key={i} data-testid="text-run">
                  «{run.before}» → «{run.after}»
                </li>
              ))}
            </ul>
          ) : (
            <p data-testid="text-difference-statement">{card.difference.text}</p>
          )}
        </div>
      ) : null}
      <Sources sources={card.sources} onOpen={onOpen} />
    </article>
  );
}

/** `above` holds the sentences of the commentary cards before this one in its block, as shown. */
function CommentaryView({
  card,
  live,
  above,
  onOpen,
}: {
  card: CommentaryCard | AnyCommentary;
  live: boolean;
  above: string[];
  onOpen: (source: SourceRef) => void;
}) {
  return (
    <article
      className="space-y-2 rounded-md border border-line px-4 py-3"
      data-testid="card"
      data-kind="commentary"
      data-role={card.role}
      data-position={card.positions.join(" ")}
    >
      <h4 className="text-sm font-semibold text-navy" data-testid="commentary-heading">
        {card.role_heading}
      </h4>
      <blockquote className="rounded-md border-l-4 border-sky bg-bg px-3 py-2 text-sm text-body" data-testid="commentary-text">
        {card.text}
      </blockquote>
      {live && isList(card.text) ? (
        <p className="text-xs text-muted" data-testid="list-note">
          {LIST_NOTE}
        </p>
      ) : null}
      {card.bridges.map((bridge, i) => (
        <BridgeView key={i} bridge={bridge} above={above} onOpen={onOpen} />
      ))}
      <Sources sources={card.sources} onOpen={onOpen} />
      <p className="text-xs text-muted" data-testid="commentary-found">
        {live ? FOUND_LABEL : STORED_FOUND_LABEL}: {card.found}
      </p>
    </article>
  );
}

/** The line in place of a neighbouring sentence that stands whole further up: its first eight words. */
const pointsAbove = (text: string) =>
  "Dieser Satz steht weiter oben als eigener Beleg: «" + text.split(" ").slice(0, 8).join(" ") + " …»";

/** What links the sentence to its position. Its text stands whole, unless a commentary card above it in the
 * same block shows exactly this text: then a line points there. Label and sources stay either way. */
function BridgeView({ bridge, above, onOpen }: { bridge: Bridge; above: string[]; onOpen: (source: SourceRef) => void }) {
  return (
    <div
      className="space-y-1 rounded-md bg-bg px-3 py-2 text-sm"
      data-testid="bridge"
      data-bridge-kind={bridge.kind}
      data-position={bridge.position}
    >
      <p className="font-medium text-navy" data-testid="bridge-label">
        {bridge.label}
      </p>
      {bridge.text !== null ? (
        <p className="text-body" data-testid="bridge-text">
          {above.includes(bridge.text) ? pointsAbove(bridge.text) : bridge.text}
        </p>
      ) : null}
      {bridge.sources.length ? <Sources sources={bridge.sources} onOpen={onOpen} /> : null}
    </div>
  );
}

function NoticeCard({ notice }: { notice: Notice | AnyNotice }) {
  return (
    <article
      className="space-y-1 rounded-md bg-warning/10 px-4 py-3 text-sm"
      data-testid="card"
      data-kind="notice"
      data-code={notice.code}
      data-position={notice.position ?? undefined}
    >
      <p className="font-medium text-body" data-testid="notice-text">
        {notice.text}
      </p>
      {"check_text" in notice && notice.check_text !== null ? (
        <p className="text-xs text-body" data-testid="notice-check" data-check={notice.check ?? undefined}>
          {notice.check_text}
        </p>
      ) : null}
      {notice.position !== null || notice.column !== null || notice.reference !== null ? (
        <p className="flex flex-wrap gap-3 text-xs text-muted">
          {notice.position !== null ? (
            <span data-testid="notice-position">
              Position <span className="font-mono">{notice.position}</span>
            </span>
          ) : null}
          {notice.column !== null ? <span data-testid="notice-column">Spalte {notice.column}</span> : null}
          {notice.reference !== null ? <span data-testid="notice-reference">{notice.reference}</span> : null}
        </p>
      ) : null}
    </article>
  );
}

/** The state of the approval sheet for a block: its fixed text, the sentences on the sheet and every other
 * count that is not zero, each with its fixed label (lib/evidence.ts CHECK_COUNTS, shared with the
 * server), and with the counts the line that this does not say whether the answer is complete. */
function CheckView({ check }: { check: Check }) {
  const counts = check.counts;
  const shown = counts
    ? (Object.keys(CHECK_COUNTS) as CheckCountKey[]).filter((k) => k === "found" || counts[k] > 0)
    : [];
  return (
    <article
      className="space-y-1 rounded-md border border-line px-4 py-3 text-sm"
      data-testid="card"
      data-kind="check"
      data-check={check.state}
    >
      <p className="text-xs font-medium text-muted">{CHECK_HEADING}</p>
      <p className="text-body" data-testid="check-text">
        {check.text}
      </p>
      {counts ? (
        <>
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-body" data-testid="check-counts">
            {shown.map((k) => (
              <li key={k} data-testid="check-count" data-count={k}>
                <span className="font-semibold">{counts[k]}</span>{" "}
                {k === "found" && counts[k] === 1 ? CHECK_FOUND_ONE : CHECK_COUNTS[k]}
              </li>
            ))}
          </ul>
          <p className="text-xs text-body" data-testid="check-scope">
            {CHECK_SCOPE}
          </p>
        </>
      ) : null}
    </article>
  );
}

/** Where a source opens: its page, or its workbook cells. */
export function sourcePlace(source: SourceRef): string {
  if (source.mode === "cells") return (source.cells.length > 1 ? "Zellen " : "Zelle ") + source.cells.join(", ");
  return "S. " + source.page;
}

function Sources({ sources, onOpen }: { sources: SourceRef[]; onOpen: (source: SourceRef) => void }) {
  if (!sources.length) return null;
  return (
    <p className="flex flex-wrap gap-2" data-testid="sources">
      {sources.map((source, i) => (
        <button
          key={i}
          type="button"
          onClick={() => onOpen(source)}
          data-testid="source"
          data-kind={source.kind}
          data-edition={source.edition}
          data-mode={source.mode}
          data-sha={source.document_sha256}
          data-page={source.page ?? undefined}
          data-cells={source.mode === "cells" ? source.cells.join(" ") : undefined}
          data-find={JSON.stringify(source.find)}
          data-occurrence={source.occurrence ?? undefined}
          className="rounded border border-line px-2 py-1 text-xs text-blue hover:border-sky hover:text-navy"
        >
          {source.label}, {longDate(source.edition)}, {sourcePlace(source)}
        </button>
      ))}
    </p>
  );
}

function Details({ answer }: { answer: AnyAnswer }) {
  const elements: (Element | AnyElement)[] = [
    ...(answer.positions as { elements: (Element | AnyElement)[] }[]).flatMap((b) => b.elements),
    ...(answer.pair?.elements ?? []),
  ];
  const approvals = elements.flatMap((e) => (e.kind === "commentary" ? [e.approval] : []));
  const { search } = answer;
  return (
    <details className="rounded-lg border border-line bg-card p-4 text-xs text-body" data-testid="answer-details">
      <summary className="cursor-pointer text-sm font-semibold text-navy">Kennungen und Suchlauf</summary>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        <dt className="text-muted">Antwort</dt>
        <dd className="font-mono" data-testid="detail-answer-id">{answer.answer_id}</dd>
        <dt className="text-muted">Revision</dt>
        <dd className="font-mono" data-testid="detail-revision">{answer.revision}</dd>
        <dt className="text-muted">Vergleich</dt>
        <dd className="break-all font-mono">{answer.question.comparison_key}</dd>
        <dt className="text-muted">Freigaben</dt>
        <dd className="font-mono" data-testid="detail-approvals">
          {approvals.length ? approvals.map((id, i) => <span key={i} className="block">{id}</span>) : "keine"}
        </dd>
        <dt className="text-muted">Suche</dt>
        <dd data-testid="detail-search-state">{search.state}</dd>
        <dt className="text-muted">Index</dt>
        <dd className="font-mono" data-testid="detail-index">
          {search.index_schema ?? "nicht ermittelt"}
          {search.index_revision !== null ? ", Revision " + search.index_revision : ""}
        </dd>
      </dl>
      {search.runs.map((run) => (
        <div key={run.positions.join(" ")} className="mt-3" data-testid="detail-run" data-position={run.positions.join(" ")}>
          <p className="font-medium text-navy">
            Rangliste <span className="font-mono">{run.positions.join(" und ")}</span>
          </p>
          <ol className="mt-1 space-y-0.5 font-mono">
            {run.ranks.map((rank) => (
              <li key={rank.rank} data-testid="detail-rank">
                {rank.rank}. {rank.passage_id}
              </li>
            ))}
          </ol>
        </div>
      ))}
    </details>
  );
}
