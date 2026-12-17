import { screen } from "@testing-library/react";

import { answered, fixture } from "./_panel";

/**
 * Issue #199, the date half: the official line of a position whose published text changed while its
 * tax points stayed names the date of the edition that carries the text. The line comes from the
 * brief alone. Expected texts are written by hand.
 */
const IMPORT = fixture("analyst-comparison");

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the date on the official line of a text-only change (#199)", () => {
  it("names the edition's date with the brief's own label", async () => {
    await answered(IMPORT.agent, { code: "6107.35" });
    expect(screen.getByTestId("official-line-6107.35").textContent).toContain("gültig ab 1. Juli 2026 (Stichtag der Fassung)");
  });
});
