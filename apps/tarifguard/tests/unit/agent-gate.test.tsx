import { fireEvent, screen, within } from "@testing-library/react";

import { MARK_MEANING, codeChecksText, markMeaning, officialLine, type PositionBrief } from "@/lib/analyst";

import { answered, fixture, POSITIONS, texts } from "./_panel";

/**
 * Issue #182: the console shows the official change first, from the brief, then only the model's
 * statements the service released. The answers are live run ca-20261214T232220Z-a8be2e43 read back
 * through the service's release gate (tests/fixtures/analyst-gate.json, written and compared by
 * tools/commentary_rag/gate_replay.py). Expected texts are written by hand.
 */
const GATE = fixture("analyst-gate");
/** The brief of 1006.00 and page 4 of the amendment, as the real API gave them (its _provenance). */
const VITAMIN_D = fixture("analyst-amendment");

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("a date without a place among the starting passages (#189)", () => {
  it("lists the passage that dates a position's change where the five places did not hold it", async () => {
    await answered(GATE.nothing_released);
    expect(texts("agent-dates-without-place")).toEqual([
      "Ohne Platz in der Ausgangsauswahl: 2026-07-01/p5/s2.4/3 (Gültigkeit der Änderung von 4700.00)",
    ]);
  });

  it("says nothing of it for a run that recorded none", async () => {
    await answered(GATE.run_2);
    expect(screen.queryByTestId("agent-dates-without-place")).toBeNull();
  });
});

describe("the official line", () => {
  it("comes first, outside the AI surface, and opens the amendment at page 25", async () => {
    const { run, onOpen } = await answered(GATE.run_2);
    const official = screen.getByTestId("agent-official");
    expect(run.firstElementChild).toBe(official);
    expect(official.closest(".ai-content")).toBeNull();
    expect(official.textContent).toContain("Amtliche Änderung (aus dem Brief, nicht vom Modell)");
    expect(screen.getByTestId("official-line-4700.00").textContent).toBe(
      "Position 4700.00,Taxpunkte 21.6 → 16.6, gültig ab 1. Juli 2026Änderungsdokument S. 25 öffnen",
    );
    expect(within(official).getByText("21.6 → 16.6").className).toContain("value-certified");
    fireEvent.click(within(official).getByRole("button"));
    expect(onOpen).toHaveBeenCalledWith(
      expect.objectContaining({ claim: "official_amendment", page: 25, document_sha256: expect.stringMatching(/^ea19b151/) }),
    );
  });

  const { item, anchors } = POSITIONS["4700.00"];
  const covered = (part: string, status: string, detail = "x"): PositionBrief => ({
    ...item,
    coverage: item.coverage.map((c) => (c.part === part ? { ...c, status, detail } : c)),
  });

  it.each(["conflict", "open", "not_applicable", "to_check"])("calls no change official when the amendment is %s", (status) => {
    const line = officialLine(covered("official_amendment", status, "Änderungsdokument: 21.6 → 17.6"), anchors);
    expect(line).toMatchObject({ step: null, anchor: null, validFrom: null });
    expect(line.state).toBe("amtlich nicht bestätigt (Änderungsdokument: 21.6 → 17.6)");
  });

  it("calls no change official when the official list disagrees or the amendment has no confirmed place", () => {
    expect(officialLine(covered("list_pdf", "conflict", "Liste: 17"), anchors).step).toBeNull();
    const line = officialLine(item, anchors.filter((a) => a.claim !== "official_amendment"));
    expect(line.state).toBe("amtlich nicht bestätigt (keine Stelle im Änderungsdokument)");
  });

  it("leaves the date out when the brief has not verified one", () => {
    expect(officialLine(covered("effective_date", "open"), anchors)).toMatchObject({ validFrom: null, step: { to_value: "16.6" } });
  });

  it("says that the tax points stay where only a published text changed", () => {
    const text = POSITIONS["6107.35"];
    expect(officialLine(text.item, text.anchors)).toMatchObject({
      step: null,
      state: "Taxpunkte unverändert; veröffentlichter Text geändert (Limitationen), Wortlaut vorher und nachher im Brief oben",
      anchor: { page: 28 },
    });
  });
});

