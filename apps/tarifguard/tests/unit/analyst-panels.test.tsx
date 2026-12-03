import { readFileSync } from "node:fs";
import path from "node:path";

import { render, screen, within } from "@testing-library/react";

import { ComparisonOverview } from "@/components/analyst/ComparisonOverview";
import { PositionCard } from "@/components/analyst/PositionCard";
import { ReasonPanel } from "@/components/analyst/ReasonPanel";
import { type ComparisonView, OUTDATED_NOTICE, type PositionView } from "@/lib/analyst";

/**
 * The Change Analyst's panels over the mocked API's fixture (a real import of July 2026, replayed
 * through the current code): the model's assignments sit on the labelled AI surface, the
 * deterministic brief stays apart, and payloads stored before 2026-12-03 still render. Expected
 * texts are the decided labels (Erhan's decision of 2026-12-03), never computed by the code under test.
 */
const IMPORT = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-comparison.json"), "utf8"));
const VIEW = IMPORT.view as ComparisonView;
const position = (code: string) => IMPORT.positions[code] as PositionView;
const RAW = /\b(documented|described|not_found|conflicting|mixed)\b/;
const none = () => undefined;

describe("ComparisonOverview", () => {
  it("labels every reason status of the list and the totals as AI output", () => {
    const { container } = render(<ComparisonOverview view={VIEW} selected={null} onSelect={none} />);
    const badges = Array.from(container.querySelectorAll('[data-testid="reason-badge"]'));
    const totals = screen.getByTestId("reason-totals");
    expect(within(totals).getAllByTestId("reason-badge")).toHaveLength(6);
    expect(badges.length).toBe(174 + 6);
    expect(badges.filter((b) => !b.closest(".ai-content"))).toEqual([]);
    expect(within(totals).getByText(/KI-Zuordnung/)).toBeTruthy();
    expect(screen.getByTestId("row-6500.56").textContent).toContain("gemischt: 1 Grund genannt · 1 beschrieben");
    expect(screen.getByTestId("row-1474.10").textContent).toContain("beschrieben, Grund nicht genannt");
    expect(screen.getByTestId("row-1474.10").textContent).toContain("2 Änderungen");
    expect(container.textContent).not.toMatch(RAW);
    expect(screen.queryByTestId("comparison-outdated")).toBeNull();
  });

  it("offers every reason status in the filter, on the labelled AI surface", () => {
    render(<ComparisonOverview view={VIEW} selected={null} onSelect={none} />);
    const filter = screen.getByLabelText("Filter Begründung");
    expect(filter.closest(".ai-content")).not.toBeNull();
    const options = Array.from(filter.querySelectorAll("option")).map((o) => o.textContent);
    expect(options).toEqual([
      "alle",
      "Grund genannt (160)",
      "beschrieben, Grund nicht genannt (12)",
      "nicht im Kommentar gefunden (1)",
      "widersprüchlich (0)",
      "nicht gelesen (0)",
      "gemischt (1)",
    ]);
  });

  it("says when the comparison was built by an earlier derivation", () => {
    const view = { ...VIEW, comparison: { ...VIEW.comparison, current: false } };
    render(<ComparisonOverview view={view} selected={null} onSelect={none} />);
    expect(screen.getByTestId("comparison-outdated").textContent).toBe(OUTDATED_NOTICE);
  });
});

describe("ReasonPanel", () => {
  it("keeps its header, badge and roles on one labelled AI surface", () => {
    const p = position("1474.10");
    const { container } = render(<ReasonPanel position={p.code} reason={p.reason} onOpen={none} />);
    expect(container.querySelectorAll(".ai-content")).toHaveLength(1);
    const header = screen.getByTestId("reason-header");
    expect(header.closest(".ai-content")).not.toBeNull();
    expect(within(header).getByTestId("reason-badge").textContent).toBe("beschrieben, Grund nicht genannt");
    expect(within(header).getByTestId("reason-counts").textContent).toBe("2 Änderungen: 2 beschrieben, Grund nicht genannt");
    const change = screen.getAllByTestId("reason-change").find((c) => c.textContent?.includes("Spalte Kumulierbarkeit"))!;
    expect(within(change).getByTestId("role-statements").textContent).toContain("Beschreibt die Änderung");
    expect(within(change).getByTestId("role-statements").textContent).toContain("Sie ist auch nicht mit der Position 1474.10");
    expect(within(change).getByTestId("linked-by").textContent).toBe(
      "der Satz nennt die Position; die geänderte Nummer «1779.00» steht im Satz davor",
    );
    expect(within(change).queryByTestId("role-reasons")).toBeNull();
    expect(container.textContent).not.toMatch(RAW);
  });

  it("renders a reading stored before the counts and the background and validity lists", () => {
    const old = {
      status: "documented",
      changes: [
        {
          gid: "G22",
          kind: "text",
          label: "Spalte Limitationen",
          status: "documented",
          reasons: [position("6107.35").reason.changes[0].reasons[0]],
          statements: [],
          linked_by: "content" as const,
          detail: "der Kommentar nennt einen Grund",
        },
      ],
    };
    render(<ReasonPanel position="6107.35" reason={old} onOpen={none} />);
    expect(screen.getByTestId("reason-counts").textContent).toBe("1 Änderung: 1 Grund genannt");
    expect(screen.getByTestId("role-reasons").textContent).toContain("Grund (direkt)");
    expect(screen.queryByTestId("role-background")).toBeNull();
    expect(screen.getByTestId("linked-by").textContent).toBe(
      "der Abschnitt nennt die Position nicht; verknüpft über den Inhalt der Änderung",
    );
  });
});

describe("PositionCard", () => {
  it("shows the sentence that carries 6107.35's change by its content, apart from the model's reading", () => {
    const p = position("6107.35");
    const { container } = render(
      <PositionCard item={p.item} anchors={p.anchors} excerpts={p.excerpts} records={p.records} onOpen={none} />,
    );
    expect(container.querySelector(".ai-content")).toBeNull();
    expect(screen.getByTestId("no-commentary").textContent).toContain(
      "Kein Satz des Kommentars nennt diese Position mit Nummer oder Bezeichnung.",
    );
    expect(screen.getByTestId("no-commentary").textContent).toContain("über ihren Inhalt");
    const content = screen.getByTestId("content-evidence");
    expect(content.textContent).toContain("In einigen Positionen fehlte in der deutschen Fassung die Ziffer 8");
    expect(content.textContent).toContain("beschreibt die Änderung über ihren Inhalt («811.11»), nennt die Position nicht");
    expect(within(content).getByRole("button", { name: "Stelle zeigen" })).toBeTruthy();
  });

  it("renders a brief stored before the content sentences", () => {
    const p = position("6107.35");
    const item = { ...p.item };
    delete (item as { content?: unknown }).content;
    render(<PositionCard item={item} anchors={p.anchors} excerpts={p.excerpts} records={p.records} onOpen={none} />);
    expect(screen.getByTestId("no-commentary").textContent).toBe(
      "Kein Satz des Kommentars nennt diese Position mit Nummer oder Bezeichnung.",
    );
    expect(screen.queryByTestId("content-evidence")).toBeNull();
  });
});
