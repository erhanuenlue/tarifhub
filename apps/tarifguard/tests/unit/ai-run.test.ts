import { readFileSync } from "node:fs";
import path from "node:path";

import { firstStatement, inDocumentOrder, linesOf, names, passagesOf, reasonGap, runFromResponse, runFromSteps, shownWithFound, whyRead } from "@/lib/ai-run";
import type { AgentRunResponse } from "@/lib/analyst";
import { parseEvidenceAnswer } from "@/lib/evidence";
import { parseProgress, type ProgressStep } from "@/lib/run-progress";

import SOURCE_LINES from "../fixtures/analyst-source-lines.json";
import V01 from "../fixtures/stored-runs/V01.json";
import V02 from "../fixtures/stored-runs/V02.json";
import { LIVE_RUNS, liveRun } from "../mock-live.mjs";

const RUN = V02.served.run as unknown as AgentRunResponse;
const PAIR = ["4700.00", "1368.00"];
const LINES = SOURCE_LINES.lines;
const timed = (steps: object[]) => steps.map((s, i) => ({ at_ms: i * 100, ...s })) as ProgressStep[];

describe("the passages of a run", () => {
  it("stand in the order of the document, footnotes behind the text of their section", () => {
    const ids = ["2026-07-01/p10/s3/1", "2026-07-01/p6/s2.5/fn4", "2026-07-01/p6/s2.10/1", "2026-07-01/p6/s2.5/2", "2026-07-01/p4/s2.4/10", "2026-07-01/p4/s2.4/9"];
    expect(inDocumentOrder(ids.map((passage_id) => ({ passage_id }))).map((p) => p.passage_id)).toEqual([ids[5], ids[4], ids[3], ids[1], ids[2], ids[0]]);
  });

  it("of V02 are first the start passages, then what the model's search found", () => {
    const view = runFromResponse(RUN);
    expect(view.start!.map((p) => p.passage_id.slice(11))).toEqual(["p5/s2.4/3", "p6/s2.5/2", "p6/s2.5/3", "p6/s2.5/5", "p7/s2.5/1"]);
    expect(view.found.map((p) => p.passage_id.slice(11))).toEqual(["p4/s2.4/1", "p4/s2.4/2", "p4/s2.4/3", "p5/s2.4/2", "p6/s2.5/4"]);
    expect(passagesOf(view)).toHaveLength(10);
  });

  it("each have one true reason: how they came first, then what stands in their own text", () => {
    const view = runFromResponse(RUN);
    expect(view.start!.map((p) => whyRead(p, PAIR, []))).toEqual(["nennt das Datum", "nennt beide Positionen", "nennt 1368.00", "nennt beide Positionen", "nennt das Datum"]);
    expect(whyRead(view.found[0], PAIR, [])).toBe("gefunden mit den Suchwörtern des Modells");
    const passage = { ...view.start![0], text: "Ein Satz ohne Nummer." };
    expect(whyRead({ ...passage, how: "validity" }, PAIR, [])).toBe("gehört zur Änderung"); // no date in its text: not said
    expect(whyRead({ ...passage, how: "continuation" }, PAIR, [])).toBe("Fortsetzung der Seite davor");
    expect(whyRead({ ...passage, how: "brief" }, PAIR, [])).toBe("gehört zur Änderung");
    expect(whyRead({ ...passage, how: "initial" }, PAIR, [])).toBe("ähnlich wie die Frage");
    expect(whyRead({ ...passage, how: "initial", text: "Die Position 1368.00 steigt." }, PAIR, [])).toBe("nennt 1368.00");
    expect(whyRead({ ...passage, how: "followup" }, PAIR, [{ position: "1368.00", passages: [passage.passage_id] }])).toBe("nachgesucht für 1368.00");
  });

  it("name a position only as a number of its own", () => {
    expect(names("Position 1368.00.", "1368.00")).toBe(true);
    for (const text of ["11368.00", "1368.001", "1.1368.00", "1368,00"]) expect(names(text, "1368.00"), text).toBe(false);
  });
});

