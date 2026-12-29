import { Fragment, type ReactNode } from "react";

import { useTerms } from "@/components/analyst/terms";
import { HashChip, VersionChip } from "@/components/brand";
import { longDate } from "@/lib/analyst";
import {
  APPROVED_FORMS,
  type Bridge,
  type Check,
  CHECK_COUNTS,
  CHECK_FOUND_ONE,
  CHECK_HEADING,
  CHECK_SCOPE,
  type CheckCountKey,
  type CommentaryCard,
  DIFFERENCE_HEADING,
  EARLIER,
  EDITORIAL_FORMS,
  EMPTY_CELL,
  type Element,
  type EvidenceAnswer,
  type FileNote,
  footnoteWords,
  FOUND_LABEL,
  type FrozenRecord,
  HISTORY_CLOSED,
  HISTORY_NOTE,
  isList,
  LATER,
  LIST_NOTE,
  LONG_NAME,
  type NewCard,
  NO_NUMBER,
  type Notice,
  OVERVIEW_HEADING,
  OVERVIEW_NOTE,
  type Overview,
  type PositionName,
  type PositionSets,
  PROOF_HEADING,
  type Role,
  ROLE_HEADINGS,
  ROW_CELLS,
  SET_LINES,
  shortDesignation,
  type SourceRef,
  type Statement,
  statementParts,
  STORED_FOUND_LABEL,
  type TableRow,
  type TextCard,
  type ValueCard,
  WHOLE_NAME,
  WHOLE_TEXTS,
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
 * it. The result stands first (OverviewView): the values of the asked positions side by side and the
 * server's short statements, each with its originals. Then come what joins the two positions of a pair
 * and each position's block, their elements in the server's order. This view computes nothing.
 * Closed by default, and in the page all the same: a block's history, the originals of the overview,
 * and per commentary sentence what links it to its position and whether the search found it. In a pair whose
 * common part quotes the BAG, also every role of a position that quotes more than SHORT_PART sentences: what
 * joins the two stands above, and each heading stays in sight as the line that opens it.
 * Official values stand in navy mono with the version and record hash chips of the frozen records
 * they come from (the visual law of frozen values); the commentary sentences
 * are approved verbatim quotes of the BAG commentary, each under its role and with the bridge that
 * links it to the asked position. Each stands in full once: a sentence that the part of both positions
 * shows is only pointed to in the part of a position (its card stays, with heading, sources and proof), and so
 * is a neighbouring sentence that its block has already shown in full, as a card of its own further up
 * (CommentaryView, BridgeView). Every source opens its original at the marked place (onOpen); links side by
 * side that would read the same also show the first words of their place (Sources).
 * Each block ends with the state of its check: how many sentences the approval sheet holds for the
 * target and how each was decided, or why it could not be put before the author, as counts and
 * reason classes only, never a sentence, page or row that is not approved; a role without an
 * approved sentence names the same state as its case. The details hold only identifiers and numbers.
 * What restricts a statement or a sentence stands in the same element and never in a closed part of it: the note about the
 * files under its correction, the limitation under the sentence that is approved only with it, the line on the files under an
 * editorial note. At the top, corrections and what concerns the workbook alone stand apart from what changes in substance.
 * Two fixed lines say what the reader must not read into it: a decided approval sheet does not make the
 * answer complete, because the sheet is not the whole commentary, and not every item of a quoted list has
 * to concern the asked position.
 * A stored answer of 20 December 2026 is drawn in the shape of its day: without the states of the
 * checks, the differences of the wording and these two lines, which came after it, with every
 * sentence whole wherever it stands, that day's links and label of the search, no overview, nothing closed and
 * the pair last.
 */
export function EvidenceAnswerView({ answer, onOpen }: { answer: AnyAnswer; onOpen: (source: SourceRef) => void }) {
  const { question, search } = answer;
  const live = "overview" in answer; // a stored answer has no such field
  const overview = live ? answer.overview : null; // null where no asked position has a confirmed value
  const blocks: { position: string; elements: AnyElement[]; check?: Check | null }[] = answer.positions;
  const values = overview ? blocks.flatMap((b) => b.elements.filter(isValue)) : [];
  // what the part of both positions quotes, above the parts of each
  const joint = live ? (answer.pair?.elements ?? []).filter((e): e is CommentaryCard => e.kind === "commentary") : [];
  const pair = answer.pair ? (
    <section className="space-y-3 rounded-lg border border-line bg-card p-5" data-testid="block" data-block="pair">
      <h3 className="text-sm font-semibold text-navy">
        Beide Positionen: <span className="font-mono">{answer.pair.positions.join(" und ")}</span>
      </h3>
      <Elements elements={answer.pair.elements} live={"check" in answer.pair} onOpen={onOpen} />
      {"check" in answer.pair && answer.pair.check ? <CheckView check={answer.pair.check} /> : null}
    </section>
  ) : null;
  return (
    <section
      className="space-y-5"
      lang="de"
      data-testid="evidence-answer"
      data-answer-id={answer.answer_id}
      data-revision={answer.revision}
    >
      <header className="flex flex-wrap items-baseline gap-x-4 gap-y-1 rounded-lg border border-line bg-card px-5 py-2" data-testid="answer-header">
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
        <p className="flex w-full flex-wrap gap-2 text-xs">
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
            <NoticeCard key={i} notice={notice} onOpen={onOpen} />
          ))}
        </div>
      ) : null}

      {overview ? <OverviewView overview={overview} values={values} onOpen={onOpen} /> : null}

      {/* what joins the two positions stands before the long blocks of each */}
      {live ? pair : null}

      {/* a live answer's block has the state of its check (null where it is withheld), a stored one none */}
      {blocks.map((block) => (
        <section
          key={block.position}
          className="space-y-3 rounded-lg border border-line bg-card p-5"
          data-testid="block"
          data-block={block.position}
        >
          <h3 className="text-sm font-semibold text-navy">
            Position <span className="font-mono">{block.position}</span>
          </h3>
          <Elements
            elements={overview ? block.elements.filter((e) => !isValue(e)) : block.elements}
            live={live}
            joint={joint}
            onOpen={onOpen}
          />
          {block.check ? <CheckView check={block.check} /> : null}
        </section>
      ))}

      {live ? null : pair}

      <Details answer={answer} />
    </section>
  );
}

