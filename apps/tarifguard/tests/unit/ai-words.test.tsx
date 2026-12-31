import { readFileSync } from "node:fs";
import path from "node:path";

import { render } from "@testing-library/react";

import { Logo } from "@/components/ai/Logo";
import { traceRows } from "@/components/ai/Panels";
import { numberLabel } from "@/components/ai/Picture";
import { costOf, runFromResponse } from "@/lib/ai-run";
import * as W from "@/lib/ai-words";
import type { AgentRunResponse } from "@/lib/analyst";
import { SELECTIONS } from "@/lib/evidence";

import V02 from "../fixtures/stored-runs/V02.json";

const RUN = V02.served.run as unknown as AgentRunResponse;
const view = runFromResponse(RUN);

/** The words Erhan approved on 28 December 2026: numbers in words up to twelve, and every sentence true for its data. */
describe("the words of the page", () => {
  it("say the check's result", () => {
    const said = (released: number, all: number) => W.checkedHeadline(released, all);
    expect(said(9, 15)).toBe("Neun Aussagen bestehen, sechs werden nicht gezeigt");
    expect(said(1, 3)).toBe("Eine Aussage besteht, zwei werden nicht gezeigt");
    expect(said(4, 5)).toBe("Vier Aussagen bestehen, eine wird nicht gezeigt");
    expect(said(9, 9)).toBe("Alle neun Aussagen bestehen");
    expect(said(0, 4)).toBe("Keine Aussage besteht");
    expect(said(13, 23)).toBe("13 Aussagen bestehen, zehn werden nicht gezeigt");
  });

  it("say how many approved reasons a draft lacks, and nothing where none is known to be missing", () => {
    const said = (open: number, all: number) => W.missingReasons({ open, all });
    expect(said(2, 7)).toBe("Hier fehlen mindestens 2 von 7 freigegebenen Gründen.");
    expect(said(1, 4)).toBe("Hier fehlt mindestens 1 von 4 freigegebenen Gründen.");
    expect(said(4, 4)).toBe("Hier fehlen alle 4 freigegebenen Gründe.");
    expect(said(1, 1)).toBe("Hier fehlt der freigegebene Grund.");
    expect(said(0, 7)).toBeNull();
    expect(said(0, 0)).toBeNull();
  });

  it("say how the agent went", () => {
    expect(W.codeFinds(3)).toBe("Code findet mit diesen Wörtern drei neue Stellen");
    expect(W.codeFinds(1)).toBe("Code findet mit diesen Wörtern eine neue Stelle");
    expect(W.codeFinds(0)).toBe("Code findet mit diesen Wörtern keine neue Stelle");
    expect(W.restsOnSearch(9, 3, 1)!.join("")).toBe("Drei der neun gezeigten Aussagen haben eine Stelle aus dieser Suche als Beleg.");
    expect(W.restsOnSearch(9, 1, 1)!.join("")).toBe("Eine der neun gezeigten Aussagen hat eine Stelle aus dieser Suche als Beleg.");
    expect(W.restsOnSearch(9, 0, 1)!.join("")).toBe("Keine der neun gezeigten Aussagen hat eine Stelle aus dieser Suche als Beleg.");
    expect(W.restsOnSearch(0, 0, 1)).toBeNull();
  });

  it("say what the start passages name only where it is true of all of them", () => {
    expect(W.searchHeadline(view, ["4700.00", "1368.00"])).toBe("Fünf Stellen nennen die Positionen oder das Datum");
    expect(W.searchHeadline(view, ["1012.00"])).toBe("Code und Suchmodell wählen fünf Stellen");
  });

  it("name what code told the model beside the question, as far as the facts hold it", () => {
    expect(W.givenFacts(RUN.evidence.facts)).toBe("Von Code: die geprüften Tarifwerte als fertige Sätze, und welche Stelle Datum und Zusammenhang nennt.");
    const one = "- 1368.00 (Neugeborenen-Screening): Taxpunkte 59.4 → 64.4.\nSatz in fester Form: «…»\nBelegtes Inkrafttreten der Position 1368.00: Passage";
    expect(W.givenFacts(one)).toBe("Von Code: der geprüfte Tarifwert als fertiger Satz, und welche Stelle das Datum nennt.");
    const texts = "- 1012.00 (A): Text geändert.\n- 1745.00 (B): Text geändert.\nBelegtes Inkrafttreten der Positionen";
    expect(W.givenFacts(texts)).toBe("Von Code: die geprüften Änderungen, und welche Stelle das Datum nennt.");
    expect(W.givenPassages(view)).toBe("Zehn: fünf von Code, fünf aus der eigenen Suche.");
    expect(W.givenPassages({ start: view.start, found: [] })).toBe("Fünf, alle von Code.");
  });

  it("title the first question as the draft does and the other five alike", () => {
    expect(SELECTIONS.map((s) => W.questionTitle(s.id))).toEqual(["Zwei Tarife ändern sich am selben Tag. Warum?", ...Array(5).fill("Was hat sich geändert, und warum?")]);
    expect(W.askedPositions(SELECTIONS[1])).toEqual([{ position: "1012.00", name: "ABO/RH1 (D)-Antigen, Kontrolle" }, { position: "1745.00", name: "Verträglichkeitsprobe nach Type and Screen" }]);
  });

  it("say who answers", () => {
    const base = { mock: false, route: "claude", model: "claude-opus-5-5", configured: true };
    expect(W.whoAnswers(base)).toBe("Claude, in der Cloud");
    expect(W.whoAnswers({ ...base, route: "local" })).toBe("Lokales Modell, auf diesem Rechner");
    expect(W.whoAnswers({ ...base, configured: false })).toBe("Kein Sprachmodell eingerichtet");
    expect(W.whoAnswers({ ...base, mock: true })).toBe("Mock, kein Sprachmodell");
    expect(W.modelPlace("claude-opus-5-5", "claude")).toBe("Claude Opus 5.5 in der Cloud");
    expect(W.modelPlace("qwen3.5:9b-q4_K_M", "local")).toBe("qwen3.5:9b-q4_K_M auf diesem Rechner");
  });

  it("label a number with the sources its lines show", () => {
    const of = (n: number) => numberLabel(n, view.statements![n - 1]);
    expect(of(5)).toBe("Aussage 5, bestanden, Beleg Seite 4 und Seite 6");
    expect(of(9)).toBe("Aussage 9, zurückgehalten");
    expect(numberLabel(2, undefined)).toBe("Aussage 2, noch nicht geprüft");
    expect(numberLabel(1, { number: 1, released: true, text: "x", sources: [], amendment: null, links: [] })).toBe("Aussage 1, bestanden, Beleg im Änderungsdokument");
  });
});

