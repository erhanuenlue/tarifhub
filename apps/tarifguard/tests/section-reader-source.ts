import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";

import type { Mark, SectionReaderResult } from "../lib/section-reader";

/**
 * The numbers of the sentence on the confirmed reasons and the marks beside the judged sentences
 * (lib/section-reader.json), read from the three committed files they come from and from nowhere else:
 *
 * - docs/evidence/2026-12-24-section-reader/result.json: the counts of the rule (rule.md) over the
 *   ten changes Erhan judged, the labels the rule gives the console, and for the positions of part B
 *   how he had filed each sentence the reader shows as a reason;
 * - docs/evidence/2026-12-24-section-reader/44-urteil-erhan.json: his answers, with their date;
 * - docs/evidence/2026-12-24-section-reader/reading.json: which positions and which sentences each
 *   change of the judged comparison has.
 *
 * `tests/unit/section-reader.test.ts` fails when the committed JSON differs from what this reads,
 * and writes it afresh with WRITE_SECTION_READER=1.
 */
const ROOT = path.resolve(__dirname, "../../..");
const FOLDER = "docs/evidence/2026-12-24-section-reader/";

function read(file: string): { data: any; source: { path: string; sha256: string } } { // eslint-disable-line @typescript-eslint/no-explicit-any
  const bytes = readFileSync(path.join(ROOT, FOLDER + file));
  return {
    data: JSON.parse(bytes.toString("utf8")),
    source: { path: FOLDER + file, sha256: createHash("sha256").update(bytes).digest("hex") },
  };
}

/** How he had filed a sentence on the approval sheet, and what that says about it as a reason. */
const FILED: Record<string, Mark> = { grund: "confirmed", vorgeschichte: "not_the_reason", "nicht zeigen": "not_approved" };

export function readSectionReader(): SectionReaderResult {
  const result = read("result.json");
  const answers = read("44-urteil-erhan.json");
  const reading = read("reading.json");
  const { reasons, tasks } = result.data.part_a;
  const groups: Record<string, { positions: string[]; roles: { reasons: [string, string][] } }> = reading.data.groups;
  // part A: what he ticked for each change on the sheet
  const ticked: Record<string, string[]> = {};
  for (const { task, groups: gids } of reading.data.tasks as { task: string; groups: string[] }[]) {
    for (const gid of gids) ticked[gid] = answers.data.tasks[task].grund;
  }
  // part B: how he had filed the sentences of a position on the approval sheet, before the reader was compared
  const filed: Record<string, { shown_reasons: { sentence: string; filed_as: string }[] }> = result.data.part_b;
  const found = (gid: string, section: string, sid: string): Mark => {
    if (ticked[gid]) return ticked[gid].includes(sid) ? "confirmed" : "not_the_reason";
    const [position, ...others] = groups[gid].positions;
    const row = filed[position]?.shown_reasons.find((s) => s.sentence === `${section}/${sid}`);
    if (others.length || !row || !FILED[row.filed_as]) throw new Error(`${gid} ${section}/${sid}: nobody judged it`);
    return FILED[row.filed_as];
  };
  const marks: SectionReaderResult["marks"] = [];
  const wrong = new Set<string>();
  const seen = new Set<string>();
  for (const [gid, { positions, roles }] of Object.entries(groups)) {
    if (!roles.reasons.length) continue;
    const sentences = Object.fromEntries(roles.reasons.map(([section, sid]) => [`${section}/${sid}`, found(gid, section, sid)]));
    marks.push({ positions, sentences });
    for (const position of positions) {
      for (const sentence of Object.keys(sentences)) {
        // a mark is looked up by position and sentence, so the pair must belong to one change
        if (seen.has(position + sentence)) throw new Error(`${position} shows ${sentence} for two changes`);
        seen.add(position + sentence);
      }
      if (ticked[gid] && Object.values(sentences).includes("not_the_reason")) wrong.add(position);
    }
  }
  return {
    sources: [result.source, answers.source, reading.source],
    judged_on: answers.data.finished.slice(0, 10),
    changes: tasks.length,
    shown: reasons.shown,
    confirmed: reasons.confirmed,
    not_confirmed_positions: wrong.size,
    marks,
    labels: result.data.labels,
  };
}
