import { readFileSync } from "node:fs";

import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import { AnswerStage } from "@/components/ai/AnswerStage";
import { commentaryPlaces, excerptOf } from "@/lib/ai-answer";
import { LIST_NOTE, ROLE_HEADINGS, type CommentaryCard, type EvidenceAnswer, type Role } from "@/lib/evidence";

// Re-read each recording so changes to a role or a place stay in one example.
function recording(id = "pair-b"): EvidenceAnswer {
  return JSON.parse(readFileSync(`tests/fixtures/evidence/real-${id}.json`, "utf8"))[0];
}

function cards(answer: EvidenceAnswer, index = 0) {
  return answer.positions[index].elements.filter((e): e is CommentaryCard => e.kind === "commentary");
}

function asRole(card: CommentaryCard, role: Role) {
  card.role = role;
  card.role_heading = ROLE_HEADINGS[role];
}

function move(card: CommentaryCard, page: number, section = card.segments[0].section) {
  const part = card.segments[0];
  Object.assign(part, { page, section, passage_id: `${part.edition}/p${page}/s${section}/1` });
  const source = commentaryPlaces(card.sources)[0];
  source.page = page;
  source.bag_url = source.bag_url?.replace(/#page=\d+$/, `#page=${page}`) ?? null;
}

const excerpt = (a: EvidenceAnswer) => excerptOf(a, a.question.positions);

function show(answer: EvidenceAnswer) {
  const onOpen = vi.fn();
  const selection = { id: "synthetic", label: "", positions: answer.question.positions };
  render(<AnswerStage answer={answer} selection={selection} onOpen={onOpen} />);
  return onOpen;
}

it("names the only position with a reason even when both positions share the date", () => {
  const a = recording();
  asRole(cards(a)[0], "grund");
  a.positions[1].elements = a.positions[1].elements.filter((e) => e.kind !== "commentary" || e.role !== "beschreibung");
  show(a);
  expect(screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent)).toEqual([
    ROLE_HEADINGS.grund + ", Position " + a.positions[0].position, ROLE_HEADINGS.inkrafttreten,
  ]);
});

it("prints one shared reason for two approvals of the same passage in the same role", () => {
  const a = recording();
  for (const i of [0, 1]) asRole(cards(a, i)[0], "grund");
  expect(excerpt(a).sentences.map((c) => [c.role, c.positions])).toEqual([
    ["grund", a.question.positions], ["inkrafttreten", a.question.positions],
  ]);
});

it("names both roles and positions separately even when their words and place agree", () => {
  const a = recording();
  asRole(cards(a)[0], "grund");
  show(a);
  expect(screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent)).toEqual([
    ROLE_HEADINGS.grund + ", Position " + a.positions[0].position,
    ROLE_HEADINGS.beschreibung + ", Position " + a.positions[1].position,
    ROLE_HEADINGS.inkrafttreten,
  ]);
});

it("uses the description for the second position even when the first has a reason", () => {
  const a = recording();
  const reason = cards(a)[0];
  asRole(reason, "grund");
  const { text, segments, sources } = cards(recording("4700.00"))[0];
  Object.assign(reason, { text, segments, sources });
  const description = cards(a, 1)[0];
  expect(excerpt(a).sentences.slice(0, 2)).toEqual([reason, description]);
});

it("leaves out history before, between and after the reasons", () => {
  const a = recording("4700.00");
  const [first, second, decision, last, date] = cards(a);
  const [before, , after] = cards(a).filter((c) => c.role === "vorgeschichte");
  move(before, 3);
  move(after, 6);
  last.text = "A reason without a list.";
  expect(excerpt(a).sentences).toEqual([first, second, decision, last, date]);
});

it("keeps the entire two-page reason and opens the corresponding marker for each button", () => {
  const a = recording("1368.00");
  a.overview!.statements = a.overview!.statements.filter((s) => s.form === "value_changed");
  const reason = cards(a).find((c) => c.role === "grund" && c.segments.length === 2)!;
  const open = show(a);
  const row = screen.getByText(reason.text).parentElement!;
  const buttons = [...row.querySelectorAll("button")];
  expect(buttons.map((button) => button.textContent)).toEqual(["Kommentar des BAG, Seite 6", "Kommentar des BAG, Seite 7"]);
  buttons.forEach((button) => fireEvent.click(button));
  expect(open.mock.calls).toEqual(reason.sources.map((source) => [source]));
});

it("keeps the existing cut-out if one of two headline approvals is a reason", () => {
  const a = recording("4700.00");
  const statement = a.overview!.statements[0];
  const reason = cards(a)[0];
  statement.approvals.push(reason.approval);
  statement.sources.push(...reason.sources);
  expect(excerpt(a)).toMatchObject({ sentences: [], proof: commentaryPlaces(statement.sources)[0] });
});

it("keeps the answer order across sections and skips intervening history", () => {
  const a = recording("4700.00");
  const [first, last, , , date] = cards(a);
  const history = cards(a).find((c) => c.role === "vorgeschichte")!;
  move(first, 4, "2.2");
  move(history, 4, "2.9");
  move(last, 4, "2.10");
  a.positions[0].elements = [last, first, date, history];
  expect(excerpt(a).sentences).toEqual([last, first, date]);
});

