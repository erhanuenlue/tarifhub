import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";

import type { SectionReaderResult } from "../lib/section-reader";

/**
 * The numbers of the sentence on the confirmed reasons (lib/section-reader.json), read from the two
 * committed files they come from and from nowhere else:
 *
 * - docs/evidence/2026-12-24-section-reader/result.json: the counts of the rule (rule.md) over the
 *   ten changes Erhan judged, and the labels the rule gives the console;
 * - docs/evidence/2026-12-24-section-reader/44-urteil-erhan.json: his answers, with their date.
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

export function readSectionReader(): SectionReaderResult {
  const result = read("result.json");
  const answers = read("44-urteil-erhan.json");
  const { reasons, tasks } = result.data.part_a;
  return {
    sources: [result.source, answers.source],
    judged_on: answers.data.finished.slice(0, 10),
    changes: tasks.length,
    shown: reasons.shown,
    confirmed: reasons.confirmed,
    labels: result.data.labels,
  };
}
