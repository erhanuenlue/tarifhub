import { readFileSync } from "node:fs";
import path from "node:path";

import { deniesChange } from "@/e2e-live/denials";

/**
 * The live D1 test (e2e-live/change-analyst.live.spec.ts) checks that no shown claim denies
 * 6107.35's change, with a predicate mirrored from the service's withhold rule. It is calibrated
 * here, in CI, on the recorded answer of run ca-20261202T215758Z-a8f4735f (the mocked fixture):
 * the service withheld claims 0 and 1 and showed claims 2 and 3.
 */
const IMPORT = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-comparison.json"), "utf8"));

describe("the live D1 test's denial predicate", () => {
  it("flags the two claims the service withheld and none it showed", () => {
    const claims: { text: string }[] = IMPORT.agent.answer.claims;
    expect(claims.map((c) => deniesChange(c.text, "6107.35"))).toEqual([true, true, false, false]);
    expect(IMPORT.agent.verification.withheld.map((w: { index: number }) => w.index)).toEqual([0, 1]);
  });

  it("reads a denial as the service does", () => {
    expect(deniesChange("Für 6107.35 wurde der Text der Limitationen nicht geändert.", "6107.35")).toBe(true);
    // the tax points of 6107.35 did stay: a denial about the tariff alone is true
    expect(deniesChange("6107.35: keine Änderung der Taxpunkte.", "6107.35")).toBe(false);
    // a denial about another position, an open question
    expect(deniesChange("Die Taxpunkte von 4700.00 wurden nicht geändert.", "6107.35")).toBe(false);
    expect(deniesChange("Die Passagen nennen nicht, welche Änderung 6107.35 betrifft.", "6107.35")).toBe(false);
    // a sentence that points back to the position the claim named before
    expect(deniesChange("Zu 6107.35 gibt es Passagen. Sie belegen keine Änderung dieser Position.", "6107.35")).toBe(true);
  });
});
