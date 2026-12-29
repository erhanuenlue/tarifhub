import { readFileSync } from "node:fs";
import path from "node:path";

import { render, screen, within } from "@testing-library/react";

import { ComparisonOverview } from "@/components/analyst/ComparisonOverview";
import { PositionCard } from "@/components/analyst/PositionCard";
import { ReasonPanel } from "@/components/analyst/ReasonPanel";
import { type ComparisonView, type PositionView } from "@/lib/analyst";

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

  it("names who has read, and counts a section once however many readings it has", () => {
    const { container, unmount } = render(<ComparisonOverview view={VIEW} selected={null} onSelect={none} />);
    expect(container.textContent).toContain("KI-Zuordnung (lokales Modell), je Status");
    expect(container.textContent).toContain("lokales Modell qwen3:4b-instruct-2507-q4_K_M, ");
    unmount();
    const local = VIEW.comparison.summary;
    const [first, second] = local.reading.sections.map((s) => s.key);
    const one = { ...local.reading.readings[0], model: "anthropic/claude-sonnet-5-6", status: "read", prompt_tokens: 1000, output_tokens: 100 };
    const reading = {
      ...local.reading,
      model: "anthropic/claude-sonnet-5-6",
      reader: { reader: "reviewed", model: "anthropic/claude-sonnet-5-6", critic_model: "anthropic/claude-sonnet-5-6" },
      readings: [{ ...one, section: first }, { ...one, section: first }, { ...one, section: second }],
    };
    const view = { ...VIEW, comparison: { ...VIEW.comparison, summary: { ...local, reading } } };
    const { container: page } = render(<ComparisonOverview view={view} selected={null} onSelect={none} />);
    expect(page.textContent).toContain("KI-Zuordnung (Claude mit Gegenleser), je Status");
    expect(page.textContent).toContain(`2 von ${local.reading.sections.length} Abschnitten`);
    expect(page.textContent).toContain(
      `Claude Sonnet 5.6 mit Gegenleser, 3 Lesungen, ${(3300).toLocaleString("de-CH")} Tokens. Die übrigen Abschnitte nennen keine Änderung.`,
    );
    expect(page.textContent).not.toContain("lokales Modell");
  });

  it("never shows a reason as named that the author judged and did not confirm", () => {
    const view = { ...VIEW, reading_judged: true };
    render(<ComparisonOverview view={view} selected={null} onSelect={none} />);
    const badge = within(screen.getByTestId("row-1006.00")).getByTestId("reason-badge");
    expect(badge.textContent).toBe("Grund nicht bestätigt");
    expect(badge.className).not.toContain("success");
    expect(within(screen.getByTestId("row-1368.00")).getByTestId("reason-badge").textContent).toBe("Grund genannt");
  });

  it("says when the comparison was built by an earlier derivation", () => {
    const view = { ...VIEW, comparison: { ...VIEW.comparison, current: false } };
    render(<ComparisonOverview view={view} selected={null} onSelect={none} />);
    expect(screen.getByTestId("comparison-outdated").textContent).toBe(
      "Vergleich aus einer früheren Auswertung: ein erneuter Import erstellt ihn mit den aktuellen Regeln (gespeicherte Lesungen werden wiederverwendet).",
    );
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
    expect(screen.getByTestId("role-reasons").textContent).toContain("Grund laut Modell");
    expect(screen.getByTestId("reason-panel").textContent).not.toContain("Grund (direkt)");
    expect(screen.queryByTestId("role-background")).toBeNull();
    expect(screen.getByTestId("linked-by").textContent).toBe(
      "der Abschnitt nennt die Position nicht; verknüpft über den Inhalt der Änderung",
    );
  });
});

