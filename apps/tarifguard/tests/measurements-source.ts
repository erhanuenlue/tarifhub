import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";

import type { Measurements } from "../lib/measurements";

/**
 * The numbers of the view «Messung» (lib/measurements.json), each read from the row of the committed evidence it stands in and from
 * nowhere else. `tests/unit/measurements.test.ts` fails when the committed JSON differs from what this reads, and writes it afresh with
 * WRITE_MEASUREMENTS=1. A row that is gone, stands twice or says something else throws: a changed file never yields a silent zero.
 */
const ROOT = path.resolve(__dirname, "../../..");
const E = "docs/evidence/";
const SEARCH = E + "2026-12-25-search-questions/results.json";
const SEARCH_PAGE = E + "2026-12-25-search-questions/README.md";
const PHASE3 = E + "2026-11-21-phase3-E-comparison.md";
const WAYS = E + "2026-12-21-search-ways/README.md";
const PAIR_B = E + "2026-12-18-pair-b.md";
const Z4 = E + "2026-12-11-z4-primary-run.md";
const RATINGS_2 = E + "2026-12-26-second-rating/summen.json";
const CAUSAL = E + "2026-12-25-causal-judges.md";
const REMEASURED = E + "2026-12-28-judge-remeasure/results.json";
const MORE = E + "2026-12-29-judge-more-answers/results.json";
const ROUNDS = [1, 2, 3].map((n) => `${E}2026-12-26-product-answers/round-${n}/export.json`);
const TRAINING = E + "2026-12-23-z3-dataset-v2.md";
/** Still edited by others: their row is matched, their hash is not pinned. */
const RATINGS = E + "human-ratings.md";
const CHAPTER = "docs/architecture/10-quality-and-evaluation.md";
const CLOSED = [SEARCH, SEARCH_PAGE, PHASE3, WAYS, PAIR_B, Z4, RATINGS_2, CAUSAL, REMEASURED, MORE, ...ROUNDS, TRAINING];

type Read = (file: string) => string;
const disk: Read = (file) => readFileSync(path.join(ROOT, file), "utf8");

/** The one place of a text that fits the pattern. */
function only(text: string, pattern: RegExp, what: string): RegExpMatchArray {
  const all = Array.from(text.matchAll(new RegExp(pattern.source, pattern.flags.replace("g", "") + "g")));
  if (all.length !== 1) throw new Error(`${what}: found ${all.length} times`);
  return all[0];
}
/** The numbers in the groups of the one place. */
const numbers = (text: string, pattern: RegExp, what: string): number[] => only(text, pattern, what).slice(1).map(Number);
const three = (all: number[]) => all as [number, number, number];

/** The cells of the one table row that begins with these cells. */
function row(text: string, first: string, what = first): string[] {
  const rows = text.split("\n").filter((l) => l.startsWith("| " + first + " |"));
  if (rows.length !== 1) throw new Error(`${what}: ${rows.length} rows`);
  return rows[0].slice(1, -1).split("|").map((c) => c.trim());
}
const between = (text: string, from: string, to: string): string => {
  const start = text.indexOf(from);
  const end = text.indexOf(to, start + from.length);
  if (start < 0 || end < 0) throw new Error(`${from}: section not found`);
  return text.slice(start, end);
};

function search(read: Read): Measurements["search"] {
  const all = JSON.parse(read(SEARCH)).product_cut.parts.all as { questions: number; complete5: Record<string, number> };
  const found = { of: all.questions, words: all.complete5.K, ours: all.complete5.H, reranked: all.complete5.R };
  // the page's own sentence says the same four numbers
  const [ours, of, words, reranked] = numbers(read(SEARCH_PAGE), /bei (\d+) von (\d+) Fragen alle Sätze.*? Stichwortsuche schaffte (\d+), die heutige Suche mit nachgeschaltetem Reranker (\d+)\./, "search");
  if (JSON.stringify(found) !== JSON.stringify({ of, words, ours, reranked })) throw new Error("search: page and results differ");
  return found;
}

