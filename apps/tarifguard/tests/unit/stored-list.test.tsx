import { readFileSync } from "node:fs";
import path from "node:path";

import { render, screen, within } from "@testing-library/react";
import { vi } from "vitest";

import StoredRunsPage from "@/app/change-analyst/gespeichert/page";
import { LIST_UNREADABLE, STATE_TEXTS } from "@/lib/stored-runs";

/**
 * The list of stored runs: a run the API reports as changed (a file differs from its pin), withheld
 * (a commentary sentence no longer approved) or unreadable stands with its fixed reason and no link;
 * a list the API cannot read, or that is not one, shows one fixed text and no row.
 */
const LIST = JSON.parse(readFileSync(path.join(process.cwd(), "tests", "fixtures", "stored-runs", "list.json"), "utf8"));

function answer(status: number, body: unknown) {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } }));
}

afterEach(() => vi.restoreAllMocks());

describe("the list of stored runs", () => {
  it("a run that is not shown stands with its fixed reason and no link", async () => {
    const list = structuredClone(LIST);
    list.runs[2] = { cell: "P03", origin: "GESPEICHERT", state: "changed", approvals_changed: false };
    list.runs[4] = { ...list.runs[4], state: "withheld" };
    answer(200, list);
    render(<StoredRunsPage />);
    const changed = await screen.findByText(STATE_TEXTS.changed);
    const row = changed.closest("tr") as HTMLElement;
    expect(row).toHaveAttribute("data-cell", "P03");
    expect(within(row).queryByTestId("stored-open")).toBeNull();
    // a run is also withheld where only a role or a bridge of its sentence changed: the text says so
    expect(STATE_TEXTS.withheld).toBe(
      "Zurückgehalten: ein Kommentarsatz dieses Laufs ist in der geltenden Freigabedatei nicht mehr so freigegeben wie am Tag des Laufs",
    );
    const withheld = screen.getByText(STATE_TEXTS.withheld).closest("tr") as HTMLElement;
    expect(withheld).toHaveAttribute("data-cell", "P05");
    expect(within(withheld).queryByTestId("stored-open")).toBeNull();
    expect(screen.getAllByTestId("stored-open")).toHaveLength(10);
  });

  it.each([
    [503, { title: "Gespeicherte Läufe nicht lesbar" }],
    [200, { schema: "stored-runs/0", runs: [] }],
  ])("a list the console cannot read (%s) shows one fixed text", async (status, body) => {
    answer(status, body);
    render(<StoredRunsPage />);
    expect(await screen.findByTestId("stored-list-failure")).toHaveTextContent(LIST_UNREADABLE);
    expect(screen.queryByTestId("stored-row")).toBeNull();
  });
});