describe("the count of the reasons Erhan confirmed", () => {
  const COUNT = "Geprüft am 24. Dezember 2026: Bei 10 Änderungen dieses Vergleichs hat der Autor 3 der 8 als Grund gezeigten Sätze bestätigt. " +
    "Die anderen 5 betreffen 13 Positionen und sind dort gekennzeichnet.";
  const NONE = "Für diesen Vergleich nicht geprüft.";

  // the API says for the whole stored comparison whether it holds the judged reading; an answer
  // without the field (an API of before 24 December 2026) counts as not judged
  it.each([
    [true, COUNT],
    [false, NONE],
    [undefined, NONE],
  ])("stands in both panels only beside the judged reading (%s)", (judged, text) => {
    const { unmount } = render(<ComparisonOverview view={{ ...VIEW, reading_judged: judged }} selected={null} onSelect={none} />);
    const totals = screen.getByTestId("reason-totals");
    expect(within(totals).getByTestId("reading-judged").textContent).toBe(text);
    expect(within(totals).getByTestId("reading-judged").closest(".ai-content")).not.toBeNull();
    unmount();
    const p = position("4700.00");
    render(<ReasonPanel position={p.code} reason={p.reason} judged={judged} onOpen={none} />);
    expect(within(screen.getByTestId("reason-header")).getByTestId("reading-judged").textContent).toBe(text);
  });

  // the fixture is another reading of the same edition; for these three positions it links the same changes and shows,
  // beside sentences nobody judged (S10 and S20 of 1368.00), the judged ones
  it.each([
    ["4700.00", { S8: "Vom Autor geprüft: nicht der Grund dieser Änderung", S16: "Vom Autor für diese Position nicht freigegeben" }],
    [
      "1368.00",
      {
        ...Object.fromEntries(["S4", "S8", "S9", "S13"].map((sid) => [sid, "Vom Autor geprüft: nicht der Grund dieser Änderung"])),
        S16: "Vom Autor geprüft: Grund bestätigt",
        S10: null,
        S20: null,
      },
    ],
    ["6107.35", { S2: "Vom Autor geprüft: Grund bestätigt" }],
  ])("%s: each judged sentence says what he found, directly under it, and only beside the judged reading", (code, expected) => {
    const p = position(code);
    const { unmount } = render(<ReasonPanel position={p.code} reason={p.reason} judged onOpen={none} />);
    const quotes = within(screen.getByTestId("role-reasons")).getAllByTestId("reason-quote");
    const shown = quotes.map((quote) => {
      const sid = within(quote).getByRole("button").dataset.testid!.split("-").at(-1)!;
      const mark = within(quote).queryByTestId("reason-mark");
      if (mark) expect(mark.previousElementSibling!.tagName).toBe("BLOCKQUOTE");
      return [sid, mark?.textContent ?? null];
    });
    expect(Object.fromEntries(shown)).toEqual(expected);
    expect(screen.getAllByTestId("reason-mark")).toHaveLength(Object.values(expected).filter(Boolean).length);
    unmount();
    render(<ReasonPanel position={p.code} reason={p.reason} judged={false} onOpen={none} />);
    expect(screen.queryAllByTestId("reason-mark")).toEqual([]);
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

describe("PositionCard of a brief stored by an earlier derivation", () => {
  it("shows the overwritten reason status as the model's, on the labelled AI surface", () => {
    // review of 2026-12-03 (spec axis): briefs stored before then carry the model's reason status
    // in the brief's coverage; the card must not present it as the brief's own
    const p = position("6107.35");
    const { container } = render(
      <PositionCard item={p.item} anchors={p.anchors} excerpts={p.excerpts} records={p.records} onOpen={none} stale />,
    );
    const status = screen.getByTestId("reason-status");
    expect(status.closest(".ai-content")).not.toBeNull();
    expect(status.textContent).toContain("Frühere Auswertung: dieser Status ist die KI-Zuordnung");
    expect(container.textContent).not.toContain("im Code zugeordnet, ohne Modell");
    // 2026-12-03: nor as a row of the brief's coverage table
    const rows = Array.from(screen.getByTestId("coverage").querySelectorAll("tr td:first-child")).map((td) => td.textContent);
    expect(rows).toEqual([
      "Werte vorher/nachher",
      "Werte im Kommentar",
      "Amtliche Änderung",
      "Amtliche Liste (PDF)",
      "Gültig ab",
      "Inkrafttreten laut Kommentar",
      "Seitenangaben",
    ]);
  });

  it("keeps the current brief's own reason status off the AI surface", () => {
    const p = position("6107.35");
    render(<PositionCard item={p.item} anchors={p.anchors} excerpts={p.excerpts} records={p.records} onOpen={none} />);
    const status = screen.getByTestId("reason-status");
    expect(status.closest(".ai-content")).toBeNull();
    expect(status.textContent).toContain("«811.11»");
  });
});

describe("PositionCard quote links", () => {
  it("open the quote of the edition shown, even when another edition has the same text on the same page", () => {
    // 2026-12-03: an anchor was matched by claim, page and text only
    const p = position("4700.00");
    const twins = p.anchors
      .filter((a) => a.mode === "text")
      .map((a) => ({ ...a, edition: "2025-07-01", document_sha256: "e".repeat(64) }));
    const opened: string[] = [];
    render(
      <PositionCard
        item={p.item}
        anchors={[...twins, ...p.anchors]}
        excerpts={p.excerpts}
        records={p.records}
        onOpen={(a) => opened.push(a.edition)}
      />,
    );
    const buttons = screen.getAllByRole("button", { name: /Stelle zeigen/ });
    expect(buttons.length).toBeGreaterThan(0);
    buttons.forEach((b) => b.click());
    expect(opened).toHaveLength(buttons.length);
    expect(opened.filter((e) => e === "2025-07-01")).toEqual([]);
  });
});


describe("PositionCard quote over a page break (F08)", () => {
  it("shows what the next page continues the sentence with, and opens each page at its own words", () => {
    const p = position("4700.00");
    const [first, ...rest] = p.item.commentary;
    const more = {
      passage_id: "2026-07-01/p7/s2.5/1",
      page: 7,
      page_label: "Seite 7 von 8",
      text: "• Als einziger Anbieter der Analyse ist davon auszugehen, dass das Laboratorium keine «fees for service» entrichtet.",
      page_verified: true,
      url: null,
    };
    const opened = { ...first, text: "Die Begründung dafür ist, dass die Argumente nicht zutreffen:", page: 6, continued: more };
    const own = p.anchors.find((a) => a.claim === "commentary" && a.text === first.text)!;
    const anchors = [
      ...p.anchors,
      { ...own, page: 6, text: opened.text, find: [opened.text] },
      { ...own, page: 7, text: more.text, find: [more.text] },
    ];
    const pages: number[] = [];
    render(
      <PositionCard
        item={{ ...p.item, commentary: [opened, ...rest] }}
        anchors={anchors}
        excerpts={p.excerpts}
        records={p.records}
        onOpen={(a) => pages.push(a.page ?? 0)}
      />,
    );
    const shown = screen.getByTestId("evidence-continued");
    expect(shown.textContent).toContain("Fortsetzung auf S. 7");
    expect(shown.textContent).toContain(more.text);
    expect(shown.textContent).toContain("auf der Seite geprüft");
    within(shown).getByRole("button", { name: /Stelle zeigen/ }).click();
    expect(pages).toEqual([7]);
    expect(screen.getAllByTestId("evidence-continued")).toHaveLength(1); // a closed sentence has none
  });
});

describe("PositionCard sentence printed twice on its page (F05)", () => {
  it("opens each quote at the occurrence the brief counted, not the first equal one", () => {
    const p = position("4700.00");
    const sentence = "Diese Änderungen treten per 1. Juli 2026 in Kraft.";
    const base = p.item.in_force[0] ?? p.item.commentary[0];
    const quote = (section: string, occurrence: number) => ({
      ...base,
      passage_id: `2026-07-01/p4/s${section}/1`,
      page: 4,
      section,
      match: "section",
      text: sentence,
      continued: null,
      occurrence,
    });
    const own = p.anchors.find((a) => a.kind === "commentary_pdf")!;
    const anchor = (occurrence: number) => ({ ...own, claim: "in_force", page: 4, text: sentence, find: [sentence], occurrence });
    const opened: (number | null | undefined)[] = [];
    render(
      <PositionCard
        item={{ ...p.item, in_force: [quote("2.2", 0), quote("2.3", 1)] }}
        anchors={[...p.anchors, anchor(0), anchor(1)]}
        excerpts={p.excerpts}
        records={p.records}
        onOpen={(a) => opened.push(a.occurrence)}
      />,
    );
    const section = screen.getByRole("heading", { name: /^Inkrafttreten laut Kommentar/ }).closest("section")!;
    within(section)
      .getAllByRole("button", { name: /Stelle zeigen/ })
      .forEach((button) => button.click());
    expect(opened).toEqual([0, 1]);
  });
});

describe("ReasonPanel sentences as printed", () => {
  it("shows the sentence and the title without heading rest and footnote digit, and finds the page by the stored text", () => {
    const p = position("1368.00");
    const change = p.reason.changes.find((c) => c.reasons.length)!;
    const stored = change.reasons[0];
    const quote = { ...stored, shown: "Der Satz, wie er gedruckt ist.", shown_title: "Der Titel …" };
    const opened: string[] = [];
    const reason = { ...p.reason, changes: [{ ...change, reasons: [quote] }] };
    render(<ReasonPanel position={p.code} reason={reason} onOpen={(a) => opened.push(...(a.find ?? []))} />);
    const shown = within(screen.getByTestId("role-reasons")).getByTestId("reason-quote");
    expect(shown.querySelector("blockquote")?.textContent).toBe("Der Satz, wie er gedruckt ist.");
    expect(shown.textContent).toContain("«Der Titel …»");
    within(shown).getByRole("button", { name: "Stelle zeigen" }).click();
    expect(opened).toEqual([stored.text]);
  });
});

describe("ReasonPanel validity rules (F09)", () => {
  it("shows a deadline as a deadline and the date in force as from when, as the backend labels them", () => {
    const p = position("1368.00");
    render(<ReasonPanel position="1368.00" reason={p.reason!} onOpen={none} />);
    const validity = screen.getByTestId("role-validity");
    expect(within(validity).getByText("Gültigkeit")).toBeTruthy();
    const rules = within(validity)
      .getAllByTestId("reason-quote")
      .map((q) => [q.querySelector("blockquote")!.textContent!.split(" ").slice(0, 7).join(" "), within(q).getByTestId("quote-rule").textContent]);
    expect(rules).toEqual([
      ["Der Tarif der Position 1368.00 bleibt bis", "Regel: nennt eine Frist oder Evaluation («bis 30. Juni 2028»)"],
      ["Diese Änderung tritt per 1. Juli 2026", "Regel: sagt, ab wann die Änderung gilt"],
    ]);
  });

  it("renders every rule as the backend wrote it, with no wording of its own", () => {
    for (const code of Object.keys(IMPORT.positions)) {
      const p = position(code);
      if (!p.reason) continue;
      const { unmount } = render(<ReasonPanel position={code} reason={p.reason} onOpen={none} />);
      const shown = screen.queryAllByTestId("quote-rule").map((r) => r.textContent);
      const written = p.reason.changes.flatMap((c) =>
        (["statements", "reasons", "background", "validity"] as const).flatMap((role) =>
          (c[role] ?? []).filter((q) => q.rule).map((q) => "Regel: " + q.rule),
        ),
      );
      expect(shown.sort()).toEqual(written.sort());
      unmount();
    }
  });
});
