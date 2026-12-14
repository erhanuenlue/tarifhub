import { verificationText } from "@/lib/analyst";

/**
 * The headline of the check against the brief (#135): it counts the withheld statements by why
 * they were withheld, and always says what the check covers, so "no statement contradicts" is
 * never read as "every statement was checked". Expected texts are written by hand.
 */
const SCOPE =
  " Geprüft: ob jede Aussage eine Passage zitiert, Taxpunkt-Schritte und einzelne Taxpunktwerte, " +
  "«unverändert» und «gestrichen», verneinte Änderungen, Erwähnungen, Zusammenhänge und Begründungen " +
  "sowie Daten des Inkrafttretens; anderen Inhalt prüft der Brief nicht.";

const w = (kind: string) => ({ where: "claims" as const, index: 0, text: "", positions: [], kind, reason: "" });

describe("the headline of the answer check", () => {
  it("says what the check covers when nothing was withheld", () => {
    expect(verificationText({ status: "consistent", withheld: [] })).toBe(
      "Gegen den Brief geprüft: keine Aussage widerspricht den verifizierten Belegen." + SCOPE,
    );
  });

  it("counts a claim without a citation apart from contradicted and unsupported ones", () => {
    expect(verificationText({ status: "contradicted", withheld: [w("uncited")] })).toBe(
      "Gegen den Brief geprüft: 1 Aussage(n) zurückgehalten, weil sie keine Passage zitieren." + SCOPE,
    );
  });

  it("counts a wrong single tax-point value and a wrong unchanged or struck status as contradicted", () => {
    expect(verificationText({ status: "contradicted", withheld: [w("single_value"), w("position_status")] })).toBe(
      "Gegen den Brief geprüft: 2 Aussage(n) zurückgehalten, weil die verifizierten Belege ihnen widersprechen." + SCOPE,
    );
    expect(
      verificationText({
        status: "contradicted",
        withheld: [w("single_value"), w("validity_citation"), w("uncited"), w("uncheckable")],
      }),
    ).toBe(
      "Gegen den Brief geprüft: 4 Aussage(n) zurückgehalten: 1 widersprechen den verifizierten Belegen, " +
        "1 belegen ihre Zitate nicht, 1 zitieren keine Passage, 1 kann der Brief nicht prüfen." +
        SCOPE,
    );
  });

  it("counts the statements the source check withheld apart from those the brief contradicts (#176)", () => {
    expect(verificationText({ status: "contradicted", withheld: [w("gap_stated_by_source")] })).toBe(
      "Gegen den Brief geprüft: 1 Aussage(n) zurückgehalten, weil laut Quellenprüfung eine Passage ihnen widerspricht." +
        SCOPE,
    );
    expect(
      verificationText({ status: "contradicted", withheld: [w("relationship"), w("source_contradicts"), w("uncited")] }),
    ).toBe(
      "Gegen den Brief geprüft: 3 Aussage(n) zurückgehalten: 1 widersprechen den verifizierten Belegen, " +
        "1 widersprechen laut Quellenprüfung einer Passage, 1 zitieren keine Passage." +
        SCOPE,
    );
  });
});