function agent(read: Read): Measurements["agent"] {
  const text = read(PHASE3);
  const evidence = only(text, /\| Gold evidence items in context \((\d+) cases, of (\d+)\) \| (\d+) \| (\d+) \| (\d+) \|/, "evidence");
  const solved = only(text, /\| Overall verdict yes \/ partly \/ no \(of (\d+) cases\) \| (\d+)\/\d+\/\d+ \| (\d+)\/\d+\/\d+ \| (\d+)\/\d+\/\d+ \|/, "solved");
  only(text, /\| E2 to E6 \| A fixed5 \| B fixed10 \| C agent \|/, "the columns");
  const large = only(between(read(CHAPTER), "\n## Phase 4 extension\n", "\n## "), /\| Cases solved \| (\d+) of (\d+) \| (\d+) of \2 \| (\d+) of \2 \|/, "phase 4");
  const [same, of] = numbers(read(WAYS), /und (\d+) von (\d+) Agent-Antworten stimmen damit überein/, "search ways");
  return {
    small: {
      evidenceCases: Number(evidence[1]), evidenceOf: Number(evidence[2]), evidence: three(evidence.slice(3).map(Number)), cases: Number(solved[1]), solved: three(solved.slice(2).map(Number)),
    },
    large: { of: Number(large[2]), fixed: Number(large[1]), agent: Number(large[3]), extended: Number(large[4]) },
    page: { same, of },
  };
}

function draft(read: Read): Measurements["draft"] {
  const entry = between(read(RATINGS), "### 14 ·", "\n### 15 ·").replace(/\s+/g, " ");
  const [full, partly, not, notFull, statements] = numbers(entry, /Ergebnis:\*\* (\d+) belegt, (\d+) teilweise, (\d+) nicht belegt\. Damit waren (\d+) von (\d+) nicht voll belegt\./, "entry 14");
  if (partly + not !== notFull || full + notFull !== statements) throw new Error("entry 14 does not add up");
  const [noLink] = numbers(entry, new RegExp(`(\\d+) der ${notFull} Bemerkungen zu nicht voll belegten Aussagen nennen einen fehlenden oder unklaren Bezug zur gefragten Position`), "entry 14, link");
  const page = read(PAIR_B);
  const models = ["claude-opus-5-5", "qwen3:4b-instruct-2507-q4_K_M"].filter((m) => page.includes(m));
  if (models.length !== 2) throw new Error("pair B: its two models are not named");
  // chapter 10 names the selections in words, in the row that gives the same count
  const chosen = only(read(CHAPTER), new RegExp(`^\\| Faithfulness, for sentences a model wrote \\|.*\\| ${full} of ${statements} \\|.*, ([a-z]+) selections of positions,`, "m"), "selections")[1];
  const selections = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"].indexOf(chosen);
  if (selections < 1) throw new Error("selections: " + chosen);
  return { statements, full, notFull, noLink, selections, models };
}

/** The re-measurement: each kappa and the thresholds again from the pass's own counts. */
function remeasured(read: Read, answers: number, least: number): Measurements["check"]["remeasured"] {
  type Pass = { pass: number; e1: { answers: number; kappa: number; table: number[][]; no_judgement_by_row: number[] }; control: { ja: number; teilweise: number; valid: number }; meets_thresholds: { both: boolean } };
  const found = JSON.parse(read(REMEASURED)) as { day: string; judge: { model: string }; tables: string; thresholds: { kappa_min: number; false_acceptance_max: number }; passes: Pass[]; meets_both_thresholds: { passes: number; of: number } };
  const most = found.thresholds.false_acceptance_max;
  if (!found.tables.startsWith("rows: the author; columns: the judge") || found.thresholds.kappa_min !== least || !/^\d{4}-\d\d-\d\d$/.test(found.day)) throw new Error("re-measurement: read otherwise");
  if (found.passes.map((p) => p.pass).join() !== "1,2,3") throw new Error("re-measurement: not three passes");
  const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);
  const kappas = found.passes.map(({ pass, e1, control, meets_thresholds }) => {
    const rows = e1.table.map((r, i) => sum(r) + e1.no_judgement_by_row[i]);
    const same = sum(e1.table.map((r, i) => r[i])) / answers;
    const chance = sum(rows.map((n, i) => n * sum(e1.table.map((r) => r[i])))) / answers ** 2;
    const kappa = (same - chance) / (1 - chance);
    if (e1.answers !== answers || sum(rows) !== answers || Math.abs(kappa - e1.kappa) > 1e-9) throw new Error(`re-measurement: pass ${pass} does not add up`);
    if ((e1.kappa >= least && (control.ja + control.teilweise) / control.valid <= most) !== meets_thresholds.both) throw new Error(`re-measurement: thresholds of pass ${pass}`);
    return Number(e1.kappa.toFixed(2));
  });
  const meets = found.passes.filter((p) => p.meets_thresholds.both).length;
  if (found.meets_both_thresholds.passes !== meets || found.meets_both_thresholds.of !== kappas.length) throw new Error("re-measurement: passes that meet the thresholds");
  return { model: found.judge.model.split("/").pop()!, day: found.day, kappas: three(kappas), meets };
}

