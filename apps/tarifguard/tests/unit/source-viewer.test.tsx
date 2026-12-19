import { render, screen, waitFor } from "@testing-library/react";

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