it("keeps each position's own link when identical reasons are printed on different pages", () => {
  const a = recording();
  const first = cards(a)[0];
  const second = cards(a, 1)[0];
  asRole(first, "grund");
  asRole(second, "grund");
  move(second, 8);
  expect(excerpt(a).sentences.filter((c) => c.role === "grund")).toEqual([first, second]);
});

it("does not replace the headline's date with the same words on another page", () => {
  const a = recording();
  move(cards(a, 1)[1], 8);
  expect(excerpt(a).sentences.filter((c) => c.role === "inkrafttreten")).toEqual([cards(a)[1]]);
});

it("does not pull in unrelated history just because it repeats the headline's date", () => {
  const a = recording();
  asRole(cards(a, 1)[1], "vorgeschichte");
  expect(excerpt(a).sentences.map((c) => c.role)).toEqual(["beschreibung", "inkrafttreten"]);
});

it.each(["1374.00", "1474.10"])("distinguishes separate targets on the same page for %s", (id) => {
  const a: EvidenceAnswer = JSON.parse(readFileSync(`tests/fixtures/evidence/changed-${id}.json`, "utf8"))[0];
  const card = cards(a).find((c) => c.sources.length === 2)!;
  const open = show(a);
  const row = screen.getAllByTestId("answer-sentence").find((r) => r.textContent?.startsWith(card.text))!;
  const buttons = [...row.querySelectorAll("button")];
  expect(new Set(buttons.map((b) => b.textContent)).size).toBe(2);
  buttons.forEach((button) => fireEvent.click(button));
  expect(open.mock.calls).toEqual(card.sources.map((source) => [source]));
});

it("marks the footnote separately without changing the approved quotation", () => {
  const a: EvidenceAnswer = JSON.parse(readFileSync("tests/fixtures/evidence/changed-1374.00.json", "utf8"))[0];
  const card = cards(a).find((c) => c.segments.some((s) => s.passage_id.endsWith("/fn3")))!;
  show(a);
  const note = screen.getByRole("doc-footnote");
  expect(note.textContent).toBe(card.sources[1].find[0]);
  expect(note.closest('[data-testid="answer-sentence-text"]')?.textContent).toBe(card.text);
  expect(note.closest('[data-testid="answer-sentence"]')?.querySelectorAll("button")[1].textContent).toContain("[3]");
});

it.each([
  ["second only", "Other. • Name here. Still here. • Another.", "Name here. Still here."],
  ["two of three", "Name here. • Other. • Also Name.", "Name here. • Also Name."],
  ["all", "Name here. • Also Name.", "Name here. • Also Name."],
  ["none", "Other. • Another.", null],
] as const)("uses the trimmed name in the points only: %s", (_, points, selected) => {
  const a = recording("4700.00");
  const [first, second, decision, list, date] = cards(a);
  list.bridges[0].text = "  Name  ";
  list.text = "Name in the introduction: • " + points;
  const expected = selected ? ["Name in the introduction: • " + selected, first.text, second.text, decision.text, date.text]
    : [first.text, second.text, decision.text, list.text, date.text];
  expect(excerpt(a).sentences.map((c) => c.text)).toEqual(expected);
  show(a);
  const partial = selected && selected !== points;
  expect(!!screen.queryByText(/^Aus einer Aufzählung/)).toBe(!!partial);
  expect(!!screen.queryByText(LIST_NOTE)).toBe(!partial);
});

it("uses the number for kind a and ignores neighbouring text, blank names and another position's bridge", () => {
  const a = recording("4700.00");
  const list = cards(a)[3];
  const [b] = list.bridges;
  list.bridges = [
    { ...b, kind: "a", text: null }, { ...b, kind: "d", text: "Other" },
    { ...b, text: " " }, { ...b, position: "1745.00", text: "Another" },
  ];
  list.text = "Reasons: • Other. • 4700.00 applies. • Another.";
  expect(excerpt(a).sentences[0].text).toBe("Reasons: • 4700.00 applies.");
});

it("selects points separately before combining identical quotations for a pair", () => {
  const a = recording();
  for (const i of [0, 1]) {
    const list = cards(a, i)[0];
    asRole(list, "grund");
    list.text = "Reasons: • For 1012.00. • For 1745.00. • Neither.";
  }
  expect(excerpt(a).sentences.slice(0, 2).map((c) => [c.positions, c.text])).toEqual([
    [["1012.00"], "Reasons: • For 1012.00."], [["1745.00"], "Reasons: • For 1745.00."],
  ]);
  for (const i of [0, 1]) cards(a, i)[0].text = "Reasons: • For 1012.00 and 1745.00. • Neither.";
  const shared = excerpt(a).sentences.filter((c) => c.role === "grund");
  expect(shared).toHaveLength(1);
  expect(shared[0].positions).toEqual(a.question.positions);
  expect(shared[0].text).toBe("Reasons: • For 1012.00 and 1745.00.");
});

it("keeps a second list with no matching point whole after the leading list", () => {
  const a = recording("4700.00");
  const [other, second, decision, list, date] = cards(a);
  other.text = "Other reasons: • One. • Two.";
  list.text = "Reasons: • Auftragstaxe. • Another.";
  expect(excerpt(a).sentences.map((c) => c.text)).toEqual(["Reasons: • Auftragstaxe.", other.text, second.text, decision.text, date.text]);
  show(a);
  expect(screen.getByText(LIST_NOTE)).toBeInTheDocument();
  expect(screen.getAllByText(/^Aus einer Aufzählung/)).toHaveLength(1);
});
