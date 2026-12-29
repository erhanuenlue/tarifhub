import { readFileSync } from "node:fs";
import path from "node:path";

import { endText } from "@/lib/analyst";

/** Every end the loop can give a run, read from its source: `end("outcome", "detail")`. */
const LOOP = readFileSync(path.join(process.cwd(), "../../tools/commentary_rag/evidence_agent.py"), "utf8");
const ENDS = Array.from(LOOP.matchAll(/end\("([a-z_]+)"(?:, "([a-z_]+)")?\)/g), ([, outcome, detail]) => ({ outcome, detail: detail ?? null }));
// the details the loop puts together, and those its books hand on; the product's books have no earlier baseline
const BUILT = [
  ...["http_401", "http_529", "timeout", "connection_error"].map((detail) => ({ outcome: "provider_error", detail })),
  ...["stop_max_tokens", "stop_refusal", "stop_pause_turn", "stop_unknown"].map((detail) => ({ outcome: "incomplete_generation", detail })),
  ...Array.from(LOOP.matchAll(/_Refused\("(?!baseline_changed)([a-z_]+)"/g), ([, detail]) => ({ outcome: "refused", detail })),
  { outcome: "persistence_error", detail: "books_not_saved" }, { outcome: "persistence_error", detail: "reservation_not_saved" },
  { outcome: "protocol_error", detail: "several_tool_uses" }, { outcome: "invalid_answer", detail: "empty_answer" },
];

it("says in German how a run ended, whatever the end", () => {
  expect(ENDS.length).toBeGreaterThan(20);
  for (const end of [...ENDS, ...BUILT]) {
    const says = endText(end);
    expect(says, JSON.stringify(end)).toMatch(/^[A-ZÄÖÜa-zäöüß0-9 ,:()]+$/); // no code: none of our words has an underscore
    for (const code of [end.outcome, end.detail]) if (code) expect(says, JSON.stringify(end)).not.toContain(code);
  }
});

it("keeps the number of an HTTP error, for a refused key is not a busy provider", () => {
  expect(endText({ outcome: "provider_error", detail: "http_401" })).toBe("Modell nicht erreichbar (HTTP 401)");
  expect(endText({ outcome: "provider_error", detail: "connection_error" })).toBe("Modell nicht erreichbar");
});

it("blames no thinking where the model may not have thought: the local route has no attempts", () => {
  expect(endText({ outcome: "incomplete_generation", detail: "stop_max_tokens" })).toBe("Modellantwort unvollständig");
});
