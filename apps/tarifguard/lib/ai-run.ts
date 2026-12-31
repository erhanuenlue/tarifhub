import {
  type AgentClaim,
  type AgentPassage,
  type AgentRunResponse,
  type Anchor,
  hasPlace,
  longDate,
  type PassageHow,
  withoutPlace,
} from "@/lib/analyst";
import type { EvidenceAnswer } from "@/lib/evidence";
import type { ProgressStep } from "@/lib/run-progress";

/**
 * One agent run as the page «Frage» shows it, whether it is still running (from the server's steps, lib/run-progress.ts),
 * finished now, or stored. This module computes nothing about a tariff and adds nothing to a run: it sorts the passages in
 * the order of the document, counts, and joins what the response says. A run that still goes on has no statement here, no
 * citation and no sign which one is withheld (`claims` is null), because no step of the server says so.
 */
export type RunOrigin = "LIVE" | "GESPEICHERT" | "MOCK";

export interface ReadPassage {
  passage_id: string;
  edition: string;
  page: number;
  section: string | null;
  document_sha256: string | null;
  how: PassageHow;
  text: string;
}

export interface ModelSearch {
  /** The model's own words; null where it sent none the search could read. */
  query: string | null;
}

/** A search by code for a position that no start passage names, and the passages it added. */
export interface CodeSearch {
  position: string;
  passages: string[];
}

/** One statement after the gate: a released one with its words and sources, a withheld one with its reason alone. `links` are
 * the service's own lines about the cited section, whether it names the asked position, never about the statement. */
export type Statement =
  | { number: number; released: true; text: string; sources: ReadPassage[]; amendment: Anchor | null; links: string[] }
  | { number: number; released: false; reason: string };

export type StepId = "suche" | "agent" | "entwurf" | "pruefung";

export interface RunView {
  /** The step the server is in; null once the run is over. */
  running: StepId | null;
  /** Why the first step has not begun its search. */
  held: "waiting" | "loading" | null;
  start: ReadPassage[] | null;
  code: CodeSearch[];
  /** The searches of the model, and the passages they brought, of the last attempt alone. */
  searches: ModelSearch[];
  found: ReadPassage[];
  /** Whether the call that runs offers the search; null between two calls and after the run. */
  maySearch: boolean | null;
  /** Whether the model could have searched at all: false where code used both searches. */
  couldSearch: boolean;
  attempts: number;
  /** Whether the model chose between searching and writing: a run can end before it was asked, or before it said anything. */
  chose: "chose" | "unknown" | "not asked";
  /** How many statements the model wrote; null while it has not, or where there is no draft. */
  written: number | null;
  /** After the gate: every statement in the model's order. Null before that, and without a draft. */
  statements: Statement[] | null;
  replies: number;
  checkModels: number | null;
  /** From the first call to the last search of this attempt, by the server's clock. */
  agentMs: number | null;
  failed: boolean;
}

const EMPTY: RunView = {
  running: "suche", held: null, start: null, code: [], searches: [], found: [], maySearch: null, couldSearch: true, attempts: 1, chose: "not asked",
  written: null, statements: null, replies: 0, checkModels: null, agentMs: null, failed: false,
};

/** Where a passage stands in the document: its page, its section, and the footnotes of a section behind its text. */
function place(id: string): (number | string)[] {
  const [, edition, page, section, foot, n] = /(\d{4}-\d{2}-\d{2})\/p(\d+)\/s([\d.]+)\/(fn)?(\d+)$/.exec(id) ?? [];
  if (!edition) return [id];
  const parts = section.split(".").map(Number);
  return [edition, Number(page), parts[0] ?? 0, parts[1] ?? 0, parts[2] ?? 0, foot ? 1 : 0, Number(n)];
}

export function inDocumentOrder<P extends { passage_id: string }>(passages: P[]): P[] {
  return [...passages].sort((a, b) => {
    const [x, y] = [place(a.passage_id), place(b.passage_id)];
    for (let i = 0; i < Math.max(x.length, y.length); i++) {
      if (x[i] === y[i]) continue;
      if (x[i] === undefined || y[i] === undefined) return x[i] === undefined ? -1 : 1;
      return x[i] < y[i] ? -1 : 1;
    }
    return 0;
  });
}

const read = (p: Omit<AgentPassage, "section_title" | "rank"> | ReadPassage): ReadPassage => ({
  passage_id: p.passage_id, edition: p.edition, page: p.page, section: p.section, document_sha256: p.document_sha256, how: p.how, text: p.text,
});

