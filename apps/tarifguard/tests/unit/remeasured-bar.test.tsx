import { render, screen, within } from "@testing-library/react";

import { MeasurementView } from "@/components/ai/MeasurementView";
import { MEASURED } from "@/lib/measurements";

/** The fifth bar of «Prüfung»: measured later, named as such, and shown however it came out. */
const committed = MEASURED.check.remeasured;
const shown = (kappas: [number, number, number], meets: number) => {
  MEASURED.check.remeasured = { ...committed, day: "2026-12-29", kappas, meets };
  render(<MeasurementView step="pruefung" onStep={() => undefined} />);
  const bar = within(screen.getByTestId("remeasured")).getByTestId("bar");
  return { text: bar.textContent, fill: bar.querySelector("i")! };
};
afterEach(() => {
  MEASURED.check.remeasured = committed;
});

describe("the bar measured later", () => {
  it("shows pass 1, and is dark only when all three passes meet both thresholds", () => {
    const { text, fill } = shown([0.72, 0.65, 0.61], 3);
    expect(text).toBe("gpt-6.3-astra, nachgemessen0.72");
    expect(fill.style.width).toBe("72%");
    expect(fill.className).toContain("bg-navy");
    expect(screen.getAllByTestId("limit")[0]).toHaveTextContent("Dreimal nachgemessen, als die vier Werte bekannt waren: 0.72, 0.65, 0.61.");
    expect(screen.getByTestId("measurement")).toHaveTextContent("11. Dezember 2026. Nachgemessen: 29. Dezember 2026");
  });

  it("stays light when one pass misses a threshold", () => {
    expect(shown([0.72, 0.65, 0.59], 2).fill.className).not.toContain("bg-navy");
  });

  it("shows a negative kappa as its number and an empty bar", () => {
    const { text, fill } = shown([-0.15, 0, 0.1], 0);
    expect(text).toBe("gpt-6.3-astra, nachgemessen-0.15");
    expect(fill.style.width).toBe("0%");
  });

  it("says beside the bars what they do not show: how many wrong answers neither model called wrong", () => {
    shown([0.95, 0.95, 0.95], 3);
    expect(screen.getAllByTestId("limit")[0]).toHaveTextContent(`Die ${MEASURED.check.missed.answers} falschen Antworten erkannte kein astra-Modell als falsch.`);
    expect(MEASURED.check.missed.answers).toBe(MEASURED.check.claude.author[2]);
  });

  it("changes neither the four bars of December nor the title and the tile", () => {
    shown([0.95, 0.95, 0.95], 3);
    expect(screen.getAllByTestId("bar").slice(0, 4).map((b) => b.textContent)).toEqual(["gpt-6.2-astra0.69", "gemini-4-carbon0.41", "jev-1.14.00.26", "gpt-6-luna0.13"]);
    expect(screen.getByRole("heading", { name: "Nur eines von vier Prüfmodellen urteilt ähnlich genug wie der Autor" })).toBeInTheDocument();
    expect(screen.getByTestId("tile-note-pruefung")).toHaveTextContent("1 von 4");
  });
});
