import { readFileSync } from "node:fs";
import path from "node:path";

import type { StoredCheckModels } from "../lib/ai-stored";

/**
 * Which models checked the stored run V02 (lib/v02-check-models.json), read from the accounting of its committed record,
 * docs/evidence/2026-12-20-agent-live/answers/V02.json, and from nowhere else: the run's own response names no judge (#182).
 * A record that no longer says it stops this reader; `tests/unit/ai-stored.test.ts` holds the file to it and writes it afresh
 * with WRITE_V02=1.
 */
export const V02_RECORD = "docs/evidence/2026-12-20-agent-live/answers/V02.json";

export function readCheckModels(root = path.resolve(__dirname, "../../..")): StoredCheckModels {
  const record = JSON.parse(readFileSync(path.join(root, V02_RECORD), "utf8")) as { run_id: string; accounting: { accounts: { who: string }[] } };
  const who = record.accounting.accounts.map((a) => a.who);
  const all = (pattern: RegExp) => who.flatMap((w) => pattern.exec(w)?.[1] ?? []);
  const first = all(/^source judge openai\/(\S+)$/);
  const second = all(/^second check V1b (\S+) \(enforced\)$/);
  if (first.length !== 2 || second.length !== 1) throw new Error("V02: the record names its check models otherwise");
  return { run_id: record.run_id, source: V02_RECORD, first, second };
}