/** A run that still goes on, from the server's steps alone. */
export function runFromSteps(steps: ProgressStep[]): RunView {
  const view: RunView = { ...EMPTY, code: [], searches: [], found: [] };
  let called: number | null = null;
  for (const s of steps) {
    switch (s.step) {
      case "waiting":
      case "loading":
        view.held = s.step;
        break;
      case "code_search":
        view.code = [...view.code, { position: s.position, passages: s.passages }];
        view.held = null;
        break;
      case "start":
        view.start = inDocumentOrder(s.passages.map(read));
        view.held = null;
        view.running = "agent";
        break;
      case "call":
        called ??= s.at_ms;
        view.maySearch = s.may_search;
        if (view.chose === "not asked") view.chose = "unknown";
        if (!s.may_search && !view.searches.length) view.couldSearch = false;
        view.running = s.may_search ? "agent" : "entwurf";
        break;
      case "search":
        view.searches = [...view.searches, { query: s.query }];
        view.chose = "chose";
        view.found = inDocumentOrder([...view.found, ...s.passages.map(read)]);
        view.maySearch = null;
        view.agentMs = called === null ? null : s.at_ms - called;
        break;
      case "again": // only the last attempt's searches belong to the answer
        view.attempts += 1;
        view.searches = [];
        view.found = [];
        view.maySearch = null;
        view.agentMs = null;
        view.chose = "not asked";
        called = null;
        view.running = "agent";
        break;
      case "written":
        view.written = s.statements;
        view.chose = "chose";
        view.maySearch = null;
        view.running = "pruefung";
        break;
      case "checking":
        view.checkModels = s.models;
        break;
      case "reply":
        view.replies += 1;
        break;
      case "done":
        break; // the response says the rest
      case "failed":
        view.failed = true;
        view.maySearch = null;
        break;
    }
  }
  return view;
}

/** A run that is over, now or on 20 December, from its response alone. */
export function runFromResponse(run: AgentRunResponse): RunView {
  const attempts = run.evidence?.searches?.attempts ?? Math.max(1, run.attempts?.length ?? 1);
  const own = run.searches.filter((s) => s.attempt === undefined || s.attempt === attempts);
  const rounds = run.evidence?.agent_search_rounds ?? 2;
  return {
    ...EMPTY,
    running: null,
    start: inDocumentOrder(run.passages.filter((p) => p.how !== "search").map(read)),
    code: (run.evidence?.follow_ups ?? []).map((f) => ({ position: f.position, passages: f.added })),
    searches: own.map((s) => ({ query: typeof s.arguments?.query === "string" ? s.arguments.query : null })),
    found: inDocumentOrder(run.passages.filter((p) => p.how === "search").map(read)),
    couldSearch: rounds > 0,
    attempts,
    chose: run.answer || own.length ? "chose" : run.calls.length ? "unknown" : "not asked",
    written: run.answer ? run.verification.statements : null,
    statements: run.answer ? statementsOf(run) : null,
    checkModels: null,
    failed: !run.answer,
  };
}

/** Every statement in the model's order. A released one that reaches the console without a place to open is withheld here too
 * (#194), and a number the response says nothing about is one. */
function statementsOf(run: AgentRunResponse): Statement[] {
  const byId = new Map(run.passages.map((p) => [p.passage_id, p]));
  const claims = new Map((run.answer?.claims ?? []).map((c) => [c.index, c]));
  const links = new Map((run.position_links ?? []).map((l) => [l.index, l.lines.map((line) => line.text)]));
  const reasons = new Map(run.verification.not_released.filter((n) => n.where === "claims").map((n) => [n.index, n.reason]));
  return Array.from({ length: run.verification.statements }, (_, index): Statement => {
    const claim: AgentClaim | undefined = claims.get(index);
    if (claim && !hasPlace(claim, byId)) return { number: index + 1, released: false, reason: withoutPlace(claim).reason };
    if (!claim) return { number: index + 1, released: false, reason: reasons.get(index) ?? "Die Prüfung lieferte kein verwertbares Ergebnis" };
    return {
      number: index + 1,
      released: true,
      text: claim.text,
      sources: claim.citations.flatMap((id) => byId.get(id) ?? []).map(read),
      amendment: claim.anchors.find((a) => a.document_sha256 && a.page) ?? null,
      links: links.get(index) ?? [],
    };
  });
}

/** The passages on the picture: the start passages, then what the model's searches found. */
export const passagesOf = (view: Pick<RunView, "start" | "found">): ReadPassage[] => [...(view.start ?? []), ...view.found];

export interface Line {
  passage: string;
  statement: number;
}

/** One line per citation of a released statement, and no other. */
export function linesOf(view: Pick<RunView, "start" | "found" | "statements">): Line[] {
  const cited = (view.statements ?? []).flatMap((s) => (s.released ? s.sources.map((p) => ({ passage: p.passage_id, statement: s.number })) : []));
  const order = new Map(passagesOf(view).map((p, i) => [p.passage_id, i]));
  return cited.sort((a, b) => (order.get(a.passage) ?? 0) - (order.get(b.passage) ?? 0) || a.statement - b.statement);
}

