import { act, render, screen, waitFor } from "@testing-library/react";

import { SourceViewer } from "@/components/analyst/SourceViewer";
import { type Anchor } from "@/lib/analyst";

/**
 * F05 of the review of 352d7ce: page 4 of the July 2026 commentary prints «Diese Änderungen treten
 * per 1. Juli 2026 in Kraft.» in section 2.2 and again in 2.3. The brief counts which occurrence it
 * quotes; the viewer asks the API for that one, and where the API does not find it, it shows the
 * warning and marks nothing.
 */
const SENTENCE = "Diese Änderungen treten per 1. Juli 2026 in Kraft.";
const ANCHOR: Anchor = {
  position: "6203.56",
  claim: "in_force",
  role: "commentary",
  edition: "2026-07-01",
  document_sha256: "f".repeat(64),
  kind: "commentary_pdf",
  page: 4,
  mode: "text",
  find: [SENTENCE],
  status: "verified_on_page",
  stated: null,
  text: SENTENCE,
  bag_url: null,
  occurrence: 1,
};
const BOX = { x0: 0.1, y0: 0.36, x1: 0.5, y1: 0.38 };

function pageView(found: boolean) {
  const asked: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      asked.push(url);
      const body = { sha256: ANCHOR.document_sha256, page: 4, pages: 8, width: 595, height: 842, mode: "text", found, boxes: [BOX], image: "/x.png" };
      return { ok: true, status: 200, json: async () => body };
    }),
  );
  return asked;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("SourceViewer of a text printed twice on its page", () => {
  it("asks for the occurrence the brief counted and marks what the API found", async () => {
    const asked = pageView(true);
    render(<SourceViewer anchor={ANCHOR} onClose={() => undefined} />);
    await waitFor(() => expect(screen.getAllByTestId("viewer-mark")).toHaveLength(1));
    const query = new URL(asked[0], "http://console").searchParams;
    expect([query.get("mode"), query.getAll("find"), query.get("occurrence")]).toEqual(["text", [SENTENCE], "1"]);
    expect(screen.queryByTestId("viewer-not-found")).toBeNull();
  });

  it("asks for no occurrence where the anchor names none (a row, an older brief)", async () => {
    const asked = pageView(true);
    render(<SourceViewer anchor={{ ...ANCHOR, occurrence: undefined }} onClose={() => undefined} />);
    await waitFor(() => expect(screen.getAllByTestId("viewer-mark")).toHaveLength(1));
    expect(new URL(asked[0], "http://console").searchParams.has("occurrence")).toBe(false);
  });

  it("shows the warning and no mark where the API did not find the text", async () => {
    pageView(false);
    render(<SourceViewer anchor={{ ...ANCHOR, occurrence: 5 }} onClose={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId("viewer-not-found")).toBeTruthy());
    expect(screen.getByTestId("viewer-not-found").textContent).toContain("ohne Markierung");
    expect(screen.getByTestId("viewer-image")).toBeTruthy();
    expect(screen.queryAllByTestId("viewer-mark")).toHaveLength(0);
  });
});

/**
 * A-02 of the review of 20ede78: with the drawer open, the keyboard reaches a second source of the
 * page behind it. The heading then names the second source, so nothing the first one loaded may
 * stay below it.
 */
describe("SourceViewer when a second workbook source is opened while the first is shown", () => {
  const CELL: Anchor = { ...ANCHOR, position: "4700.00", claim: "workbook", role: "official_list", kind: "full_list_xlsx", mode: "cells", page: null, find: [], text: null, occurrence: null };
  const JANUARY: Anchor = { ...CELL, edition: "2026-01-01", document_sha256: "a".repeat(64) };
  const JULY: Anchor = { ...CELL, edition: "2026-07-01", document_sha256: "b".repeat(64) };
  const row = (value: string) => ({
    ok: true,
    status: 200,
    json: async () => ({ sheet: "Deutsch", row: 1007, position: "4700.00", cells: [{ column: "TP", cell: "C1007", raw: value, contract_value: value }] }),
  });
  const refused = { ok: false, status: 409, json: async () => ({ title: "Original verändert", status: 409, detail: "Januar" }) };

  /** The API's answers in the order of the requests, each given when the test says so. */
  function requests() {
    const waiting: ((answer: unknown) => void)[] = [];
    vi.stubGlobal("fetch", vi.fn(() => new Promise((resolve) => waiting.push(resolve))));
    return async (n: number, answer: unknown) => {
      await act(async () => waiting[n](answer));
    };
  }

  it("shows no cell of the first workbook under the second one's heading", async () => {
    const respond = requests();
    const { rerender } = render(<SourceViewer anchor={JANUARY} onClose={() => undefined} />);
    await respond(0, row("21.6"));
    expect(screen.getByTestId("cell-C1007").textContent).toContain("21.6");
    rerender(<SourceViewer anchor={JULY} onClose={() => undefined} />);
    expect(screen.getByRole("heading").textContent).toContain("Fassung 1. Juli 2026");
    expect(screen.queryByTestId("cell-view")).toBeNull();
    expect(screen.getByTestId("viewer-loading")).toBeTruthy();
    await respond(1, row("16.6"));
    expect(screen.getByTestId("cell-C1007").textContent).toContain("16.6");
  });

  it.each([
    ["of another workbook", JULY],
    ["of the same row", { ...JANUARY }],
  ])("shows no error of the first source once a second one %s is opened", async (_name, second) => {
    const respond = requests();
    const { rerender } = render(<SourceViewer anchor={JANUARY} onClose={() => undefined} />);
    await respond(0, refused);
    expect(screen.getByTestId("viewer-error").textContent).toContain("Original verändert");
    rerender(<SourceViewer anchor={second} onClose={() => undefined} />);
    expect(screen.queryByTestId("viewer-error")).toBeNull();
    expect(screen.getByTestId("viewer-loading")).toBeTruthy();
    await respond(1, row("16.6"));
    expect(screen.getByTestId("cell-view")).toBeTruthy();
  });
});