describe("the picture after the gate", () => {
  it("has one line per citation of a released statement and none for a withheld one", () => {
    const view = runFromResponse(RUN);
    expect(linesOf(view)).toHaveLength(RUN.answer!.claims.flatMap((c) => c.citations).length);
    const released = new Set(RUN.answer!.claims.map((c) => c.index + 1));
    expect(linesOf(view).every((l) => released.has(l.statement))).toBe(true);
    expect(view.statements!.filter((s) => !s.released).map((s) => [s.number, "text" in s, "sources" in s])).toEqual([[3, false, false], [9, false, false], [11, false, false]]);
    expect(shownWithFound(view)).toEqual({ shown: 12, withFound: 5 });
  });

  it("opens on the first released statement that names every position, else the first released, else the first withheld", () => {
    const view = runFromResponse(RUN);
    expect(firstStatement(view.statements!, PAIR)).toBe(13);
    expect(firstStatement(view.statements!, ["9999.00"])).toBe(1);
    expect(firstStatement(view.statements!.filter((s) => !s.released), PAIR)).toBe(3);
    expect(firstStatement([], PAIR)).toBeNull();
  });

  it("shows no released statement whose place it cannot open", () => {
    const lost = structuredClone(RUN);
    lost.answer!.claims[2].citations = ["2026-07-01/p9/s9/9"];
    const third = runFromResponse(lost).statements![3];
    expect(third).toEqual({ number: 4, released: false, reason: "Die Prüfung konnte für die Aussage keinen prüfbaren Quellenort feststellen" });
  });
});

describe("the service's lines about the cited section", () => {
  const RELEASED = [1, 2, 4, 5, 6, 7, 8, 10, 12, 13, 14, 15];

  it("stand on their own statement, word for word, and never on a withheld one", () => {
    const run = liveRun("v02", V02, LINES).response!;
    const view = runFromResponse({ ...run, position_links: [...run.position_links!, { index: 2, lines: run.position_links![0].lines }] });
    const said = view.statements!.flatMap((s) => (s.released && s.links.length ? [[s.number, s.links]] : []));
    expect(said).toEqual(run.position_links!.map((l) => [l.index + 1, l.lines.map((line) => line.text)]));
    expect(said.map(([number]) => number)).toEqual(RELEASED);
    expect(view.statements![2]).toEqual({ number: 3, released: false, reason: expect.any(String) });
  });

  it("are none in a stored run, which was given none", () => {
    expect(RUN).not.toHaveProperty("position_links");
    expect(runFromResponse(RUN).statements!.flatMap((s) => (s.released ? [s.links] : []))).toEqual(RELEASED.map(() => []));
  });
});

describe("what the model decided", () => {
  const of = (change: (run: AgentRunResponse) => void) => {
    const run = structuredClone(RUN);
    change(run);
    return runFromResponse(run).chose;
  };
  const without = (stop: string | null, more: Partial<AgentRunResponse> = {}) => (run: AgentRunResponse) =>
    Object.assign(run, { answer: null, searches: [], calls: [{ ...run.calls[0], stop_reason: stop }] }, more);

  it("is told only when it searched or wrote; a run that never asked it, or never heard back, says so", () => {
    expect(of(() => {})).toBe("chose");
    expect(of(without("end_turn"))).toBe("unknown"); // it ended without a draft: what it wrote, if anything, was none
    expect(of(without("max_tokens"))).toBe("unknown");
    expect(of(without(null))).toBe("unknown");
    expect(of(without(null, { calls: [] }))).toBe("not asked");
    for (const [name, chose] of [["uncalled", "not asked"], ["silent", "unknown"], ["fails", "chose"]])
      expect(runFromSteps(timed(liveRun(name, V02, LINES).steps)).chose, name).toBe(chose);
  });
});

describe("a run that still goes on", () => {
  it.each(LIVE_RUNS.filter((n) => n !== "refused"))("«%s»: its steps tell the passages, searches and counts of its response, and nothing of a statement", (name) => {
    const { steps, response } = liveRun(name, V02, LINES);
    const told = runFromSteps(timed(steps));
    const over = runFromResponse(response as AgentRunResponse);
    const same = ({ start, found, searches, couldSearch, attempts, written }: typeof told) => ({
      start: start?.map((p) => p.passage_id), found: found.map((p) => p.passage_id), searches, couldSearch, attempts, written,
    });
    if (response!.outcome === "answer") expect(same(told)).toEqual(same(over));
    for (let n = 0; n <= steps.length; n++) {
      const view = runFromSteps(timed(steps.slice(0, n)));
      expect(view.statements).toBeNull();
      expect(linesOf(view)).toEqual([]);
    }
  });

  it("says «liest …» while the model may still search, and «schreibt …» only when no search is left", () => {
    const steps = timed(liveRun("two-searches", V02, LINES).steps);
    const at = (n: number) => runFromSteps(steps.slice(0, n)).running;
    expect(steps.slice(0, 7).map((s) => s.step)).toEqual(["start", "call", "search", "call", "search", "call", "written"]);
    expect([0, 1, 2, 3, 4, 5, 6, 7].map(at)).toEqual(["suche", "agent", "agent", "agent", "agent", "agent", "entwurf", "pruefung"]);
  });

  it("is refused whole when a step holds anything the server may not say", () => {
    const steps = timed(liveRun("v02", V02, LINES).steps);
    expect(parseProgress({ elapsed_ms: 5, steps })).not.toBeNull();
    expect(parseProgress({ elapsed_ms: 5, steps: [...steps, { step: "written", at_ms: 9, statements: 2, text: "Ein Satz." }] })).toBeNull();
    expect(parseProgress({ elapsed_ms: 5, steps: [{ step: "verdict", at_ms: 1 }] })).toBeNull();
    expect(parseProgress({ elapsed_ms: 5, steps, total: 27 })).toBeNull();
  });
});