describe("the gated answer", () => {
  const { item, anchors } = POSITIONS["4700.00"]; // three open points
  it("shows the released statements with their own numbers and who confirmed each", async () => {
    await answered(GATE.run_2);
    expect(texts("agent-summary")).toEqual(["6 von 10 Aussagen des Modells geprüft und übernommen"]);
    const claims = screen.getAllByTestId("agent-claim");
    expect(claims.map((c) => c.getAttribute("value"))).toEqual(["1", "3", "4", "6", "7", "9"]);
    expect(claims.every((c) => c.closest(".ai-content"))).toBe(true);
    expect(texts("agent-mark")).toEqual(["bestätigt (Code, Änderungsdokument S. 25)", ...Array(5).fill("bestätigt (Prüfmodelle)")]);
    expect(claims[0].textContent).toContain("von 21.6 TP auf 16.6 TP");
  });

  it("opens the amendment from the statement the code confirmed, and says «vom Brief geprüft» only there", async () => {
    const { run, onOpen } = await answered(GATE.run_2);
    const claims = screen.getAllByTestId("agent-claim");
    const amendment = within(claims[0]).getByTestId("agent-amendment");
    expect(amendment.textContent).toBe("Änderungsdokument S. 25vom Brief geprüft");
    fireEvent.click(amendment);
    expect(onOpen).toHaveBeenCalledWith(expect.objectContaining({ page: 25, kind: "amendment_pdf" }));
    expect(run.textContent?.split("vom Brief geprüft")).toHaveLength(2);
    fireEvent.click(within(claims[1]).getByTestId("agent-citation"));
    expect(onOpen).toHaveBeenLastCalledWith(expect.objectContaining({ claim: "commentary", page: 4 }));
  });

  it("names every other statement with its mark and a plain reason, outside the AI surface", async () => {
    await answered(GATE.run_2);
    const block = screen.getByTestId("agent-not-released");
    expect(block.closest(".ai-content")).toBeNull();
    expect(block.textContent).toContain("Nicht übernommen (4)");
    const split = "nicht bestätigt. Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt.";
    expect(texts("agent-refused")).toEqual([
      "Aussage 2: nicht bestätigt. Kein Prüfmodell hat die Aussage mit der erforderlichen Sicherheit bestätigt.",
      "Aussage 5: " + split,
      "Aussage 8: " + split,
      "Aussage 10: " + split,
    ]);
    expect(texts("agent-missing-evidence")).toEqual([
      "4 Hinweise des Modells auf fehlende Belege wurden nicht übernommen. Wo die amtlichen Belege enden, steht in der Karte der Position unter «Offene Punkte».",
    ]);
  });

  it("counts the hints alone where no brief on the page has an open point: the section it would name is not there (A-07)", async () => {
    await answered(GATE.run_2, { stored: { item: { ...item, open_points: [] }, anchors } });
    expect(texts("agent-missing-evidence")).toEqual(["4 Hinweise des Modells auf fehlende Belege wurden nicht übernommen."]);
  });

  it("names no judge, no probability and no status of the model", async () => {
    const { run } = await answered(GATE.run_2);
    expect(run.textContent).not.toMatch(/luna|astra|jev|0\.82|Status:|beantwortet/);
  });

  it("explains each mark used, and only those", async () => {
    await answered(GATE.run_2);
    expect(texts("agent-mark-meaning")).toEqual([
      "bestätigt (Prüfmodelle): " + MARK_MEANING.judges,
      "bestätigt (Code): " + MARK_MEANING.brief,
      "nicht bestätigt: " + MARK_MEANING.unconfirmed,
    ]);
    for (const mark of ["withheld", "unconfirmed", "unchecked"] as const)
      expect(MARK_MEANING[mark]).toContain("Sie ist nicht Teil der Antwort.");
  });

  it("names a statement the second check withholds with its plain reason, and no wording of it (#184)", async () => {
    const { run } = await answered(GATE.second_check, { code: "1368.00" });
    expect(texts("agent-summary")).toEqual(["7 von 13 Aussagen des Modells geprüft und übernommen"]);
    expect(texts("agent-refused")).toContain(
      "Aussage 6: nicht bestätigt. Das zweite Prüfmodell bewertet die Aussage als in den zitierten Passagen nur teilweise belegt.",
    );
    expect(screen.getAllByTestId("agent-claim").map((c) => c.getAttribute("value"))).not.toContain("6");
    expect(run.textContent).not.toMatch(/luna|astra|jev|V1b|gpt|judge_/);
  });

  it("names an explanation that stands beside the wrong position, or beside no clear one, with the gate's plain reason (#192)", async () => {
    await answered(GATE.second_check, { code: "1368.00" });
    expect(texts("agent-refused")).toContain(
      "Aussage 8: zurückgehalten. Die Prüfung konnte die Begründung keiner Position sicher zuordnen.",
    );
    // the statement before it, which names 1368.00 as well, is withheld: a reader cannot tell which
    // position «dies» means, so the specific reason would not be established (#207)
    expect(texts("agent-refused")).toContain(
      "Aussage 12: zurückgehalten. Die Prüfung konnte die Begründung keiner Position sicher zuordnen.",
    );
    const shown = screen.getAllByTestId("agent-claim").map((c) => c.getAttribute("value"));
    expect(shown).not.toContain("8");
    expect(shown).not.toContain("12");
  });

  it("says in the legend that a confirmed statement passed both checks only where the second one decides", async () => {
    await answered(GATE.second_check, { code: "1368.00" });
    expect(texts("agent-mark-meaning")).toContain(
      "bestätigt (Prüfmodelle): Alle Prüfmodelle bewerten die Aussage als in den zitierten Passagen belegt, und jede Zahl und jedes Datum darin steht im Text dieser Passagen. " +
        "Danach hat das zweite Prüfmodell sie als vollständig belegt bewertet und ihre Belege wörtlich aus diesen Passagen zitiert.",
    );
    expect(texts("agent-mark-meaning")).toContain(
      "nicht bestätigt: Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt, oder die Zahlenprüfung konnte eine ihrer Angaben nicht bestätigen, " +
        "oder das zweite Prüfmodell bewertet sie nicht als vollständig belegt, oder die zweite Prüfung lieferte kein verwertbares Ergebnis. Sie ist nicht Teil der Antwort.",
    );
    for (const mode of [undefined, "baseline", "shadow"] as const)
      for (const mark of ["judges", "brief", "withheld", "unconfirmed", "unchecked"] as const)
        expect(markMeaning(mark, mode)).toBe(MARK_MEANING[mark]);
  });

  it("shows without a source check only what the code confirmed, and says so", async () => {
    await answered(GATE.run_2_source_check_off);
    expect(screen.getAllByTestId("agent-claim").map((c) => c.getAttribute("value"))).toEqual(["1"]);
    expect(screen.getByTestId("agent-claim").textContent).toContain("kein Prüfmodell hat sie gelesen");
    expect(texts("agent-gate-notice")).toEqual([
      "Die Quellenprüfung lief nicht (kein Schlüssel für die Prüfmodelle). Übernommen ist nur, was der Code am amtlichen Änderungsdokument bestätigt; 9 von 10 Aussagen sind nicht übernommen.",
    ]);
    expect(texts("agent-checks-ran")).toEqual(["Nur Code-Prüfungen."]);
    expect(texts("agent-refused")).toHaveLength(9);
  });

  it("says in one sentence that nothing is released, without a green headline", async () => {
    await answered(GATE.nothing_released);
    const nothing = screen.getByTestId("agent-nothing");
    expect(nothing.textContent).toBe("Keine Aussage wurde übernommen.");
    expect(nothing.closest(".ai-content")).not.toBeNull();
    expect(screen.queryByTestId("agent-headline")).toBeNull();
    expect(texts("agent-refused")).toEqual([
      "Aussage 1: nicht bestätigt. Die Zahl 52,5 steht in keiner der zitierten Passagen.",
      "Aussage 2: zurückgehalten. Die Prüfung konnte diese Angabe anhand der amtlichen Belege nicht bestätigen.",
      "Aussage 3: zurückgehalten. Die Aussage zitiert keine Passage.",
      "Aussage 4: nicht bestätigt. Die Aussage nennt Abschnitt 2.5, die zitierte Passage steht in Abschnitt 2.4.",
      "Aussage 5: nicht bestätigt. Die Zahlenprüfung konnte diese Angabe in der genannten Passage nicht bestätigen: 85.",
    ]);
    expect(screen.getByTestId("official-line-4700.00").textContent).toContain("21.6 → 16.6");
  });

  it("states the headline and what the code checks when something is released", async () => {
    await answered(GATE.run_2);
    expect(texts("agent-headline")).toEqual(["Jede übernommene Aussage ist bestätigt; bei jeder steht, von wem."]);
    // each part has a test that shows the check stop a violation: tools/commentary_rag/test_answer_gate.py
    expect(texts("agent-code-checks")).toEqual([codeChecksText()]);
  });

  it("names for a stored run only the checks it went through", async () => {
    await answered({ ...GATE.run_2, replay: true });
    expect(texts("agent-code-checks")).toEqual([codeChecksText(true)]);
  });

  it("names the database the passage index really lives in", async () => {
    const search = (database?: string) => ({
      ...GATE.run_2,
      evidence: { ...GATE.run_2.evidence, search: { source: "passage_index", schema: "analyst_index", revision: 1, database } },
    });
    await answered(search("sqlite"));
    expect(texts("agent-search-source")[0]).toContain("Passagen-Index (SQLite-Datei), Revision 1;");
    document.body.innerHTML = "";
    await answered(search());
    expect(texts("agent-search-source")[0]).toContain("Passagen-Index, Revision 1;");
  });
});

