import { act, render, screen, waitFor } from "@testing-library/react";

import AllChangesPage from "@/app/change-analyst/alle-aenderungen/page";
import { SELECTIONS } from "@/lib/evidence";

/**
 * /change-analyst/alle-aenderungen?frage=<id of SELECTIONS>: the link «Ganze Antwort mit allen Belegen» of the main page
 * lands here with its question chosen, and the page asks it once, by itself. Any other value asks nothing.
 */
const KEY = "c".repeat(64);
const asked: { positions: string[] }[] = [];

beforeEach(() => {
  asked.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (url.endsWith("/comparisons"))
        return { ok: true, status: 200, json: async () => [{ comparison_key: KEY, from_edition: "2026-01-01", to_edition: "2026-07-01", current: true }] };
      if (url.endsWith("/evidence-answers")) asked.push(JSON.parse(String(init?.body)));
      return { ok: false, status: 503, json: async () => null };
    }),
  );
});
afterEach(() => {
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

const settled = () => act(() => new Promise((done) => setTimeout(done, 20)));

describe("the question in the address", () => {
  it.each(SELECTIONS.map((s) => [s.id, s.positions] as const))("%s is chosen and asked once", async (id, positions) => {
    window.history.replaceState(null, "", "/change-analyst/alle-aenderungen?frage=" + encodeURIComponent(id));
    render(<AllChangesPage />);
    await waitFor(() => expect(asked).toHaveLength(1));
    await settled();
    expect(asked).toEqual([{ comparison: KEY, positions }]);
    expect((screen.getByLabelText("Frage") as HTMLSelectElement).value).toBe(id);
  });

  it.each(["", "?frage=9999.99", "?frage="])("«%s» asks nothing", async (query) => {
    window.history.replaceState(null, "", "/change-analyst/alle-aenderungen" + query);
    render(<AllChangesPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    await settled();
    expect(asked).toEqual([]);
    expect((screen.getByLabelText("Frage") as HTMLSelectElement).value).toBe(SELECTIONS[0].id);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Alle 174 Änderungen");
  });
});
