import { render, screen } from "@testing-library/react";

import ChangeAnalystPage from "@/app/change-analyst/vergleichsarm/page";

/**
 * Issue #157: a native API started without TARIFHUB_ANALYST_STORE_URL answers 503 "Speicher nicht
 * eingerichtet" on every stored resource. The page names that problem in the import panel's error
 * box, so the user can fix the cause, and offers no import it cannot start. The problem texts are
 * the API's own (analyst_api._store), copied by hand.
 */
const STORE_MISSING = {
  type: "about:blank",
  title: "Speicher nicht eingerichtet",
  status: 503,
  detail: "set TARIFHUB_ANALYST_STORE_URL or the TARIFHUB_ANALYST_PG_* settings",
};

const EDITIONS = {
  manifest_sha256: "0".repeat(64),
  editions: [
    { effective_date: "2026-01-01", documents: [], stored: true, positions: 1520 },
    { effective_date: "2026-07-01", documents: [], stored: false, positions: 0 },
  ],
};

type Answer = { status: number; body: unknown };

function api(routes: Record<string, Answer>) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const found = routes[url] ?? { status: 404, body: { title: "Nicht gefunden", status: 404, detail: url } };
      return { ok: found.status < 400, status: found.status, json: async () => found.body };
    }),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the change analyst page without a store", () => {
  it("names the store problem of the import job in the import panel and offers no import", async () => {
    api({
      "/api/analyst/editions": { status: 200, body: EDITIONS },
      "/api/analyst/comparisons": { status: 503, body: STORE_MISSING },
      "/api/analyst/imports/latest": { status: 503, body: STORE_MISSING },
    });
    render(<ChangeAnalystPage />);
    const box = await screen.findByTestId("import-error");
    expect(box.textContent).toContain("Speicher nicht eingerichtet");
    expect(box.textContent).toContain("set TARIFHUB_ANALYST_STORE_URL or the TARIFHUB_ANALYST_PG_* settings");
    expect(await screen.findByTestId("edition-2026-07-01")).toBeTruthy();
    expect(screen.queryByTestId("import-start")).toBeNull();
    expect(screen.queryByTestId("import-again")).toBeNull();
  });

  it("names a failed editions request in the import panel and offers no import", async () => {
    api({
      "/api/analyst/editions": { status: 503, body: STORE_MISSING },
      "/api/analyst/comparisons": { status: 503, body: STORE_MISSING },
      "/api/analyst/imports/latest": { status: 404, body: { title: "Kein Import", status: 404, detail: "" } },
    });
    render(<ChangeAnalystPage />);
    const box = await screen.findByTestId("import-error");
    expect(box.textContent).toContain("Speicher nicht eingerichtet");
    expect(box.textContent).toContain("set TARIFHUB_ANALYST_STORE_URL or the TARIFHUB_ANALYST_PG_* settings");
    expect(screen.queryByTestId("import-start")).toBeNull();
  });

  it("names an unreachable API (the proxy's 502) and still offers the next edition", async () => {
    const unreachable = { title: "Analyst-Dienst nicht erreichbar", status: 502, detail: "fetch failed" };
    api({
      "/api/analyst/editions": { status: 200, body: EDITIONS },
      "/api/analyst/comparisons": { status: 200, body: [] },
      "/api/analyst/imports/latest": { status: 502, body: unreachable },
    });
    render(<ChangeAnalystPage />);
    expect((await screen.findByTestId("import-error")).textContent).toContain("Analyst-Dienst nicht erreichbar");
    expect(screen.getByTestId("import-start")).toBeTruthy();
  });

  it("still offers the next edition when the store answers", async () => {
    api({
      "/api/analyst/editions": { status: 200, body: EDITIONS },
      "/api/analyst/comparisons": { status: 200, body: [] },
      "/api/analyst/imports/latest": { status: 404, body: { title: "Kein Import", status: 404, detail: "" } },
    });
    render(<ChangeAnalystPage />);
    expect((await screen.findByTestId("import-start")).textContent).toContain("importieren");
    expect(screen.queryByTestId("import-error")).toBeNull();
  });
});
