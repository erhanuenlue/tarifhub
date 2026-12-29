import { settled } from "@/components/ai/useQuestion";
import type { AgentRunResponse } from "@/lib/analyst";

import cases from "../fixtures/analyst-claude-cases.json";
import V02 from "../fixtures/stored-runs/V02.json";

const failed = (more: object) =>
  settled({ ...(structuredClone(V02.served.run) as unknown as AgentRunResponse), answer: null, searches: [], notice: null, answer_problems: null, ...more }, new Date(0));

/** A run without a draft: its words are the service's or the comparison arm's, and none of them says more than is so. */
describe("a run without a draft", () => {
  it("is booked and recorded, unless exactly that failed", () => {
    expect(failed({ outcome: "refused", detail: "locked" })).toMatchObject({
      state: "failed", title: "Keine angenommene Antwort: Kostenbücher nicht beschreibbar: kein weiterer Modellaufruf", detail: "Der Lauf ist trotzdem vollständig verbucht und aufgezeichnet.",
    });
    expect(failed({ outcome: "persistence_error", detail: "settlement_not_saved" })).toMatchObject({
      state: "failed", title: "Keine angenommene Antwort: Kostenbücher nicht beschreibbar: kein weiterer Modellaufruf", detail: "Der Lauf ist nicht vollständig verbucht und aufgezeichnet.",
    });
  });

  it("says why its books refused it, as when they refuse before it begins", () => {
    expect(failed({ outcome: "refused", detail: "admission_budget", notice: "Lauf verweigert: Kostengrenze erreicht: kein weiterer Modellaufruf." })).toMatchObject({
      state: "failed", title: "Lauf verweigert", detail: "Kostengrenze erreicht: kein weiterer Modellaufruf.",
    });
  });

  it("claims no decision when the model wrote an answer without a statement", () => {
    const run = settled(cases.empty as unknown as AgentRunResponse, new Date(0));
    expect(run).toMatchObject({ state: "failed", title: "Keine Antwort", view: { chose: "unknown", written: null } });
  });
});