/** The statement the check opens on: the first released one that names every asked position, else the first released, else the
 * first withheld. */
export function firstStatement(statements: Statement[], positions: string[]): number | null {
  const released = statements.filter((s) => s.released);
  const naming = released.find((s) => s.released && positions.every((p) => names(s.text, p)));
  return (naming ?? released[0] ?? statements[0])?.number ?? null;
}

/** A position number that stands in a text by itself, not inside a longer number. */
export function names(text: string, position: string): boolean {
  return new RegExp("(?<![\\d.])" + position.replace(".", "\\.") + "(?!\\d|\\.\\d)").test(text);
}

/** The edition's date as the commentary writes it stands in the text. */
export function namesDate(text: string, edition: string): boolean {
  return text.replace(/\s+/g, " ").includes(longDate(edition));
}

/** Whether a passage's own text, not its heading, names an asked position or the date. */
export const namesQuestion = (p: ReadPassage, positions: string[]) => positions.some((c) => names(p.text, c)) || namesDate(p.text, p.edition);

/** Why the model has a passage: by how it came first, then by what stands in its own text. */
export function whyRead(p: ReadPassage, positions: string[], code: CodeSearch[]): string {
  if (p.how === "validity" && namesDate(p.text, p.edition)) return "nennt das Datum";
  if (p.how === "continuation") return "Fortsetzung der Seite davor";
  if (p.how === "search") return "gefunden mit den Suchwörtern des Modells";
  if (p.how === "followup") {
    const by = code.filter((c) => c.passages.includes(p.passage_id)).map((c) => c.position);
    if (by.length) return "nachgesucht für " + by.join(" und ");
  }
  const named = positions.filter((c) => names(p.text, c));
  if (named.length > 1 && named.length === positions.length) return "nennt beide Positionen";
  if (named.length) return "nennt " + named.join(" und ");
  return p.how === "initial" ? "ähnlich wie die Frage" : "gehört zur Änderung";
}

/** How many released statements cite a passage the model's own search brought. */
export function shownWithFound(view: RunView): { shown: number; withFound: number } {
  const found = new Set(view.found.map((p) => p.passage_id));
  const shown = (view.statements ?? []).filter((s) => s.released);
  return { shown: shown.length, withFound: shown.filter((s) => s.released && s.sources.some((p) => found.has(p.passage_id))).length };
}

/** What the run cost, the check models included, as the response counts it. */
export function costOf(run: AgentRunResponse): number {
  const { source_check: first, second_check: second, position_check: third } = run.verification;
  return run.cost_usd + (first?.cost_usd ?? 0) + (second?.cost_usd ?? 0) + (third?.cost_usd ?? 0);
}

export const originOf = (run: Pick<AgentRunResponse, "mock" | "replay">): RunOrigin => (run.mock ? "MOCK" : run.replay ? "GESPEICHERT" : "LIVE");

/** The commentary tells one decision of the EDI in two sections: the later one points back with «siehe Abschnitt 2.4». */
const DECISION = "hat das EDI entschieden";
const REFERENCE = /siehe Abschnitt (\d+(?:\.\d+)*)/;
type Told = { id: string; text: string };
const pointsTo = (a: Told, b: Told) => {
  const section = REFERENCE.exec(a.text)?.[1];
  return section !== undefined && b.id.includes(`/s${section}/`) && a.text.includes(DECISION) && b.text.includes(DECISION);
};

/**
 * What a draft leaves open: the approved reasons that no shown statement can rest on. A reason counts as named as soon as a
 * statement cites one of its passages, or the other passage that tells the same decision. A sentence that code confirmed at the
 * amendment has a fixed form, the change alone, so it names no reason. What is left is a lower bound: a statement can cite the
 * passage and still not name the reason. So nothing here ever says that a draft holds everything. A reason that explains both
 * positions counts once.
 */
export function reasonGap(answer: EvidenceAnswer, statements: Statement[]): { open: number; all: number } {
  const cited: Told[] = statements.flatMap((s) => (s.released && !s.amendment ? s.sources.map((p) => ({ id: p.passage_id, text: p.text })) : []));
  const reasons = new Map<string, boolean>(); // the place of its words: is it named
  for (const card of answer.positions.flatMap((block) => block.elements)) {
    if (card.kind !== "commentary" || card.role !== "grund") continue;
    const told = card.segments.map((s) => ({ id: s.passage_id, text: card.text }));
    const named = told.some((t) => cited.some((c) => c.id === t.id || pointsTo(t, c) || pointsTo(c, t)));
    reasons.set(JSON.stringify(card.segments.map((s) => [s.passage_id, s.start, s.end])), named);
  }
  return { open: [...reasons.values()].filter((named) => !named).length, all: reasons.size };
}