describe("the source place of a shown statement (#194)", () => {
  it("shows a statement whose only place is the amendment with that place and no citation button", async () => {
    const { onOpen } = await answered(GATE.amendment_only, { code: "1006.00", stored: VITAMIN_D.position });
    const claim = screen.getByTestId("agent-claim");
    expect(within(claim).getByTestId("agent-claim-text").textContent).toBe("Die Position 1006.00 sinkt von 47.7 TP auf 38.2 TP.");
    expect(texts("agent-mark")).toEqual(["bestätigt (Code, Änderungsdokument S. 4)"]);
    expect(within(claim).queryByTestId("agent-citation")).toBeNull();
    const amendment = within(claim).getByTestId("agent-amendment");
    expect(amendment.textContent).toBe("Änderungsdokument S. 4vom Brief geprüft");
    fireEvent.click(amendment);
    expect(onOpen).toHaveBeenCalledWith(
      expect.objectContaining({ claim: "official_amendment", page: 4, mode: "row", find: ["1006.00", "47.7", "38.2"], document_sha256: expect.stringMatching(/^ea19b151/) }),
    );
  });

  const [byCode, byJudges] = GATE.run_2.answer.claims;
  const reached = (...claims: unknown[]) => ({ ...GATE.run_2, answer: { claims } });
  const cut = (field: string, value: null | undefined) => ({ ...byCode, anchors: byCode.anchors.map((a: object) => ({ ...a, [field]: value })) });

  it.each([
    ["by the judges with an unknown citation", { ...byJudges, citations: ["2026-07-01/p9/s9.9/9"] }],
    ["by the judges without a citation", { ...byJudges, citations: [] }],
    ["by the code without an anchor", { ...byCode, anchors: [] }],
    ["by the code with an anchor without a page", cut("page", null)],
    ["by the code with an anchor whose page is not even named", cut("page", undefined)],
    ["by the code with an anchor without a document", cut("document_sha256", null)],
    ["by the code with a passage in the place of its anchor", { ...byCode, anchors: [], citations: byJudges.citations }],
  ])("never shows a claim %s as confirmed", async (_, claim) => {
    const { run } = await answered(reached(claim));
    expect(screen.queryByTestId("agent-claim")).toBeNull();
    expect(screen.queryByTestId("agent-mark")).toBeNull();
    expect(run.textContent).not.toContain(claim.text);
    expect(run.textContent).not.toContain("[2026-07-01/p9/s9.9/9]");
    expect(texts("agent-refused")).toContain(claim.name + ": zurückgehalten. Die Prüfung konnte für die Aussage keinen prüfbaren Quellenort feststellen.");
    expect(texts("agent-nothing")).toEqual(["Keine Aussage wurde übernommen."]);
  });

  it("keeps the statements beside it and says that the count holds one that is not shown", async () => {
    await answered(reached(byCode, { ...byJudges, citations: ["2026-07-01/p9/s9.9/9"] }));
    expect(screen.getAllByTestId("agent-claim").map((c) => c.getAttribute("value"))).toEqual(["1"]);
    expect(screen.getByTestId("agent-not-released").textContent).toContain("Nicht übernommen (5)");
    expect(texts("agent-without-place")).toEqual(["1 davon hat keinen prüfbaren Quellenort und ist hier nicht gezeigt."]);
  });

  it("prints no ID of a passage the run does not hold beside one it does", async () => {
    const { run } = await answered(reached({ ...byJudges, citations: [...byJudges.citations, "2026-07-01/p9/s9.9/9"] }));
    expect(screen.getAllByTestId("agent-citation")).toHaveLength(1);
    expect(run.textContent).not.toContain("p9/s9.9/9");
  });

  it("says nothing of it when every statement has its place", async () => {
    await answered(GATE.run_2);
    expect(screen.queryByTestId("agent-without-place")).toBeNull();
  });
});

describe("the reason a reader is shown (#207)", () => {
  const runs = Object.keys(GATE).filter((key) => !key.startsWith("_"));

  it.each(runs)("is, for every statement not taken over in %s, the service's own reason word for word", async (key) => {
    const run = GATE[key];
    await answered(run);
    const shown = texts("agent-refused");
    for (const s of run.verification.not_released as { name: string; reason: string }[]) {
      expect(shown.filter((t) => t.startsWith(`${s.name}: `) && t.endsWith(`. ${s.reason}.`))).toHaveLength(1);
    }
  });
});
