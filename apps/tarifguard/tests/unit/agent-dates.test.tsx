import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen, within } from "@testing-library/react";

import { AgentPanel } from "@/components/analyst/AgentPanel";
import { verificationText } from "@/lib/analyst";

/**
 * Effective dates in the agent panel, over the service's own check: tests/fixtures/analyst-dates.json
 * holds hand-written answers (no model call) with the verification product_evidence.verify gives
 * them (tools/commentary_rag/test_answer_check.py builds the file and fails when it differs).
 * Expected texts are written by hand, never computed with the code under test.
 */
const DATES = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-dates.json"), "utf8"));
const none = () => undefined;
// every headline ends with what the check covers (#135; tests/unit/verification-headline.test.ts)
const SCOPE =
  " Geprüft: ob jede Aussage eine Passage zitiert, Taxpunkt-Schritte und einzelne Taxpunktwerte, " +
  "«unverändert» und «gestrichen», verneinte Änderungen, Erwähnungen, Zusammenhänge und Begründungen " +
  "sowie Daten des Inkrafttretens; anderen Inhalt prüft der Brief nicht.";

afterEach(() => {
  vi.unstubAllGlobals();
});

async function answer(run: unknown, positions: string[]) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, json: async () => run })),
  );
  render(<AgentPanel positions={positions} from="2026-01-01" to="2026-07-01" recorded={0} onOpen={none} />);
  fireEvent.click(screen.getByTestId("agent-start"));
  return screen.findByTestId("agent-run");
}

describe("an effective date in the agent's answer", () => {
  it("is never shown as checked where the brief names no date", async () => {
    await answer(DATES.open, ["8888.00"]);
    expect(screen.getByTestId("agent-verification").textContent).toContain(
      "Gegen den Brief geprüft: 1 Aussage(n) zurückgehalten, weil der Brief sie nicht prüfen kann.",
    );
    const held = within(screen.getByTestId("agent-withheld")).getAllByRole("listitem");
    expect(held).toHaveLength(1);
    expect(held[0].querySelector(".line-through")?.textContent).toBe("Position 8888.00 entfällt per 1. Juli 2026.");
    expect(held[0].textContent).toContain(
      "Grund: Der Brief nennt kein Datum, ab dem die Änderung von 8888.00 gilt; das Datum der Aussage ist nicht geprüft.",
    );
    const shown = screen.getAllByTestId("agent-claim").map((c) => c.textContent ?? "");
    expect(shown).toHaveLength(1);
    expect(shown[0]).toContain("Position 8888.00 ist in der späteren Fassung nicht mehr gelistet.");
    expect(shown.join(" ")).not.toContain("Juli 2026");
  });

  it("says which withheld statements the evidence contradicts and which the brief cannot check", () => {
    const w = (kind: string) => ({ where: "claims", index: 0, text: "", positions: [], kind, reason: "" });
    expect(verificationText({ status: "contradicted", withheld: [w("validity_date"), w("uncheckable"), w("validity_open")] })).toBe(
      "Gegen den Brief geprüft: 3 Aussage(n) zurückgehalten: 1 widersprechen den verifizierten Belegen, 2 kann der Brief nicht prüfen." + SCOPE,
    );
    expect(verificationText({ status: "contradicted", withheld: [w("change")] })).toBe(
      "Gegen den Brief geprüft: 1 Aussage(n) zurückgehalten, weil die verifizierten Belege ihnen widersprechen." + SCOPE,
    );
    expect(verificationText({ status: "consistent", withheld: [] })).toBe(
      "Gegen den Brief geprüft: keine Aussage widerspricht den verifizierten Belegen." + SCOPE,
    );
  });

  it("counts statements their citations do not support apart from contradicted ones", () => {
    const w = (kind: string) => ({ where: "claims" as const, index: 0, text: "", positions: [], kind, reason: "" });
    expect(verificationText({ status: "contradicted", withheld: [w("validity_citation")] })).toBe(
      "Gegen den Brief geprüft: 1 Aussage(n) zurückgehalten, weil ihre Zitate sie nicht belegen." + SCOPE,
    );
    expect(verificationText({ status: "contradicted", withheld: [w("reason_citation")] })).toBe(
      "Gegen den Brief geprüft: 1 Aussage(n) zurückgehalten, weil ihre Zitate sie nicht belegen." + SCOPE,
    );
    // a denied reason the brief finds is contradicted by the evidence, not unsupported
    expect(verificationText({ status: "contradicted", withheld: [w("reason")] })).toBe(
      "Gegen den Brief geprüft: 1 Aussage(n) zurückgehalten, weil die verifizierten Belege ihnen widersprechen." + SCOPE,
    );
    expect(
      verificationText({ status: "contradicted", withheld: [w("validity_date"), w("validity_citation"), w("uncheckable")] }),
    ).toBe(
      "Gegen den Brief geprüft: 3 Aussage(n) zurückgehalten: 1 widersprechen den verifizierten Belegen, 1 belegen ihre Zitate nicht, 1 kann der Brief nicht prüfen." + SCOPE,
    );
  });
});