/** The card of a position's tax points: compared between both editions, or new in the later one. */
function isValue(element: AnyElement): element is ValueCard | NewCard {
  return element.kind === "value" || element.kind === "new";
}

/** The result first: each asked position's official values side by side, under each what changed there, and
 * below them what the commentary says of both steps together and of what is still to come. */
function OverviewView({
  overview,
  values,
  onOpen,
}: {
  overview: Overview;
  values: (ValueCard | NewCard)[];
  onOpen: (source: SourceRef) => void;
}) {
  const two = values.length > 1;
  const name = (position: string) => overview.names.find((n) => n.position === position);
  const ofOne = (s: Statement) => !["offset", "total", "evaluation"].includes(s.form);
  const editorial = (s: Statement) => EDITORIAL_FORMS.includes(s.form);
  const own = (position: string) => overview.statements.filter((s) => ofOne(s) && s.positions.includes(position));
  // beside another position, a statement about one of the two says which
  const about = (s: Statement) =>
    two && s.positions.length === 1 ? `${name(s.positions[0])?.text ?? "Position"} (${s.positions[0]})` : undefined;
  return (
    <section className="space-y-4 rounded-lg border border-line bg-card p-5" data-testid="overview" data-block="overview">
      <h3 className="text-sm font-semibold text-navy">{OVERVIEW_HEADING}</h3>
      <div className={two ? "grid gap-4 md:grid-cols-2" : undefined}>
        {values.map((card) => (
          <div key={card.position} className="space-y-3" data-testid="overview-position" data-position={card.position}>
            {card.kind === "new" ? (
              <NewView card={card} name={name(card.position)} onOpen={onOpen} />
            ) : (
              <ValueView card={card} name={name(card.position)} live onOpen={onOpen} />
            )}
            {own(card.position).filter((s) => !editorial(s)).map((s) => (
              <StatementView key={s.text} statement={s} onOpen={onOpen} />
            ))}
            {own(card.position).some(editorial) ? (
              <div className="space-y-3 border-t border-line pt-3" data-testid="overview-editorial">
                {own(card.position).filter(editorial).map((s) => (
                  <StatementView key={s.text} statement={s} onOpen={onOpen} />
                ))}
              </div>
            ) : null}
          </div>
        ))}
      </div>
      {overview.statements
        .filter((s) => !ofOne(s))
        .map((s) => (
          <StatementView key={s.text} statement={s} about={about(s)} onOpen={onOpen} />
        ))}
      <p className="text-xs text-muted" data-testid="overview-note">
        {OVERVIEW_NOTE}
      </p>
    </section>
  );
}

