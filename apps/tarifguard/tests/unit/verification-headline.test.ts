import { codeChecksText, verificationText } from "@/lib/analyst";

/**
 * The headline of the check against the brief: a green sentence stands only over an answer of which
 * something is released (#182). The sentence beside it names what the code checks and leaves the
 * rest to the judges, so it is never read as "everything was checked" (#135).
 */
describe("the headline of the answer check", () => {
  it("stands only where a statement is released", () => {
    expect(verificationText({ released: 1 })).toBe("Jede übernommene Aussage ist bestätigt; bei jeder steht, von wem.");
    expect(verificationText({ released: 0 })).toBe("");
  });

  it("names what the code checks, and that the rest is the judges'", () => {
    expect(codeChecksText()).toBe(
      "Der Code prüft bei jeder Aussage, ob sie eine Passage zitiert oder der Code sie am Änderungsdokument bestätigt; " +
        "ob jede Zahl und jedes Datum im Text der zitierten Passagen steht, oder im amtlich bestätigten Brief, wenn der Code die Aussage bestätigt; " +
        "ob ein genannter Abschnitt der Abschnitt der zitierten Passagen ist; " +
        "ob eine genannte Passage die Zahlen der Aussage enthält; " +
        "ob ein Taxpunkt-Schritt (von A auf B) der gewählten Position dem Brief entspricht; " +
        "ob sie eine Änderung verneint, die der Brief belegt; " +
        "ob ihr Text vollständig ist und keine technischen Zeichen enthält; " +
        "ob die Quelle einen Betrag einer anderen Position zuordnet; " +
        "ob die Quelle einen Betrag nur als Vorschlag nennt. Alles Weitere entscheiden die Prüfmodelle.",
    );
  });

  it("does not name for a stored run the checks that came after it", () => {
    expect(codeChecksText(true)).toMatch(/ob sie eine Änderung verneint, die der Brief belegt\. Alles Weitere entscheiden die Prüfmodelle\.$/);
  });
});