/** The same model on new answers: each kappa again from the pass's own counts. One at the threshold would make the page's «nur» false, so it stops. */
function fresh(read: Read, { model, day: before }: { model: string; day: string }, least: number): Measurements["check"]["fresh"] {
  type Pass = { pass: number; kappa_main: { kappa: number; of: number; table: number[][] } };
  const found = JSON.parse(read(MORE)) as { measured_against: { at: string }; tables: string; thresholds: { kappa_min: number }; author: { "main answers": { of: number } }; judges: Record<string, { passes: Pass[] }>; calls: Record<string, { models_returned: Record<string, number>; last_reply: string }[]> };
  const day = found.measured_against.at.slice(0, 10);
  const answers = found.author["main answers"].of;
  const { passes } = found.judges["astra-6.3 v0"];
  const calls = found.calls["astra-6.3 v0"];
  if (!found.tables.startsWith("rows: the author, ja, teilweise, nein; columns: the judge, ja, teilweise, nein,") || found.thresholds.kappa_min !== least || passes.map((p) => p.pass).join() !== "1,2,3") throw new Error("new answers: read otherwise");
  if (calls.length !== 3 || calls.some((c) => Object.keys(c.models_returned).join() !== model || !c.last_reply.startsWith(day)) || day.slice(0, 7) !== before.slice(0, 7)) throw new Error("new answers: another model or day");
  const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);
  const kappas = passes.map(({ pass, kappa_main: { kappa, of, table } }) => {
    const same = sum(table.map((r, i) => r[i])) / answers;
    const chance = sum(table.map((r, i) => sum(r) * sum(table.map((q) => q[i])))) / answers ** 2;
    if (of !== answers || sum(table.flat()) !== answers || Math.abs((same - chance) / (1 - chance) - kappa) > 1e-6 || kappa >= least) throw new Error(`new answers: pass ${pass}`);
    return Number(kappa.toFixed(2));
  });
  return { answers, day, kappas: three(kappas) };
}

