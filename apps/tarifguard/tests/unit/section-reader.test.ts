import { writeFileSync } from "node:fs";
import path from "node:path";

import { reasonBadgeText, reasonLabel, ROLE_TITLES } from "@/lib/analyst";
import { judgedText, MARK_TEXTS, reasonMark, SECTION_READER, unconfirmed } from "@/lib/section-reader";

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
    expect(judgedText(true, { ...fresh, judged_on: "2027-01-02", changes: 4, shown: 6, confirmed: 2, not_confirmed_positions: 7 })).toBe(
      "Geprüft am 2. Januar 2027: Bei 4 Änderungen dieses Vergleichs hat der Autor 2 der 6 als Grund gezeigten Sätze bestätigt. " +
        "Die anderen 4 betreffen 7 Positionen und sind dort gekennzeichnet.",
    );
    expect(judgedText(false)).not.toMatch(/\d/);
    expect(judgedText(undefined)).toBe(judgedText(false));
  });

  it("every sentence the judged reading shows as a reason carries what Erhan found", () => {
    // counted by hand in 44-urteil-erhan.json, reading.json and part B of result.json
    const wrong = { "2.4/S3": "not_the_reason", "2.4/S9": "not_the_reason" };
    const [yes, other, no] = ["confirmed", "not_the_reason", "not_approved"];
    const at = (position: string) => fresh.marks.filter((m) => m.positions.includes(position)).map((m) => m.sentences);
    expect(at("1779.00")).toEqual([{ "2.1/S3": other, "2.1/S5": yes }]);
    expect(at("6203.56")).toEqual([{ "2.3/S2": yes }]);
    expect(at("6107.35")).toEqual([{ "4.1/S2": yes }]);
    expect(at("1368.00")).toEqual([{ "2.5/S4": other, "2.5/S8": other, "2.5/S9": other, "2.5/S13": other, "2.5/S16": yes }]);
    expect(at("4700.00")).toEqual([{ "2.5/S8": other, "2.5/S16": no }]);
    const both = fresh.marks.filter((m) => "2.4/S3" in m.sentences);
    expect(both.map((m) => m.sentences)).toEqual(Array(11).fill(wrong)); // ten changes of A06, one of A07
    expect(both.flatMap((m) => m.positions)).toHaveLength(12);
    expect(fresh.marks).toHaveLength(18);
    expect(fresh.not_confirmed_positions).toBe(13); // these twelve and 1779.00
  });

  it("a position counts as unconfirmed only where he judged its reasons and confirmed none", () => {
    const all = fresh.marks.flatMap((m) => m.positions);
    // the twelve of section 2.4 and 4700.00; 1368.00 and 1779.00 each have one confirmed sentence
    expect(all.filter((p) => unconfirmed(true, p))).toHaveLength(13);
    expect([unconfirmed(true, "4700.00"), unconfirmed(true, "1779.00"), unconfirmed(true, "1368.00")]).toEqual([true, false, false]);
    expect(unconfirmed(false, "1006.00")).toBe(false);
    expect(unconfirmed(undefined, "1006.00")).toBe(false);
    expect(unconfirmed(true, "9999.99")).toBe(false);
    // one change of the position: its own sentences decide, and one nobody judged leaves it open
    expect(unconfirmed(true, "1006.00", [{ section: "2.4", sid: "S3" }])).toBe(true);
    expect(unconfirmed(true, "1006.00", [{ section: "2.4", sid: "S3" }, { section: "2.4", sid: "S4" }])).toBe(false);
    expect(unconfirmed(true, "1006.00", [])).toBe(false);
  });

  it("no mark stands beside another reading or a sentence nobody judged", () => {
    const quote = { section: "2.4", sid: "S3" };
    expect(MARK_TEXTS[reasonMark(true, "1006.00", quote)!]).toBe("Vom Autor geprüft: nicht der Grund dieser Änderung");
    expect(reasonMark(false, "1006.00", quote)).toBeUndefined();
    expect(reasonMark(undefined, "1006.00", quote)).toBeUndefined();
    expect(reasonMark(true, "1006.00", { section: "2.4", sid: "S4" })).toBeUndefined();
    expect(reasonMark(true, "4700.00", quote)).toBeUndefined();
  });
});