/** One statement, whole and as the server gave it, its official values in the certified style; `about` names its
 * position where two stand side by side. An official text stands verbatim under its heading with its place in sight, a new
 * edition below the earlier one, and a note that restricts the statement directly under it, in the same element. */
function StatementView({
  statement,
  about,
  onOpen,
}: {
  statement: Statement;
  about?: string;
  onOpen: (source: SourceRef) => void;
}) {
  const { mark, note } = useTerms();
  return (
    <div
      className="space-y-1"
      data-testid="card"
      data-kind="statement"
      data-form={statement.form}
      data-position={statement.positions.join(" ")}
    >
      {statement.heading ? (
        <p className="text-xs font-medium text-muted" data-testid="statement-heading">
          {statement.heading}
        </p>
      ) : null}
      <p
        className={statement.heading ? "whitespace-pre-wrap break-words text-base text-navy" : "text-base text-body"}
        data-testid="statement-line"
      >
        {about ? <span className="font-medium">{about}: </span> : null}
        {/* the numbers of the earlier forms are official values; a position number or a computed result is none */}
        {APPROVED_FORMS.includes(statement.form)
          ? statement.text
          : statementParts(statement.text).map((part, i) =>
              i % 2 ? (
                <span key={i} className="value-certified">
                  {part}
                </span>
              ) : (
                <Fragment key={i}>{mark(part)}</Fragment>
              ),
            )}{" "}
        {statement.label ? <span className="chip-version whitespace-nowrap">{statement.label}</span> : null}
      </p>
      {note}
      {statement.before !== undefined ? (
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-base" data-testid="statement-editions">
          <dt className="text-muted">{EARLIER}</dt>
          <dd className="text-body">{statement.before}</dd>
          <dt className="text-muted">{LATER}</dt>
          <dd className="font-medium text-navy">{statement.after}</dd>
        </dl>
      ) : null}
      {statement.note ? <NoteView note={statement.note} onOpen={onOpen} /> : null}
      {statement.heading ? (
        <Sources sources={statement.sources} live onOpen={onOpen} />
      ) : (
        <ClosedSources sources={statement.sources} records={statement.frozen} onOpen={onOpen} />
      )}
    </div>
  );
}

/** The approved note a sentence or a statement may not stand without: always in sight, with the places that prove it. */
function NoteView({ note, onOpen }: { note: FileNote; onOpen: (source: SourceRef) => void }) {
  return (
    <div className="space-y-1 rounded-md bg-warning/10 px-3 py-2 text-sm text-body" data-testid="file-note" data-code={note.code}>
      <p data-testid="file-note-text">{note.text}</p>
      <Sources sources={note.sources} live onOpen={onOpen} />
    </div>
  );
}

/** What one line of the overview rests on, closed: its originals, and under them the frozen records its official values come
 * from (Erhan, 2026-12-23: the version codes belong under «Belege»). The cards below show their originals open. */
function ClosedSources({
  sources,
  records,
  onOpen,
}: {
  sources: SourceRef[];
  records: FrozenRecord[];
  onOpen: (source: SourceRef) => void;
}) {
  if (!sources.length && !records.length) return null;
  return (
    <details data-testid="overview-sources">
      <summary className="cursor-pointer text-xs text-blue">{sources.length > 1 ? `Belege (${sources.length})` : "Beleg"}</summary>
      <div className="mt-2 space-y-2">
        <Sources sources={sources} live onOpen={onOpen} />
        <FrozenRecords records={records} />
      </div>
    </details>
  );
}

/** Up to this many sentences on a position of a pair stay open: nothing is won by closing so few. */
const SHORT_PART = 3;

/** `joint` holds the commentary cards of the part of both positions, which stands above the block of a position; it is empty
 * for that part itself and where the question is no pair. */
