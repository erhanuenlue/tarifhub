import { writeFileSync } from "node:fs";
import path from "node:path";

import { WHY_PANEL } from "@/lib/why-panel";

import { readWhyPanel } from "../why-panel-source";

/**
 * lib/why-panel.json holds exactly what the two committed evidence files say (the Z4 page and the
 * author's sheet of demo pair B). Run with WRITE_WHY_PANEL=1 to write it afresh from them.
 */
describe("the numbers of the panel «Warum die Belegantwort»", () => {
  it("are those the committed evidence files give", () => {
    const fresh = readWhyPanel();
    if (process.env.WRITE_WHY_PANEL === "1") {
      writeFileSync(path.join(__dirname, "../../lib/why-panel.json"), JSON.stringify(fresh, null, 2) + "\n");
    }
    expect(WHY_PANEL).toEqual(fresh);
  });

  it("count each released statement once and add up", () => {
    const { pair_b: b, z4 } = readWhyPanel();
    expect(b.belegt + b.teilweise + b.nicht_belegt).toBe(b.released);
    expect(z4.reference.ja + z4.reference.teilweise + z4.reference.nein).toBe(z4.answers);
    expect(z4.judges).toHaveLength(4);
    expect(JSON.stringify(WHY_PANEL)).not.toMatch(/\b(luna|astra|jev|carbon)\b|gpt-|gemini/i); // #184
  });
});
