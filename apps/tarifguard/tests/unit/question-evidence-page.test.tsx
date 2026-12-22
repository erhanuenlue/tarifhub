import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";

import ChangeAnalystPage from "@/app/change-analyst/vergleichsarm/page";
import { type AgentRunResponse } from "@/lib/analyst";

/**
 * The page shows the deterministic evidence of a pair's question once the second brief is loaded,
 * and only for positions whose change is a published text (pair B); the drawer of a single position
 * and the pair A view stay as they were. The comparison is the committed capture of the July 2026
 * import (analyst-comparison.json); the briefs of both pairs and pair B's LIVE run are those of the
 * demo fixture (analyst-demo.json, read from the real API).
 */
const IMPORT = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-comparison.json"), "utf8"));
const DEMO = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-demo.json"), "utf8"));
const KEY: string = IMPORT.view.comparison.comparison_key;
const BASE = "/api/analyst/comparisons/" + KEY;
const PAIR_B = DEMO.runs["live_1012.00_1745.00"].response as AgentRunResponse;

function api() {
  const routes: Record<string, unknown> = {
    "/api/analyst/editions": IMPORT.editions_after,
    "/api/analyst/comparisons": [{ ...IMPORT.view.comparison, created_at: "2026-12-02T10:00:00+00:00", job_id: "imp-1" }],
    [BASE]: IMPORT.view,
  };
  for (const code of ["1012.00", "1745.00", "4700.00", "1368.00"]) routes[BASE + "/positions/" + code] = DEMO.positions[code];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url === "/api/analyst/agent-runs") return { ok: true, status: 200, json: async () => PAIR_B };
      const body = routes[url];
      if (body === undefined) return { ok: false, status: 404, json: async () => ({ title: "Nicht gefunden", status: 404, detail: url }) };
      return { ok: true, status: 200, json: async () => body };
    }),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

async function open(code: string, partner?: string) {
  render(<ChangeAnalystPage />);
  fireEvent.click(await screen.findByTestId("row-" + code));
  await screen.findByTestId("ask-with");
  if (partner) {
    fireEvent.change(screen.getByTestId("ask-with-input"), { target: { value: partner } });
    expect((await screen.findByTestId("ask-with-loaded")).textContent).toContain(partner);
  }
}

describe("the question's evidence on the page", () => {
  it("is absent from the drawer of a single position", async () => {
    api();
    await open("1012.00");
    expect(screen.getByTestId("position-1012.00")).toBeTruthy();
    expect(screen.queryByTestId("question-evidence")).toBeNull();
  });

  it("shows both positions of pair B once the second brief is loaded, and the answer's official lines point to it", async () => {
    api();
    await open("1012.00", "1745.00");
    const block = await screen.findByTestId("question-evidence");
    expect(within(block).getByTestId("question-evidence-1012.00")).toBeTruthy();
    expect(within(block).getByTestId("question-evidence-1745.00")).toBeTruthy();
    fireEvent.click(screen.getByTestId("agent-start"));
    await screen.findByTestId("agent-run");
    for (const [code, page] of [["1012.00", 5], ["1745.00", 19]] as const) {
      expect(screen.getByTestId("official-line-" + code).textContent).toBe(
        `Position ${code}:Taxpunkte unverändert; veröffentlichter Text geändert (Bemerkungen), Wortlaut vorher und nachher oben unter «Belege der Frage»; gültig ab 1. Juli 2026 (Stichtag der Fassung)Änderungsdokument S. ${page} öffnen`,
      );
    }
  });

  it.each([
    ["1012.00", "4700.00", false],
    ["4700.00", "1012.00", true],
  ])("with the card of %s open and %s asked with it, the answer points to «Offene Punkte» only where the page has them (A-07)", async (code, partner, there) => {
    api();
    await open(code, partner);
    fireEvent.click(screen.getByTestId("agent-start"));
    await screen.findByTestId("agent-run");
    expect(screen.queryAllByTestId("open-points")).toHaveLength(there ? 1 : 0);
    const note = screen.getByTestId("agent-missing-evidence").textContent;
    expect(note).toMatch(/^5 Hinweise des Modells auf fehlende Belege wurden nicht übernommen\./);
    expect(note?.includes("«Offene Punkte»")).toBe(there);
  });

  it("is absent for pair A, whose official lines stay as they were", async () => {
    api();
    await open("4700.00", "1368.00");
    await waitFor(() => expect(screen.getByTestId("agent-start")).toBeEnabled());
    expect(screen.queryByTestId("question-evidence")).toBeNull();
  });
});
