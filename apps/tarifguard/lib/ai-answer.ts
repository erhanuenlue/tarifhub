import type { CommentaryCard, Element, EvidenceAnswer, FrozenRecord, NewCard, Notice, SourceRef, Statement, ValueCard } from "@/lib/evidence";

/** The excerpt may omit whole list points. The original segments and links still cover the full approved text. */
export type QuotationCard = CommentaryCard & { partialList?: true };

/** What the stage «Antwort» takes from the answer that code built. */
export interface AnswerExcerpt {
  /** The statement on what joins two positions, else the first that says a change, verbatim. */
  headline: Statement | null;
  total: Statement | null;
  /** The value cards in the order asked. */
  values: (ValueCard | NewCard)[];
  /** Records of official values that the shown statements name and no shown card holds. */
  frozen: FrozenRecord[];
  /** Why it changed, in the approved sentences of the commentary: what explains the change, then what the headline rests on.
   * Empty where the headline itself rests on an explanation, or none is approved. */
  sentences: QuotationCard[];
  /** Without such sentences, where the first approved one the headline rests on stands: the page is cut to it. */
  proof: SourceRef | null;
  /** The answer's notices, each once, in its own words. */
  notices: string[];
  /** Whether every approval is there: nothing undecided, void, stale or missing in any part of the answer. */
  approved: boolean;
  /** Whether code built nothing at all: no value and no statement, only why. */
  empty: boolean;
}

/** A role without a sentence although the sheet is decided is no missing approval: there was none to give. */
const DECIDED = ["complete", "nothing_found"];

/** The places in the commentary where an approved sentence stands: two where it runs over a page. */
export const commentaryPlaces = (sources: SourceRef[]) => sources.filter((s) => s.kind === "commentary_pdf" && s.mode === "text" && s.page !== null);

/** Only a direct number (a) or a name in the sentence (c) identifies points about this position.
 * Other bridges point outside the sentence. The introduction never counts as a match. */
function namedList(card: CommentaryCard, position: string): QuotationCard | null {
  const [intro, ...points] = card.text.split(" • ");
  if (!points.length) return null;
  const names = card.bridges
    .filter((b) => b.position === position)
    .map((b) => b.kind === "a" ? position : b.kind === "c" ? b.text?.trim() : null);
  const selected = points.filter((point) => names.some((name) => name && point.includes(name)));
  if (!selected.length) return null;
  if (selected.length === points.length) return card;
  return { ...card, text: [intro, ...selected].join(" • "), partialList: true };
}

/** Keep every reason, with lists that name the position first. Both groups retain the whole answer's order.
 * Descriptions stand in only when there is no reason. History stays in the whole answer. */
function explains(own: CommentaryCard[], position: string): QuotationCard[] {
  const leading: QuotationCard[] = [];
  const other: CommentaryCard[] = [];
  for (const card of own) {
    if (card.role !== "grund") continue;
    const list = namedList(card, position);
    if (list) leading.push(list);
    else other.push(card);
  }
  return leading.length || other.length ? [...leading, ...other] : own.filter((c) => c.role === "beschreibung");
}

/** Two approvals can name the same sentence. Repeated wording elsewhere in the commentary has its own link. */
function sentenceKey(card: CommentaryCard): string {
  return JSON.stringify([card.role, card.text, card.segments.map((s) => [s.document_sha256, s.passage_id, s.start, s.end])]);
}

/** The sentences on the why, then those the headline rests on: a date of entry into force explains nothing, so it never stands alone
 * where an explanation is approved. What is said of both positions of a pair in the same role at the same place stands once. */
function sentencesOf(answer: EvidenceAnswer, asked: string[], headline: Statement | null): QuotationCard[] {
  const cards = (blocks: { elements: Element[] }[]) => blocks.flatMap((b) => b.elements.filter((e): e is CommentaryCard => e.kind === "commentary"));
  const ground = cards([...answer.positions, ...(answer.pair ? [answer.pair] : [])]).filter((c) => headline?.approvals.includes(c.approval));
  if (ground.some((c) => ["grund", "beschreibung", "zusammenhang"].includes(c.role))) return [];
  const own = asked.map((position) => cards(answer.positions.filter((b) => b.position === position)));
  const why = own.flatMap((cards, i) => explains(cards, asked[i]));
  if (!why.length) return [];
  const evidence = new Set(ground.filter((c) => c.role !== "vorgeschichte").map(sentenceKey));
  const said = new Map<string, QuotationCard>();
  for (const card of [...why, ...own.flat().filter((c) => evidence.has(sentenceKey(c)))]) {
    const same = sentenceKey(card);
    said.set(same, { ...card, positions: [...(said.get(same)?.positions ?? []), ...card.positions] });
  }
  return [...said.values()];
}

export function excerptOf(answer: EvidenceAnswer, asked: string[]): AnswerExcerpt {
  const statements = answer.overview?.statements ?? [];
  const blocks = [...answer.positions, ...(answer.pair ? [answer.pair] : [])];
  const headline = statements.find((s) => s.form === "offset") ?? statements.find((s) => s.form !== "value_unchanged") ?? statements[0] ?? null;
  const total = statements.find((s) => s.form === "total") ?? null;
  const values = asked.flatMap((position) =>
    answer.positions.filter((b) => b.position === position).flatMap((b) => b.elements.filter((e): e is ValueCard | NewCard => e.kind === "value" || e.kind === "new")),
  );
  const notices = [...answer.notices, ...blocks.flatMap((b) => b.elements.filter((e): e is Notice => e.kind === "notice"))];
  const known = new Set<string>(["described_only", "not_named", "amendment_prints_old", "workbook_only"]);
  const missing = notices.some((n) => !known.has(n.code) && !(n.check !== null && DECIDED.includes(n.check)));
  const sheets = blocks.every((b) => b.check !== null && b.check.state !== "not_checked" && !b.check.counts?.undecided && !b.check.counts?.void);
  const frozen = [headline, total].flatMap((s) => s?.frozen ?? []);
  const sentences = sentencesOf(answer, asked, headline);
  return {
    headline,
    total: total === headline ? null : total,
    values,
    frozen: frozen.filter((f, i) => frozen.findIndex((g) => g.record_hash === f.record_hash) === i),
    sentences,
    proof: headline?.approvals.length && !sentences.length ? (commentaryPlaces(headline.sources)[0] ?? null) : null,
    notices: Array.from(new Set(notices.map((n) => n.text))),
    approved: statements.length > 0 && sheets && !missing,
    empty: !statements.length && !values.length,
  };
}
