import type { EvidenceAnswer, FrozenRecord, NewCard, Notice, SourceRef, Statement, ValueCard } from "@/lib/evidence";

/** What the stage «Antwort» takes from the answer that code built. It adds nothing: every text is the answer's own. */
export interface AnswerExcerpt {
  /** The statement on what joins two positions, else the first that says a change, verbatim. */
  headline: Statement | null;
  total: Statement | null;
  /** The value cards in the order asked. */
  values: (ValueCard | NewCard)[];
  /** Records of official values that the shown statements name and no shown card holds. */
  frozen: FrozenRecord[];
  /** Where the first approved sentence the headline rests on stands in the commentary. */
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
  return {
    headline,
    total: total === headline ? null : total,
    values,
    frozen: frozen.filter((f, i) => frozen.findIndex((g) => g.record_hash === f.record_hash) === i),
    proof: headline?.approvals.length ? (headline.sources.find((s) => s.kind === "commentary_pdf" && s.mode === "text" && s.page !== null) ?? null) : null,
    notices: Array.from(new Set(notices.map((n) => n.text))),
    approved: statements.length > 0 && sheets && !missing,
    empty: !statements.length && !values.length,
  };
}