function Elements({
  elements,
  live,
  joint = [],
  onOpen,
}: {
  elements: (Element | AnyElement)[];
  live: boolean;
  joint?: CommentaryCard[];
  onOpen: (source: SourceRef) => void;
}) {
  const draw = (element: Element | AnyElement, i: number) => {
    switch (element.kind) {
      case "value":
        return <ValueView key={i} card={element} live={live} onOpen={onOpen} />;
      case "new":
        return <NewView key={i} card={element} onOpen={onOpen} />;
      case "text":
        return <TextView key={i} card={element} live={live} onOpen={onOpen} />;
      case "commentary":
        return (
          <CommentaryView
            key={i}
            card={element}
            live={live}
            above={live ? elements.slice(0, i).flatMap((e) => (e.kind === "commentary" ? [e.text] : [])) : []}
            joint={joint}
            onOpen={onOpen}
          />
        );
      case "notice":
        return <NoticeCard key={i} notice={element} onOpen={onOpen} />;
    }
  };
  // The sentences of a live answer's history stand together in one closed part, where the first of them stands. In a pair whose
  // common part above quotes the BAG, a position that quotes more than a few sentences closes its other roles the same way, each
  // under its own heading. What is no quote (a changed text, a notice) is never closed.
  const quoted = elements.flatMap((e, i) => (e.kind === "commentary" ? [{ role: e.role, i }] : []));
  const long = joint.length > 0 && quoted.length > SHORT_PART;
  const closes = (role: Role) => live && (role === "vorgeschichte" || long);
  return (
    <div className="space-y-3">
      {elements.map((element, i) => {
        if (element.kind !== "commentary" || !closes(element.role)) return draw(element, i);
        const same = quoted.filter((q) => q.role === element.role);
        return i !== same[0].i ? null : (
          <Closed key={i} role={element.role} count={same.length}>
            {same.map((q) => draw(elements[q.i], q.i))}
          </Closed>
        );
      })}
    </div>
  );
}

/** The sentences of one role of a block, closed: the line that opens them carries their heading, says how many they are and
 * that a reservation of the BAG can be among them. */
function Closed({ role, count, children }: { role: Role; count: number; children: ReactNode }) {
  return (
    <details
      className="group rounded-md border border-line px-4 py-3"
      data-testid={role === "vorgeschichte" ? "history" : "closed-role"}
      data-role={role}
    >
      <summary className="cursor-pointer text-sm font-semibold text-navy">
        {ROLE_HEADINGS[role]} ({count === 1 ? "1 Satz" : count + " Sätze"})
        <span className="mt-1 block text-xs font-normal text-body" data-testid="history-note">
          <span className="group-open:hidden">{HISTORY_CLOSED} </span>
          {HISTORY_NOTE}
        </span>
      </summary>
      <div className="mt-3 space-y-3">{children}</div>
    </details>
  );
}

/** The frozen records official values come from: per edition the version and the record hash. A live answer holds them under
 * «Belege» of the value, a stored one shows them beside it. */