function check(read: Read): Measurements["check"] {
  const z4 = read(Z4);
  const [answers] = numbers(z4, /\| Human reference E1 \| (\d+) answers,/, "E1");
  const [least] = numbers(z4, /kappa against E1 of at least (\d\.\d+) and false acceptance/, "threshold");
  const table = (heading: string) =>
    between(z4 + "\n## ", "\n## " + heading, "\n## ").split("\n").filter((l) => l.startsWith("|")).slice(2).map((l) => l.slice(1, -1).split("|").map((c) => c.trim()));
  const thresholds = table("3. The thresholds");
  const meets = new Map(thresholds.map((c) => [c[0], c[4] === "**yes**" && c[5] === "**yes**"]));
  const judges = table("1. Each judge against E1").map((c) => ({ name: c[0], kappa: Number(c[3]) }));
  if (judges.some((j) => Number(thresholds.find((c) => c[0] === j.name)?.[1]) !== j.kappa)) throw new Error("judges: two tables give another kappa");
  const chapter = read(CHAPTER);
  const named = judges.map((j) => {
    const model = only(z4, new RegExp("^\\| " + j.name + " \\| (?:reasoning|typed) \\| `[a-z]+/([^`]+)` \\| \\d+ \\|", "m"), j.name)[1];
    return { model, kappa: j.kappa, meets: meets.get(j.name) === true };
  });
  if (named.length !== 4 || named.filter((j) => j.meets).length !== 1) throw new Error("judges: not four, or not one that meets both thresholds");
  const best = only(chapter, /^\| astra \| `([^`]+)` \| \d\.\d+ \| \d\.\d+ \(against the specialist (\d\.\d+)\) \|/m, "specialist");

  const both = JSON.parse(read(RATINGS_2)) as { stufen: string[]; tabellen_lesart: string; tabellen: Record<string, number[][]>; modelle_gegen_fachperson: { astra: { fruehere_20: { kappa: number } } } };
  if (both.stufen.join() !== "ja,teilweise,nein" || !both.tabellen_lesart.startsWith("Zeile: Urteil des Autors, Spalte: Urteil der Fachperson")) throw new Error("second rating: read otherwise");
  if (both.modelle_gegen_fachperson.astra.fruehere_20.kappa !== Number(best[2])) throw new Error("specialist: chapter and second rating differ");
  const all = both.tabellen.alle_40;
  const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);
  const author = three(all.map(sum));
  const specialist = three([0, 1, 2].map((i) => sum(all.map((r) => r[i]))));

  const causal = read(CAUSAL);
  const product = row(causal, "**Product, all together**");
  const passes = (cell: string) => cell.split(" / ").map(Number);
  const [falseOnes, trueOnes] = numbers(causal, /\| Check \| False accepted, of (\d+) \| Controls withheld, of (\d+) \|/, "causal");
  if (new Set(passes(product[1])).size !== 1 || new Set(passes(product[2])).size !== 1) throw new Error("causal: the passes differ");
  // the entry names astra alone: every line of it that names who accepted the statement is this one
  const entry = between(causal, "- **b45** ", "\n- **");
  const b45 = only(entry, /\(1368\.00, wrong reason\): («[^»]+»)\n {4}- Accepted by astra in passes ([\d, ]+)\.\n/, "b45");
  if (entry.split("Accepted by").length !== 2) throw new Error("b45: accepted by another check as well");
  const one = only(causal, /luna \(`([^`]+)`\) and astra \(`([^`]+)`, low effort\)/, "causal models");
  const later = remeasured(read, answers, least);
  return {
    answers, least, judges: named, specialist: { model: best[1], kappa: Number(best[2]) }, remeasured: later, fresh: fresh(read, later, least),
    claude: { answers: sum(author), author, specialist },
    statements: { falseOnes, falseThrough: passes(product[1])[0], trueOnes, trueHeld: passes(product[2])[0], passes: passes(product[1]).length, models: [one[1], one[2]] },
    alone: { model: one[2], passes: b45[2].split(",").length, of: passes(product[1]).length, text: b45[1] },
  };
}

function answer(read: Read): Measurements["answer"] {
  type Verdict = { korrekt: string; vollstaendig: string; brauchbar: string };
  const [one, two, three_] = ROUNDS.map((f) => JSON.parse(read(f)).answers as Record<string, Verdict>);
  const good = (v: Verdict) => v.korrekt === "ja" && v.vollstaendig === "ja" && v.brauchbar === "ja";
  const count = (all: Verdict[]): [number, number] => [all.filter(good).length, all.length];
  // new in round 2 is what round 1 did not ask
  const again = Object.keys(two).filter((k) => k in one);
  const fresh = Object.keys(two).filter((k) => !(k in one));
  if (again.length !== Object.keys(one).length) throw new Error("round 2 does not ask all of round 1 again");
  if (fresh.some((k) => two[k].vollstaendig === "ja")) throw new Error("round 2: one of the new answers was complete");
  return {
    first: count(Object.values(one)), again: count(again.map((k) => two[k])), fresh: count(fresh.map((k) => two[k])), third: count(Object.values(three_)),
    wrongInFirst: Object.values(one).filter((v) => v.korrekt === "nein").length,
  };
}

function training(read: Read): Measurements["training"] {
  const table = between(read(TRAINING), "<!-- recount: found -->", "<!-- /recount -->");
  const found = (arm: string, column = 1) => numbers(row(table, arm)[column], /^(\d+) of (\d+)$/, arm);
  const [untrained, of] = found("base model");
  return { of, runs: [0, 1, 2].map((s) => [found(`V1 seed ${s}`)[0], found(`V2 seed ${s}`)[0]]), untrained, untrainedForgiven: found("base model", 2)[0] };
}

/** The view's numbers as the committed files give them. A test may read a changed file in place of one. */
export function readMeasurements(read: Read = disk): Measurements {
  return {
    sources: [...CLOSED.map((file) => ({ path: file, sha256: createHash("sha256").update(readFileSync(path.join(ROOT, file))).digest("hex") })), { path: RATINGS, sha256: null }, { path: CHAPTER, sha256: null }],
    search: search(read), agent: agent(read), draft: draft(read), check: check(read), answer: answer(read), training: training(read),
  };
}
export const onDisk = disk;
export const FILES = { SEARCH, PHASE3, CHAPTER, WAYS, RATINGS, Z4, RATINGS_2, CAUSAL, REMEASURED, MORE, TRAINING, ROUND_2: ROUNDS[1] };