/** Counted by code against the reasons the author approved: a lower bound, never a word on a complete draft. */
describe("the approved reasons a draft leaves open", () => {
  const recorded = (id: string) => parseEvidenceAnswer(JSON.parse(readFileSync(path.join(__dirname, `../fixtures/evidence/real-${id}.json`), "utf8"))[0])!;
  const pair = recorded("pair-a");
  const claude = runFromResponse(RUN).statements!;
  const local = runFromResponse(V01.served.run as unknown as AgentRunResponse).statements!;
  /** a shown statement that cites these passages, with the words the card of the commentary has for them */
  const cards = pair.positions.flatMap((b) => b.elements).flatMap((e) => (e.kind === "commentary" ? [e] : []));
  const wordsAt = (id: string) => cards.filter((c) => c.segments.some((s) => s.passage_id === id)).map((c) => c.text).join(" ");
  const citing = (...ids: string[]) => ({ ...claude.find((s) => s.released)!, amendment: null, sources: ids.map((id) => ({ ...passagesOf(runFromResponse(RUN))[0], passage_id: "2026-07-01/" + id, text: wordsAt("2026-07-01/" + id) })) }) as (typeof claude)[number];

  it("are none for the stored run of Claude and six of seven for the stored local run", () => {
    expect(reasonGap(pair, claude)).toEqual({ open: 0, all: 7 });
    expect(reasonGap(pair, local)).toEqual({ open: 6, all: 7 });
    expect(reasonGap(recorded("4700.00"), local)).toEqual({ open: 4, all: 4 });
  });

  it("are all of them where nothing is shown, or only what code confirmed at the amendment", () => {
    expect(reasonGap(pair, [])).toEqual({ open: 7, all: 7 });
    expect(reasonGap(pair, claude.filter((s) => !s.released || s.amendment))).toEqual({ open: 7, all: 7 });
  });

  it("do not include a reason that spans two passages once a shown statement cites one of them", () => {
    const wide = cards.filter((c) => c.role === "grund" && c.segments.length > 1).map((c) => c.segments.map((s) => s.passage_id.slice(11)));
    expect(wide[0]).toEqual(["p6/s2.5/5", "p7/s2.5/1"]);
    expect(reasonGap(pair, [citing("p7/s2.5/1")]).open).toBe(6);
    expect(reasonGap(pair, [citing("p6/s2.5/5")]).open).toBe(5); // the other reason of that passage too
    expect(reasonGap(pair, [citing("p7/s2.5/1"), citing("p6/s2.5/5")]).open).toBe(5);
    expect(reasonGap(pair, [citing("p9/s4.1/1")])).toEqual({ open: 7, all: 7 });
  });

  it("count the one decision of the EDI as named, whichever of its two sections a shown statement cites", () => {
    const decision = cards.filter((c) => c.role === "grund" && c.text.includes("hat das EDI entschieden")).map((c) => c.segments[0].passage_id.slice(11));
    expect([...new Set(decision)].sort()).toEqual(["p4/s2.4/2", "p6/s2.5/4"]);
    expect(reasonGap(pair, [citing("p4/s2.4/2")]).open).toBe(5);
    expect(reasonGap(pair, [citing("p6/s2.5/4")]).open).toBe(5);
    expect(reasonGap(pair, [citing("p4/s2.4/2"), citing("p6/s2.5/4")]).open).toBe(5);
    // another reason of that section is not the decision
    expect(reasonGap(pair, [citing("p4/s2.4/1")]).open).toBe(5); // two reasons stand in that passage, neither is the decision
    // 1368.00 alone has only the later telling among its reasons
    expect(reasonGap(recorded("1368.00"), [citing("p4/s2.4/2")])).toEqual({ open: 2, all: 3 });
    expect(reasonGap(recorded("1368.00"), [citing("p4/s2.4/1")])).toEqual({ open: 3, all: 3 });
  });

  it("are not spoken of where the author approved none", () => {
    for (const id of ["1012.00", "1745.00"]) expect(reasonGap(recorded(id), [])).toEqual({ open: 0, all: 0 });
  });
});