describe("trace and cost", () => {
  it("have one row per call and per check of V02, with the names its committed record holds", () => {
    expect(traceRows(RUN).map((r) => Object.values(r).join(" | "))).toEqual([
      "Agent entscheidet und sucht | claude-opus-5-5 | 6'939 / 416 | – | 0.036",
      "Entwurf schreiben | claude-opus-5-5 | 10'227 / 4'172 | – | 0.124",
      "Erste Prüfung, je Aussage | gpt-6-luna und gpt-6.3-astra | – | 8.1 s | 0.080",
      "Zweite Prüfung, je Aussage | gpt-6.3-astra | – | 14.0 s | 0.524",
    ]);
    expect(costOf(RUN).toFixed(2)).toBe("0.76");
  });

  it("count a second check that only watches, in a row that says so", () => {
    const watching = { ...RUN.verification.second_check!, mode: "shadow" as const, asked: null, withheld: null };
    const run = { ...RUN, verification: { ...RUN.verification, second_check: watching } };
    expect(Object.values(traceRows(run).at(-1)!).join(" | ")).toBe("Zweite Prüfung, nur zur Beobachtung | gpt-6.3-astra | – | 14.0 s | 0.524");
    expect(costOf(run)).toBe(costOf(RUN));
  });

  it("name no check model of a run whose record names none", () => {
    const other = { ...RUN, run_id: "ca-20261228T000000Z-00000000" };
    expect(traceRows(other).slice(2).map((r) => r.model)).toEqual(["zwei Prüfmodelle", "ein Prüfmodell"]);
  });
});

it("the logo in the page is that of the brand's file, stroke for stroke", () => {
  const { container } = render(<Logo />);
  const shapes = (svg: Element) =>
    Array.from(svg.querySelectorAll("*")).filter((e) => e.matches("path,circle,rect,line,text,tspan")).map((e) => ({
      tag: e.tagName, words: e.children.length ? "" : e.textContent, ...Object.fromEntries(Array.from(e.attributes).map((a) => [a.name, a.value]).sort()),
    }));
  const file = new DOMParser().parseFromString(readFileSync(path.join(process.cwd(), "public/logo-primary.svg"), "utf8"), "image/svg+xml").documentElement;
  expect(shapes(container.querySelector("svg")!)).toEqual(shapes(file));
  expect(container.querySelector("svg")!.getAttribute("viewBox")).toBe(file.getAttribute("viewBox"));
});
