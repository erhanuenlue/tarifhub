import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import ChangeAnalystPage from "@/app/change-analyst/vergleichsarm/page";

/**
 * The demo questions are pairs (4700.00 with 1368.00, 1012.00 with 1745.00): in the stored
 * comparison, the drawer of one position asks the agent about it together with a second position
 * of the same comparison, whose brief the page loads (Z2 of the review of 352d7ce). The comparison
 * and its briefs are the committed capture of the July 2026 import (analyst-comparison.json).
 */
const IMPORT = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-comparison.json"), "utf8"));
const KEY: string = IMPORT.view.comparison.comparison_key;
const BASE = "/api/analyst/comparisons/" + KEY;

/** The fake API; a route named in `held` answers only once `release()` is called. */
function api(held?: string) {
  const posted: { positions: string[]; comparison?: string }[] = [];
  let release = () => {};
  const gate = new Promise<void>((resolve) => (release = resolve));
  const routes: Record<string, { status: number; body: unknown }> = {
    "/api/analyst/editions": { status: 200, body: IMPORT.editions_after },
    "/api/analyst/comparisons": { status: 200, body: [{ ...IMPORT.view.comparison, created_at: "2026-12-02T10:00:00+00:00", job_id: "imp-1" }] },
    "/api/analyst/imports/latest": { status: 404, body: { title: "Kein Import", status: 404, detail: "" } },
    [BASE]: { status: 200, body: IMPORT.view },
    [BASE + "/positions/4700.00"]: { status: 200, body: IMPORT.positions["4700.00"] },
    [BASE + "/positions/1368.00"]: { status: 200, body: IMPORT.positions["1368.00"] },
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (url === "/api/analyst/agent-runs") {
        posted.push(JSON.parse(String(init?.body)));
        const refused = { title: "Lauf verweigert", status: 409, detail: "the test asks for no answer" };
        return { ok: false, status: 409, json: async () => refused };
      }
      if (url === held) await gate;
      const found = routes[url] ?? { status: 404, body: { title: "Nicht gefunden", status: 404, detail: url } };
      return { ok: found.status < 400, status: found.status, json: async () => found.body };
    }),
  );
  return Object.assign(posted, { release: () => release() });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

async function open4700() {
  render(<ChangeAnalystPage />);
  fireEvent.click(await screen.findByTestId("row-4700.00"));
  await screen.findByTestId("ask-with");
}

describe("asking about a pair in the stored comparison", () => {
  it("sends both positions of the comparison once the second one's brief is loaded", async () => {
    const posted = api();
    await open4700();
    fireEvent.change(screen.getByTestId("ask-with-input"), { target: { value: "1368.00" } });
    expect((await screen.findByTestId("ask-with-loaded")).textContent).toContain("1368.00");
    fireEvent.click(screen.getByTestId("agent-start"));
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]).toMatchObject({ positions: ["4700.00", "1368.00"], comparison: KEY });
  });

  it("starts no run while the second position's brief is loading, and asks about both once it is there", async () => {
    const posted = api(BASE + "/positions/1368.00");
    await open4700();
    fireEvent.change(screen.getByTestId("ask-with-input"), { target: { value: "1368.00" } });
    const start = await screen.findByTestId("agent-start");
    await waitFor(() => expect(start).toBeDisabled());
    expect(screen.getByTestId("agent-waiting").textContent).toContain("1368.00");
    fireEvent.click(start);
    expect(posted).toHaveLength(0); // a run about 4700.00 alone would be asked and then dropped
    posted.release();
    expect((await screen.findByTestId("ask-with-loaded")).textContent).toContain("1368.00");
    await waitFor(() => expect(screen.getByTestId("agent-start")).toBeEnabled());
    fireEvent.click(screen.getByTestId("agent-start"));
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]).toMatchObject({ positions: ["4700.00", "1368.00"], comparison: KEY });
  });

  it("asks about the open position alone where the second is not in the comparison", async () => {
    const posted = api();
    await open4700();
    fireEvent.change(screen.getByTestId("ask-with-input"), { target: { value: "9999.99" } });
    expect((await screen.findByTestId("ask-with-problem")).textContent).toBe("Diese Position steht nicht in diesem Vergleich.");
    expect(screen.queryByTestId("ask-with-loaded")).toBeNull();
    fireEvent.click(screen.getByTestId("agent-start"));
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0].positions).toEqual(["4700.00"]);
  });
});