function FrozenRecords({ records }: { records: FrozenRecord[] }) {
  if (!records.length) return null;
  return (
    <p className="flex flex-wrap items-center gap-2 text-xs text-muted" data-testid="frozen-records">
      {records.map((record) => (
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
  );
}

/** What the position is called. A designation that is a whole list of criteria only begins the heading; all of
 * it stands closed under it. */
function NameView({ name }: { name: PositionName }) {
  const long = name.text.length > LONG_NAME;
  const { mark, note } = useTerms();
  return (
    <>
      <h4 className="text-sm font-semibold text-navy" data-testid="position-name">
        {mark(long ? shortDesignation(name.text) : name.text)} <span className="font-mono font-normal">({name.position})</span>
      </h4>
      {note}
      {long ? (
        <details data-testid="whole-name">
          <summary className="cursor-pointer text-xs text-blue">{WHOLE_NAME}</summary>
          <p className="mt-2 text-sm text-body">{name.text}</p>
        </details>
      ) : null}
    </>
  );
}

/** `name` is what the position is called, in the overview. In a live answer the originals and the
 * chips of the frozen records stand closed. */
function ValueView({
  card,
  name,
  live,
  onOpen,
}: {
  card: ValueCard;
  name?: PositionName;
  live: boolean;
  onOpen: (source: SourceRef) => void;
}) {
  return (
    <article
      className="space-y-2 rounded-md border border-line px-4 py-3"
      data-testid="card"
      data-kind="value"
      data-position={card.position}
    >
      {name ? <NameView name={name} /> : null}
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
      {live ? null : <FrozenRecords records={card.frozen} />}
      {card.difference !== null ? (
        <p className="text-sm text-body" data-testid="value-difference">
          Differenz <span className="font-mono text-navy">{card.difference} {card.unit}</span>
          {card.difference_label ? <span className="chip-version ml-2">{card.difference_label}</span> : null}
        </p>
      ) : null}
      {live ? (
        <ClosedSources sources={[...card.sources, ...(name?.sources ?? [])]} records={card.frozen} onOpen={onOpen} />
      ) : (
        <Sources sources={card.sources} live={false} onOpen={onOpen} />
      )}
    </article>
  );
}

/** A position new in the later edition: its tax points there, with no earlier value beside them, and closed what else its
 * row holds. */
function NewView({ card, name, onOpen }: { card: NewCard; name?: PositionName; onOpen: (source: SourceRef) => void }) {
  return (
    <article
      className="space-y-2 rounded-md border border-line px-4 py-3"
      data-testid="card"
      data-kind="new"
      data-position={card.position}
    >
      {name ? <NameView name={name} /> : null}
      <p className="flex flex-wrap items-center gap-2 text-xs font-medium text-muted">
        Taxpunkte <span className="chip-version" data-testid="value-state">{card.state}</span>
      </p>
      <p className="text-base" data-testid="value-values">
        <span className="value-certified">{card.value} {card.unit}</span>
      </p>
      <p className="text-xs text-body" data-testid="value-editions">
        Fassung {longDate(card.to_edition)}
      </p>
      <ClosedSources sources={[...card.sources, ...(name?.sources ?? [])]} records={card.frozen} onOpen={onOpen} />
      {card.cells ? (
        <details data-testid="row-cells">
          <summary className="cursor-pointer text-xs text-blue">
            {ROW_CELLS} ({card.cells.length})
          </summary>
          <dl className="mt-2 divide-y divide-line text-sm">
            {card.cells.map((c) => (
              <div key={c.cell} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 py-1.5" data-testid="row-cell" data-cell={c.cell}>
                <dt className="min-w-0 basis-full break-words text-xs text-muted sm:basis-1/2">{c.column}</dt>
                <dd className="min-w-0 flex-1 whitespace-pre-wrap break-words text-navy">{c.text}</dd>
                <dd>
                  <SourceButton source={c.source} label={`${c.column}: ${sourceText(c.source)}`} onOpen={onOpen}>
                    {sourcePlace(c.source)}
                  </SourceButton>
                </dd>
              </div>
            ))}
          </dl>
        </details>
      ) : null}
    </article>
  );
}

/** A changed run of words: replaced, or only put in, or only taken out. */
const runText = ({ before, after }: { before: string; after: string }) =>
  before === "" ? `eingefügt: «${after}»` : after === "" ? `gestrichen: «${before}»` : `«${before}» → «${after}»`;

/** A cell's text as the workbook holds it, or the fixed sign for one that is empty there. */
const cellText = (text: string) => (text.trim() === "" ? EMPTY_CELL : text);

/** Two lists of position numbers as sets: what is new, unchanged and removed, never one number against another. */
function SetsView({ sets }: { sets: PositionSets }) {
  return (
    <div className="space-y-1" data-testid="text-sets">
      <p className="font-medium text-navy" data-testid="sets-heading">{sets.heading}</p>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        {(Object.keys(SET_LINES) as (keyof typeof SET_LINES)[]).map((k) => (
          <div key={k} className="contents" data-testid="set-line" data-set={k}>
            <dt className="text-muted">{SET_LINES[k]}</dt>
            <dd className={sets[k].length ? "font-mono text-navy" : "text-body"}>{sets[k].length ? sets[k].join(", ") : NO_NUMBER}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/** Both wordings side by side, each under its edition and its cell. */
function Wordings({ card, before, after, whole }: { card: TextCard | AnyText; before: string; after: string; whole: boolean }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <div className="space-y-1">
        <p className="text-xs text-muted" data-testid={whole ? "text-from-cell" : "item-from-cell"}>
          Fassung {longDate(card.change.from_edition)}, Zelle <span className="font-mono text-navy">{card.from_cell}</span>
        </p>
        <p className="whitespace-pre-wrap break-words text-sm text-navy" data-testid={whole ? "text-from" : "item-from"}>
          {before}
        </p>
      </div>
      <div className="space-y-1">
        <p className="text-xs text-muted" data-testid={whole ? "text-to-cell" : "item-to-cell"}>
          Fassung {longDate(card.change.to_edition)}, Zelle <span className="font-mono text-navy">{card.to_cell}</span>
        </p>
        <p className="whitespace-pre-wrap break-words text-sm text-navy" data-testid={whole ? "text-to" : "item-to"}>
          {after}
        </p>
      </div>
    </div>
  );
}

/** A changed text. Where one numbered item of the cell differs, that item stands open before and after and the whole texts
 * closed below it; two lists of position numbers show their sets first. */
function TextView({ card, live, onOpen }: { card: TextCard | AnyText; live: boolean; onOpen: (source: SourceRef) => void }) {
  const item = "item" in card ? card.item : undefined;
  const sets = "difference" in card ? card.difference.sets : undefined;
  const wordings = <Wordings card={card} before={cellText(card.from_text)} after={cellText(card.to_text)} whole />;
  const difference =
    "difference" in card ? (
      <div className="space-y-1 text-sm text-body" data-testid="text-difference" data-state={card.difference.state}>
        <p className="flex flex-wrap items-center gap-2 text-xs font-medium text-muted">
          {DIFFERENCE_HEADING} <span className="chip-version">{card.difference.label}</span>
        </p>
        {sets ? (
          <SetsView sets={sets} />
        ) : card.difference.runs.length ? (
          <ul className="space-y-0.5">
            {card.difference.runs.map((run, i) => (
              <li key={i} data-testid="text-run">
                {runText(run)}
              </li>
            ))}
          </ul>
        ) : (
          <p data-testid="text-difference-statement">{card.difference.text}</p>
        )}
      </div>
    ) : null;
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
      {sets ? difference : null}
      {item ? (
        <>
          <Wordings card={card} before={item.before} after={item.after} whole={false} />
          <details data-testid="whole-texts">
            <summary className="cursor-pointer text-xs text-blue">{WHOLE_TEXTS}</summary>
            <div className="mt-2">{wordings}</div>
          </details>
        </>
      ) : (
        wordings
      )}
      <p className="text-xs text-muted" data-testid="text-label">
        {card.label}
      </p>
      {sets ? null : difference}
      <Sources sources={card.sources} live={live} onOpen={onOpen} />
    </article>
  );
}

/** The first words of a sentence that stands whole further up. */
const begins = (text: string) => "«" + text.split(" ").slice(0, 8).join(" ") + " …»";
const pointsAbove = (text: string) => "Dieser Satz steht weiter oben als eigener Beleg: " + begins(text);
/** The line that points to the part of both positions, and says so where its sentence stands in the closed history. */
const pointsToJoint = (card: CommentaryCard) =>
  "Dieser Satz steht weiter oben unter «Beide Positionen»" +
  (card.role === "vorgeschichte" ? ", in der eingeklappten Vorgeschichte" : "") +
  ": " +
  begins(card.text);
/** Two cards quote one sentence: the same words from the same place of the commentary. */
const sameSentence = (a: CommentaryCard | AnyCommentary, b: CommentaryCard) =>
  a.text === b.text &&
  a.segments.length === b.segments.length &&
  a.segments.every((s, i) => s.passage_id === b.segments[i].passage_id && s.start === b.segments[i].start && s.end === b.segments[i].end);

/** The position's row of the commentary's table in the three columns of the original, under the line that introduces it. */
function TableView({ table, intro }: { table: TableRow; intro: string }) {
  return (
    <>
      <span className="block">{intro}</span>
      <table className="mt-2 w-full text-left" data-testid="commentary-table">
        <thead>
          <tr className="text-xs text-muted">
            {table.head.map((h) => (
              <th key={h} className="py-1 pr-3 align-bottom font-medium">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.left_out ? (
            <tr className="border-t border-line">
              <td colSpan={table.head.length} className="py-1">…</td>
            </tr>
          ) : null}
          <tr className="border-t border-line align-top">
            {table.row.map((cell, i) => (
              <td key={i} className={i ? "whitespace-nowrap py-1 pr-3" : "break-words py-1 pr-3"}>{cell}</td>
            ))}
          </tr>
        </tbody>
      </table>
    </>
  );
}

/** `above` holds the sentences of the commentary cards before this one in its block, as the server gave them,
 * `joint` the cards of the part of both positions. A sentence approved only with an official text or a note shows it
 * directly below, in this element and in sight. */
function CommentaryView({
  card,
  live,
  above,
  joint,
  onOpen,
}: {
  card: CommentaryCard | AnyCommentary;
  live: boolean;
  above: string[];
  joint: CommentaryCard[];
  onOpen: (source: SourceRef) => void;
}) {
  const listText = "list_text" in card ? card.list_text : undefined;
  const note = "note" in card ? card.note : undefined;
  const table = "table" in card ? card.table : undefined;
  const shown = listText || note ? undefined : joint.find((j) => sameSentence(card, j));
  const about = "about" in card ? card.about : undefined;
  // why the sentence belongs to the position, and what the search found: closed in a live answer
  const proof = (
    <>
      {card.bridges.map((bridge, i) => (
        <BridgeView key={i} bridge={bridge} above={above} joint={joint} live={live} onOpen={onOpen} />
      ))}
      {live ? null : <Sources sources={card.sources} live={false} onOpen={onOpen} />}
      <p className="text-xs text-muted" data-testid="commentary-found">
        {live ? FOUND_LABEL : STORED_FOUND_LABEL}: {card.found}
      </p>
    </>
  );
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
      {about ? (
        <p className="text-xs text-body" data-testid="commentary-about">
          {about}
        </p>
      ) : null}
      {shown ? (
        <p className="text-sm text-body" data-testid="commentary-line">
          {pointsToJoint(shown)}
        </p>
      ) : (
        <blockquote
          className="whitespace-pre-line rounded-md border-l-4 border-sky bg-bg px-3 py-2 text-sm text-body"
          data-testid="commentary-text"
        >
          {table ? <TableView table={table} intro={card.text.split("\n")[0]} /> : card.text}
        </blockquote>
      )}
      {live && !shown && isList(card.text) ? (
        <p className="text-xs text-muted" data-testid="list-note">
          {LIST_NOTE}
        </p>
      ) : null}
      {live ? <Sources sources={card.sources} behind={footnoteWords(card.segments)} live onOpen={onOpen} /> : null}
      {listText ? (
        <div className="space-y-1" data-testid="list-text">
          <p className="text-sm text-body" data-testid="list-text-lead">{listText.lead}</p>
          <p className="whitespace-pre-wrap break-words rounded-md border-l-4 border-line bg-bg px-3 py-2 text-sm text-navy" data-testid="list-text-text">
            {listText.text}
          </p>
          <Sources sources={[listText.source]} live onOpen={onOpen} />
        </div>
      ) : null}
      {note ? <NoteView note={note} onOpen={onOpen} /> : null}
      {live ? (
        <details data-testid="proof">
          <summary className="cursor-pointer text-xs text-muted">{PROOF_HEADING}</summary>
          <div className="mt-2 space-y-2">{proof}</div>
        </details>
      ) : (
        proof
      )}
    </article>
  );
}

/** What links the sentence to its position. Its text stands whole, unless the part of both positions shows
 * exactly this text, or a commentary card above it in the same block does: then a line points there. The first
 * goes before the second, because such a card above holds only a line itself. Label and sources stay. */
function BridgeView({
  bridge,
  above,
  joint,
  live,
  onOpen,
}: {
  bridge: Bridge;
  above: string[];
  joint: CommentaryCard[];
  live: boolean;
  onOpen: (source: SourceRef) => void;
}) {
  const { text } = bridge;
  const shown = joint.find((j) => j.text === text);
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
      {text !== null ? (
        <p className="whitespace-pre-line text-body" data-testid="bridge-text">
          {shown ? pointsToJoint(shown) : above.includes(text) ? pointsAbove(text) : text}
        </p>
      ) : null}
      {bridge.sources.length ? <Sources sources={bridge.sources} live={live} onOpen={onOpen} /> : null}
    </div>
  );
}

function NoticeCard({ notice, onOpen }: { notice: Notice | AnyNotice; onOpen: (source: SourceRef) => void }) {
  const heading = "heading" in notice ? notice.heading : undefined;
  const sources = "sources" in notice ? notice.sources : undefined;
  return (
    <article
      className="space-y-1 rounded-md bg-warning/10 px-4 py-3 text-sm"
      data-testid="card"
      data-kind="notice"
      data-code={notice.code}
      data-position={notice.position ?? undefined}
    >
      {heading ? (
        <h4 className="text-sm font-semibold text-navy" data-testid="notice-heading">
          {heading}
        </h4>
      ) : null}
      <p className={heading ? "text-body" : "font-medium text-body"} data-testid="notice-text">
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
      {sources ? <Sources sources={sources} live onOpen={onOpen} /> : null}
    </article>
  );
}

/** The state of the approval sheet for a block: its fixed text, the sentences on the sheet and every other
 * count that is not zero, each with its fixed label (lib/evidence.ts CHECK_COUNTS, shared with the
 * server), and with the counts the line that this does not say whether the answer is complete. */
function CheckView({ check }: { check: Check }) {
  const { mark, note } = useTerms();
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
      <p className="text-xs font-medium text-muted">{mark(CHECK_HEADING)}</p>
      {note}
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

/** What a link says of its original: the document, its edition and the place, and behind it that a footnote is quoted. */
const sourceText = (source: SourceRef, behind?: string | null) =>
  `${source.label}, ${longDate(source.edition)}, ${sourcePlace(source)}` + (behind ? `, ${behind}` : "");

/** The first words of each link's marked place, verbatim, where two links side by side say the same: as many
 * as tell all of these apart. Null where a link stands alone with its text. */
export function tellingWords(sources: SourceRef[], behind: (string | null)[] = []): (string | null)[] {
  const place = (source: SourceRef) => source.find.join(" ").split(/\s+/);
  const says = sources.map((source, i) => sourceText(source, behind[i]));
  return sources.map((source, i) => {
    const same = sources.filter((_, j) => says[j] === says[i]).map(place);
    if (same.length === 1) return null;
    const longest = Math.max(...same.map((words) => words.length));
    let n = 1;
    while (n < longest && new Set(same.map((words) => words.slice(0, n).join(" "))).size < same.length) n += 1;
    const own = place(source);
    return "«" + own.slice(0, n).join(" ") + (own.length > n ? " …" : "") + "»";
  });
}

/** A link to one original at its place. `label` says it whole where the text shows only the place. */
function SourceButton({
  source,
  label,
  onOpen,
  children,
}: {
  source: SourceRef;
  label?: string;
  onOpen: (source: SourceRef) => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={() => onOpen(source)}
      aria-label={label}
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
      {children}
    </button>
  );
}

/** The links to the originals, side by side; `live` is false in a stored answer, which keeps that day's links. `behind`: what
 * stands behind the page of each, where a quote's footnote is one of them. */
export function Sources({
  sources,
  behind = [],
  live,
  onOpen,
}: {
  sources: SourceRef[];
  behind?: (string | null)[];
  live: boolean;
  onOpen: (source: SourceRef) => void;
}) {
  if (!sources.length) return null;
  const words = live ? tellingWords(sources, behind) : [];
  return (
    <p className="flex flex-wrap gap-2" data-testid="sources">
      {sources.map((source, i) => (
        <SourceButton key={i} source={source} onOpen={onOpen}>
          {sourceText(source, behind[i])}
          {words[i] ? ": " + words[i] : null}
        </SourceButton>
      ))}
    </p>
  );
}

function Details({ answer }: { answer: AnyAnswer }) {
  const elements: (Element | AnyElement)[] = [
    ...(answer.positions as { elements: (Element | AnyElement)[] }[]).flatMap((b) => b.elements),
    ...(answer.pair?.elements ?? []),
  ];
  const statements = "overview" in answer ? (answer.overview?.statements ?? []) : [];
  const forms = statements.flatMap((s) => (s.form_approval ? [s.form_approval] : []));
  const approvals = [...elements.flatMap((e) => (e.kind === "commentary" ? [e.approval] : [])), ...new Set(forms)];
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
