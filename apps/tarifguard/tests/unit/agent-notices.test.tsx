import { readFileSync } from "node:fs";
import path from "node:path";

import { cleanup, render, screen } from "@testing-library/react";

import { AgentPanel } from "@/components/analyst/AgentPanel";
import { StoredRunView } from "@/components/analyst/StoredRunView";
import { type AgentNotReleased, type AgentRunResponse, type AgentVerification, gateNoticeText, nothingReleasedText } from "@/lib/analyst";
import { parseStoredRun } from "@/lib/stored-runs";

import { answered, fixture, texts } from "./_panel";

/**
 * Two notices of the comparison path said too little (points c of the sheet of 20 December 2026): an
 * answer without a released statement, and a second check without a usable verdict. Each has a line of
 * its own below it, built from the response's own fields, on live and mock answers only: a stored run
 * shows what it showed on its day. Expected texts are written by hand.
 */
const GATE = fixture("analyst-gate");
const WHERE =
  "Das sagt nichts darüber, ob sich etwas geändert hat: Den Stand aus den amtlichen Dokumenten zeigt oben «Amtliche Änderung».";
const REASONS = "Der Grund je Aussage steht unter «Nicht übernommen».";

const refused = (n: number, cause: string): AgentNotReleased => ({
  where: "claims",
  index: n - 1,
  name: "Aussage " + n,
  mark: "unconfirmed",
  cause,
  reason: "Grund",
});
const checked = (statements: number, not_released: AgentNotReleased[], second?: Partial<AgentVerification["second_check"]>) => ({
  statements,
  notice: "Der Hinweis der Freigabe.",
  not_released,
  second_check: { mode: "enforced", status: "ran", asked: statements, withheld: 0, latency_s: null, cost_usd: null, ...second } as AgentVerification["second_check"],
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("under «Keine Aussage wurde übernommen.»", () => {
  it.each([
    [0, [], "Das Modell hat keine Aussage geschrieben. " + WHERE],
    [1, [1], `Das Modell hat 1 Aussage geschrieben, sie hat nicht alle Prüfungen bestanden. ${WHERE} ${REASONS}`],
    [3, [1, 2, 3], `Das Modell hat 3 Aussagen geschrieben, keine davon hat alle Prüfungen bestanden. ${WHERE} ${REASONS}`],
    [2, [], `Das Modell hat 2 Aussagen geschrieben, keine davon hat alle Prüfungen bestanden. ${WHERE}`],
  ])("says what the model wrote and what that does not mean, for %i statements", (n, names, text) => {
    expect(nothingReleasedText(checked(n, names.map((i) => refused(i, "judges_disagree"))))).toBe(text);
  });

  it("stands below the sentence, outside the AI surface, only where nothing was released", async () => {
    await answered(GATE.nothing_released);
    const n = GATE.nothing_released.verification.statements;
    expect(texts("agent-nothing")).toEqual(["Keine Aussage wurde übernommen."]);
    expect(texts("agent-nothing-meaning")).toEqual([
      `Das Modell hat ${n} Aussagen geschrieben, keine davon hat alle Prüfungen bestanden. ${WHERE} ${REASONS}`,
    ]);
    const line = screen.getByTestId("agent-nothing-meaning");
    expect(line.closest(".ai-content")).toBeNull();
    expect(screen.getByTestId("agent-nothing").compareDocumentPosition(line)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    cleanup();
    await answered(GATE.run_2);
    expect(screen.queryByTestId("agent-nothing-meaning")).toBeNull();
  });
});

describe("under the gate's notice", () => {
  const ONE = "Das heisst nicht, dass sie falsch ist, nur dass ihre Prüfung nicht zu Ende kam.";
  const MORE = "Das heisst nicht, dass sie falsch sind, nur dass ihre Prüfung nicht zu Ende kam.";

  it.each(["judge_no_verdict", "judge_quote_invalid"])("names the one statement held for %s", (cause) => {
    const v = checked(15, [refused(3, cause), refused(9, "judges_disagree")], { asked: 12 });
    expect(gateNoticeText(v)).toBe(
      `Betroffen: Aussage 3. ${ONE} Der Hinweis zählt nur die 12 Aussagen, die bis zur zweiten Prüfung kamen; geschrieben hat das Modell 15.`,
    );
  });

  it("does not call a contradictory verdict an unfinished check, even beside a timeout", () => {
    const contradiction = { ...refused(1, "judge_no_verdict"), reason: "Die zweite Prüfung lieferte kein verwertbares Ergebnis (Urteil widerspricht sich selbst)" };
    expect(gateNoticeText(checked(1, [contradiction], { status: "failed" }))).toBe("Betroffen: Aussage 1. Das heisst nicht, dass sie falsch ist.");
    const timeout = { ...refused(2, "judge_no_verdict"), reason: "Die zweite Prüfung lieferte kein verwertbares Ergebnis (Zeitlimit überschritten)" };
    expect(gateNoticeText(checked(2, [contradiction, timeout]))).toBe("Betroffen: Aussage 1, Aussage 2. Das heisst nicht, dass sie falsch sind.");
  });

  it("names several, and leaves the count out where the notice counts every statement", () => {
    const held = [refused(3, "judge_no_verdict"), refused(5, "judge_quote_invalid")];
    expect(gateNoticeText(checked(6, held))).toBe(`Betroffen: Aussage 3, Aussage 5. ${MORE}`);
  });

  it("counts one statement as one", () => {
    expect(gateNoticeText(checked(4, [refused(2, "judge_no_verdict")], { asked: 1 }))).toBe(
      `Betroffen: Aussage 2. ${ONE} Der Hinweis zählt nur die 1 Aussage, die bis zur zweiten Prüfung kam; geschrieben hat das Modell 4.`,
    );
  });

  it("leaves the count out where the second check did not run through or is not recorded", () => {
    const held = [refused(3, "judge_no_verdict")];
    expect(gateNoticeText(checked(6, held, { status: "failed", asked: 2 }))).toBe(`Betroffen: Aussage 3. ${ONE}`);
    expect(gateNoticeText(checked(6, held, { asked: null }))).toBe(`Betroffen: Aussage 3. ${ONE}`);
    expect(gateNoticeText({ ...checked(6, held), second_check: undefined })).toBe(`Betroffen: Aussage 3. ${ONE}`);
  });

  it("says nothing without a notice or without a statement held for that reason", async () => {
    expect(gateNoticeText({ ...checked(6, [refused(3, "judge_no_verdict")]), notice: null })).toBeNull();
    expect(gateNoticeText(checked(6, [refused(3, "judges_disagree")]))).toBeNull();
    await answered(GATE.run_2_source_check_off); // its notice is about the source check
    expect(screen.getByTestId("agent-gate-notice")).toBeInTheDocument();
    expect(screen.queryByTestId("agent-gate-affected")).toBeNull();
  });
});

describe("the runs of 20 December", () => {
  const FOLDER = path.join(process.cwd(), "..", "..", "docs", "evidence", "2026-12-20-agent-live", "stored");
  const pinned = (name: string) => JSON.parse(readFileSync(path.join(FOLDER, name + ".json"), "utf8"));
  const LIST = fixture("stored-runs/list");
  const row = (cell: string) => LIST.runs.find((r: { cell: string }) => r.cell === cell);
  const briefs = (cell: string) => row(cell).positions.map((code: string) => pinned("briefs/" + code));

  /** The pinned body in the panel, as if the API had just written it. */
  function fresh(cell: string) {
    const run: AgentRunResponse = { ...pinned("runs/" + cell), replay: false };
    const own = briefs(cell);
    render(
      <AgentPanel
        positions={own.map((b: { code: string }) => b.code)}
        from="2026-01-01"
        to="2026-07-01"
        recorded={0}
        items={own.map((b: { item: unknown }) => b.item)}
        anchors={own.flatMap((b: { anchors: unknown[] }) => b.anchors)}
        onOpen={() => undefined}
        stored={run}
      />,
    );
  }

  it.each(["V02", "V04"])("%s, stored, shows neither line", (cell) => {
    const run = parseStoredRun({
      schema: "stored-run/1",
      ...row(cell),
      served: { run: { ...pinned("runs/" + cell), replay: true }, briefs: briefs(cell) },
    });
    if (!run || run.path !== "vergleich" || run.served === null) throw new Error("not a shown comparison run");
    render(<StoredRunView run={run} />);
    expect(screen.getByTestId(cell === "V02" ? "agent-gate-notice" : "agent-nothing")).toBeInTheDocument();
    expect(screen.queryByTestId("agent-gate-affected")).toBeNull();
    expect(screen.queryByTestId("agent-nothing-meaning")).toBeNull();
  });

  it("V02, fresh, names Aussage 3 and says what the notice counts", () => {
    fresh("V02");
    expect(texts("agent-gate-affected")).toEqual([
      "Betroffen: Aussage 3. Das heisst nicht, dass sie falsch ist, nur dass ihre Prüfung nicht zu Ende kam. " +
        "Der Hinweis zählt nur die 12 Aussagen, die bis zur zweiten Prüfung kamen; geschrieben hat das Modell 15.",
    ]);
    expect(screen.queryByTestId("agent-nothing-meaning")).toBeNull();
  });

  it("V04, fresh, says that none of its 3 statements passed, below an official line that shows the change", () => {
    fresh("V04");
    expect(texts("agent-nothing-meaning")).toEqual([
      `Das Modell hat 3 Aussagen geschrieben, keine davon hat alle Prüfungen bestanden. ${WHERE} ${REASONS}`,
    ]);
    expect(screen.getByTestId("agent-official").textContent).toContain("Amtliche Änderung");
    expect(screen.getByTestId("official-line-1012.00").textContent).toContain("veröffentlichter Text geändert (Bemerkungen)");
    expect(screen.queryByTestId("agent-gate-affected")).toBeNull();
  });
});
