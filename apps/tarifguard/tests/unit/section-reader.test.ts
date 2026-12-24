import { writeFileSync } from "node:fs";
import path from "node:path";

import { reasonBadgeText, reasonLabel, ROLE_TITLES } from "@/lib/analyst";
import { judgedText, SECTION_READER } from "@/lib/section-reader";

import { readSectionReader } from "../section-reader-source";

/**
 * lib/section-reader.json holds exactly what the committed result and answers say. Run with
 * WRITE_SECTION_READER=1 to write it afresh from them.
 */
describe("the count of confirmed reasons and the labels of the section reading", () => {
  const fresh = readSectionReader();

  it("are those the committed evidence files give", () => {
    if (process.env.WRITE_SECTION_READER === "1") {
      writeFileSync(path.join(__dirname, "../../lib/section-reader.json"), JSON.stringify(fresh, null, 2) + "\n");
    }
    expect(SECTION_READER).toEqual(fresh);
    expect([fresh.confirmed, fresh.shown, fresh.changes, fresh.judged_on]).toEqual([3, 8, 10, "2026-12-24"]);
  });

  it("the console shows the labels the rule gives", () => {
    expect(ROLE_TITLES.reasons).toBe(fresh.labels.role);
    expect(reasonLabel("documented")).toBe(fresh.labels.status);
    expect(reasonBadgeText("mixed", { documented: 1 })).toBe("gemischt: 1 " + fresh.labels.status);
  });

  it("the sentence takes its numbers from the data and shows none without the judged reading", () => {
    expect(judgedText(true, { ...fresh, judged_on: "2027-01-02", changes: 4, shown: 6, confirmed: 5 })).toBe(
      "Geprüft am 2. Januar 2027: Bei 4 Änderungen dieses Vergleichs hat der Autor 5 der 6 als Grund gezeigten Sätze bestätigt.",
    );
    expect(judgedText(false)).not.toMatch(/\d/);
    expect(judgedText(undefined)).toBe(judgedText(false));
  });
});
