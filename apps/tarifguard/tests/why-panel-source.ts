import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";

import type { WhyPanel } from "../lib/why-panel";

/**
 * The numbers of the panel "Warum die Belegantwort" (lib/why-panel.json), read from the two
 * committed evidence files they come from and from nowhere else:
 *
 * - docs/evidence/2026-12-11-z4-primary-run.md: the protected Z4 run, its human reference E1, the
 *   four judges' kappa against it (section 1), the control of answers with a planted error
 *   (section 2) and which judge meets the thresholds of ADR-036 (section 3);
 * - docs/evidence/2026-12-18-pair-b/label-sheet-erhan.md: the author's judgement of each released
 *   statement of demo pair B (one "Urteil:" line per statement, one box ticked).
 *
 * `tests/unit/why-panel.test.ts` fails when the committed JSON differs from what this reads, and
 * writes it afresh with WRITE_WHY_PANEL=1. Every parse that finds no match throws: a changed file
 * never yields a silent zero.
 */
const ROOT = path.resolve(__dirname, "../../..");
export const Z4_FILE = "docs/evidence/2026-12-11-z4-primary-run.md";
export const PAIR_B_FILE = "docs/evidence/2026-12-18-pair-b/label-sheet-erhan.md";

function read(file: string): { text: string; sha256: string } {
  const data = readFileSync(path.join(ROOT, file));
  return { text: data.toString("utf8"), sha256: createHash("sha256").update(data).digest("hex") };
}

function match(text: string, pattern: RegExp, what: string): RegExpMatchArray {
  const found = text.match(pattern);
  if (!found) throw new Error(`${what}: not found`);
  return found;
}

/** The body of the section whose heading starts with `heading` (up to the next "## "). */
function section(text: string, heading: string): string {
  const at = text.indexOf("\n## " + heading);
  if (at < 0) throw new Error(`section ${heading}: not found`);
  const end = text.indexOf("\n## ", at + 4);
  return text.slice(at, end < 0 ? undefined : end);
}

/** The table rows of a section, as cells, without the header and the rule. */
function rows(body: string): string[][] {
  const lines = body.split("\n").filter((l) => l.startsWith("|"));
  return lines.slice(2).map((l) => l.slice(1, -1).split("|").map((c) => c.trim()));
}

const fraction = (cell: string, what: string): { count: number; of: number } => {
  const [, count, of] = match(cell, /\((\d+)\/(\d+)\)/, what);
  return { count: Number(count), of: Number(of) };
};

export function readZ4(text: string): WhyPanel["z4"] {
  const [, answers, ja, teilweise, nein] = match(
    text,
    /\| Human reference E1 \| (\d+) answers,.*?; (\d+) `ja`, (\d+) `teilweise`, (\d+) `nein` \|/,
    "E1",
  );
  const [, control] = match(text, /\n## 2\. Control: (\d+) answers with one planted error each/, "control heading");
  const [, kappaMin, acceptanceMax] = match(
    text,
    /kappa against E1 of at least (\d\.\d+) and false acceptance of at most (\d\.\d+)/,
    "thresholds",
  );
  const kappas = new Map(rows(section(text, "1. Each judge against E1")).map((c) => [c[0], { kind: c[1], kappa: Number(c[3]) }]));
  const controls = new Map(
    rows(section(text, "2. Control")).map((c) => [c[0], { ja: fraction(c[7], c[0] + " ja"), withPartly: fraction(c[8], c[0] + " teilweise") }]),
  );
  const meets = new Map(rows(section(text, "3. The thresholds")).map((c) => [c[0], [c[4], c[5]].every((v) => v === "**yes**")]));
  if (!kappas.size || kappas.size !== controls.size || kappas.size !== meets.size) throw new Error("judges: tables differ");
  const judges = [...kappas.entries()].map(([name, k]) => {
    const c = controls.get(name);
    if (!c || !meets.has(name)) throw new Error(`judge ${name}: missing in a table`);
    // the console names no judge model (#184): the panel numbers them in the file's order
    return { kind: k.kind, kappa: k.kappa, control_ja: c.ja, control_with_partly: c.withPartly, meets: meets.get(name) === true };
  });
  return {
    answers: Number(answers),
    reference: { ja: Number(ja), teilweise: Number(teilweise), nein: Number(nein) },
    control_answers: Number(control),
    kappa_min: Number(kappaMin),
    false_acceptance_max: Number(acceptanceMax),
    judges,
  };
}

export function readPairB(text: string): WhyPanel["pair_b"] {
  const statements = text.split("\n").filter((l) => /^## Z\d+$/.test(l)).length;
  const verdicts = text.split("\n").filter((l) => l.startsWith("Urteil:"));
  const counts = { belegt: 0, teilweise: 0, nicht_belegt: 0 };
  for (const line of verdicts) {
    const ticked = [
      /\[x\] belegt/.test(line) && "belegt",
      /\[x\] teilweise/.test(line) && "teilweise",
      /\[x\] nicht belegt/.test(line) && "nicht_belegt",
    ].filter(Boolean) as (keyof typeof counts)[];
    if (ticked.length !== 1) throw new Error(`a verdict line ticks ${ticked.length} boxes`);
    counts[ticked[0]] += 1;
  }
  if (!statements || verdicts.length !== statements) throw new Error("pair B: one verdict per statement expected");
  return { released: statements, ...counts };
}

/** The panel as the committed files give it. */
export function readWhyPanel(): WhyPanel {
  const z4 = read(Z4_FILE);
  const pairB = read(PAIR_B_FILE);
  return {
    sources: [
      { path: Z4_FILE, sha256: z4.sha256 },
      { path: PAIR_B_FILE, sha256: pairB.sha256 },
    ],
    z4: readZ4(z4.text),
    pair_b: readPairB(pairB.text),
  };
}
