#!/usr/bin/env python3
"""measurement_charts: draws the measurement charts of the documentation from the evidence files. Standard library only.

    python3 tools/measurement_charts.py            # write docs/diagrams/measurement-*.svg
    python3 tools/measurement_charts.py --check    # write nothing, exit 1 if a chart no longer matches its evidence

No figure is typed here: each one is read from a page or a result file under version control. The title of a chart is a
claim, and claim() stops the run if the figures no longer carry it. To add a chart, write a function that returns a
Chart and put it into CHARTS.
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
from embed_diagram_fonts import embed, findings

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "diagrams"
INK, MUTED, PAPER, LINE = "#2d3142", "#4f5d75", "#f5f5f5", "#dcdfe6"
ACCENT, CONTEXT, PLAIN, PARTLY = "#bf4520", "#7d8db0", "#4f5d75", "#e08a6b"
SANS = ("'Geist', system-ui, 'Segoe UI', sans-serif", .56)  # family, average width of a character in em
MONO = ("'Geist Mono', ui-monospace, Menlo, Consolas, monospace", .61)
SERIF = ("'Instrument Serif', Georgia, 'Times New Roman', serif", .385)
HALO = f' stroke="{PAPER}" stroke-width="5" stroke-linejoin="round" paint-order="stroke"'  # keeps grid lines off a value
WIDTH, LEFT, RIGHT, ZERO, FULL = 960, 40, 920, 268, 800  # the page, its margins, where a bar starts and where 100 % ends


@dataclass(frozen=True)
class Bar:
    value: float  # length on the scale of the panel
    text: str  # what stands at its end
    colour: str = CONTEXT


@dataclass(frozen=True)
class Panel:
    heading: str
    measure: str  # what is measured, on how many cases
    rows: list  # (label, [Bar, ...])
    ticks: list  # (value, label); the last one is the end of the scale
    limit: tuple | None = None  # (value, name), a dashed line
    stacked: bool = False


@dataclass(frozen=True)
class Chart:
    name: str
    title: str
    line: str  # subject, cases, date
    panels: list
    note: str
    source: str
    legend: tuple = ()  # (colour, name)


def page(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def table(path: str, *columns: str) -> list[dict]:
    """The rows of the first Markdown table of a page that has all these columns."""
    head = None
    rows = []
    for line in page(path).splitlines():
        cells = [c.strip().strip("*") for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else None
        if head and not cells:
            break
        if head and not set("".join(cells)) <= set("-: "):
            rows.append(dict(zip(head, cells)))
        elif not head and cells and set(columns) <= set(cells):
            head = cells
    if not rows:
        raise SystemExit(f"{path}: no table with the columns {columns}")
    return rows


def counts(pattern: str, text: str) -> list[int]:
    found = re.findall(pattern, text)
    if len(found) != 1:
        raise SystemExit(f"{len(found)} places instead of one for: {pattern}")
    return [int(n) for n in (found[0] if isinstance(found[0], tuple) else found)]


def claim(holds: bool, title: str) -> str:
    if not holds:
        raise SystemExit(f"the evidence no longer carries the title: {title}")
    return title


SHARE = [(0, "0"), (.25, "25 %"), (.5, "50 %"), (.75, "75 %"), (1, "100 %")]


def of(part: int, whole: int, colour: str = CONTEXT) -> Bar:
    return Bar(part / whole, f"{part} of {whole}", colour)


METHODS = {"bm25": "BM25", "dense": "Dense (e5)", "hybrid": "Hybrid, in the product", "hybrid+rerank": "Hybrid with reranker"}
FIRST_INDEX = "docs/evidence/2026-12-03-z1-passage-index.md"


def first_index() -> dict:
    """The table of 2 December, six development cases: one row per method and mode."""
    return {(r["Method"], r["Mode"]): r for r in table(FIRST_INDEX, "Method", "Mode", "Wrong-edition@5")}


def search() -> Chart:
    folder = "docs/evidence/2026-12-25-search-questions"
    result = json.loads(page(f"{folder}/results.json"))["rankings"]
    whole, against, rule = result["parts"]["all"], result["against_H"], result["rule_of_2_december"]
    n, mean = whole["questions"], rule["recall5"]["all"]
    left = json.loads(page(f"{folder}/afterwards.json"))["left_open_by_H"]["questions"]
    if whole["complete5"]["H"] + left != n:
        raise SystemExit("the questions today's search left open no longer follow from the two files")
    six = {m: first_index()[m, "edition_filter"]["Recall@5 (cases)"].split()[0] for m in ("hybrid", "hybrid+rerank")}
    names = {"K": METHODS["bm25"], "H": METHODS["hybrid"], "R": METHODS["hybrid+rerank"]}
    rows = [(name, [of(whole["complete5"][k], n, ACCENT), of(whole["complete10"][k], n)]) for k, name in names.items()]
    title = "No ranking was clearly better than the search in the product"
    holds = result["decision"] == "H" and min(a["p_holm"] for a in against.values()) >= .05 and not rule["holds"]
    return Chart(
        "measurement-search", claim(holds, title),
        f"SEARCH · {n} QUESTIONS ON {whole['sections']} SECTIONS OF SIX COMMENTARIES · 25 DECEMBER 2026",
        [Panel("Questions with all their evidence found", f"{n} questions, higher is better", rows, SHARE)],
        f"The questions were easy for the search in the product. It left {left} of {n} open among the first five passages, so by the rule fixed before the run no "
        "ranking could have become clearly better. This does not make the three equally good, and it says nothing about harder questions. Counted by "
        f"sections, BM25 won {against['K']['won']} and lost {against['K']['lost']}, the reranker won {against['R']['won']} and lost {against['R']['lost']}. "
        f"On six development cases the reranker had been ahead (Recall@5 {six['hybrid+rerank']} against {six['hybrid']}). The rule for adopting it asks for a gain of "
        f"0.05 on a larger set. On these {n} questions the mean is {mean['R']:.3f} against {mean['H']:.3f}, so it was not adopted. The author marked the evidence.",
        f"{folder}/README.md and {FIRST_INDEX.rsplit('/', 1)[1]}", ((ACCENT, "among the first five passages"), (CONTEXT, "among the first ten")))


def edition_filter() -> Chart:
    rows, wrong, found = first_index(), [], {}
    for method, name in METHODS.items():
        found[method] = [tuple(map(int, rows[method, mode]["Wrong-edition@5"].split("/"))) for mode in ("edition_filter", "all_editions")]
        wrong.append((name, [of(*f, colour) for f, colour in zip(found[method], (ACCENT, CONTEXT))]))
    other = [f[1][0] for f in found.values()]
    whole, filtered = ({f[i][1] for f in found.values()} for i in (1, 0))
    cases, kept = max(whole) // 5, max(filtered) // 5  # five passages a case
    title = f"Without the edition filter, {min(other)} to {max(other)} of {max(whole)} passages come from another edition"
    return Chart(
        "measurement-edition-filter", claim(len(whole) == len(filtered) == 1 and all(f[0][0] == 0 for f in found.values()), title),
        f"SEARCH · {cases} DEVELOPMENT CASES · 2 DECEMBER 2026",
        [Panel("First five passages from another edition", "share of all passages returned, lower is better", wrong, SHARE)],
        f"The picture compares each method with and without the filter, not the methods with each other: {cases} cases are too few for that. With the "
        f"filter {kept} of them count, because one asks for both editions of 2026. The filter admits only the editions of the question, so its zero is by "
        "design. This index holds 16 commentaries of 2021 to 2026. The product searches with the filter.",
        f"{FIRST_INDEX}, step 4, and 2026-12-23-search-library.md",
        ((ACCENT, "with the edition filter, as in the product"), (CONTEXT, "all 16 editions, no filter")))


def judges() -> Chart:
    path = "docs/evidence/2026-12-11-z4-primary-run.md"
    second = page("docs/evidence/2026-12-26-second-rating/README.md")
    other = {j: found[0] for j in ("astra", "carbon") if len(found := re.findall(rf"(?m)^\| {j} \| \d+ von 20 \| ([\d.]+) \|", second)) == 1}
    same = re.findall(r"(?m)^\| Frühere 20 \| (\d+) von (\d+) \| ([\d.]+) \|", second)[0]
    kappa = {r["Judge"]: r["Kappa against E1"] for r in table(path, "Judge", "Kappa against E1")}
    control = {r["Judge"]: r["With `teilweise`"] for r in table(path, "Judge", "With `teilweise`")}
    models = {"astra": "gpt-6.2-astra", "carbon": "gemini-4-carbon", "jev": "jev-1.14.0", "luna": "gpt-6-luna"}
    wrong = {j: counts(r"\((\d+)/(\d+)\)", control[j]) for j in models}
    passing = [j for j in models if float(kappa[j]) >= .6 and wrong[j][0] / wrong[j][1] <= .2]
    colour = {j: ACCENT if j in passing else CONTEXT for j in models}
    return Chart(
        "measurement-judges", claim(passing == ["astra"] and all(float(k) < .6 for k in other.values()) and len(other) == 2,
                                   "Measured against the author, one of four judge models meets both limits"),
        "JUDGES AGAINST THE AUTHOR'S RATING · FINAL TEST · 11 DECEMBER 2026",
        [Panel("A · Agreement with the author's rating", "Cohen's kappa, 20 answers, higher is better",
               [(name, [Bar(float(kappa[j]), kappa[j], colour[j])]) for j, name in models.items()],
               [(0, "0"), (.25, "0.25"), (.5, "0.50"), (.75, "0.75"), (1, "1.00")], (.6, "limit: at least 0.6")),
         Panel("B · Answers with a planted error that the judge accepted", "«ja» or «teilweise», 20 answers, lower is better",
               [(name, [of(*wrong[j], colour[j])]) for j, name in models.items()], SHARE, (.2, "limit: at most 20 %"))],
        "The bars of panel A are agreement with one reader, the author. A specialist with tariff experience rated the same 20 answers blind: "
        f"{same[0]} of {same[1]} verdicts are the same as the author's, Cohen's kappa {same[2]}. Measured against the specialist, gpt-6.2-astra reaches "
        f"{other['astra']} and gemini-4-carbon {other['carbon']}, so neither meets the limit there. Differences this small between "
        "judges are not interpreted. The author rejected none of the 20, so how often a judge accepts a rejected answer can only be read from panel B, where each answer holds one planted error. No "
        "judge said «ja» to one of these. Three judgements of gemini-4-carbon are missing.",
        f"{path} and 2026-12-26-second-rating", ((ACCENT, "meets both limits"), (CONTEXT, "misses the limit of panel A")))


def statements() -> Chart:
    path = "docs/evidence/human-ratings.md"
    text = page(path)
    a = counts(r"(?m)^\| 14 \|.*\| (\d+) belegt, (\d+) teilweise, (\d+) nicht belegt;", text)
    full, partly, none, bad, out, lost, held = counts(
        r"(?m)^\| 25 \|.*\| (\d+) belegt, (\d+) teilweise, (\d+) unbelegt; (\d+) von (\d+) freigegebenen Aussagen nicht voll belegt, "
        r"(\d+) von (\d+) zurückgehaltenen", text)
    if none or bad or full != out + lost or partly != held - lost:
        raise SystemExit("entry 25: the split into released and withheld no longer follows from its row")
    b = [counts(rf"(?m)^\| {name} \| \d+ \| (\d+) \| (\d+) \| (\d+) \|$", text) for name in ("von der ersten Prüfung freigegeben", "alle anderen")]

    again = counts(r"liess die zweite Prüfung in drei Durchgängen (\d+), (\d+) und (\d+) von (\d+) durch", text)

    def row(entry: int, parts: list[int]) -> tuple:
        whole = sum(parts)
        return f"Entry {entry}, {whole} statements", [Bar(n / whole, str(n), c) for n, c in zip(parts, (PLAIN, PARTLY, ACCENT))]

    released = [row(14, a), row(25, [out, 0, 0]), row(31, b[0])]
    withheld = [row(25, [lost, partly, 0]), row(31, b[1])]
    title = "The checks let partly supported statements through and held supported ones back"
    return Chart(
        "measurement-statements", claim(a[1] > 0 and b[0][1] > 0 and lost > 0 and b[1][0] > 0, title),
        "STATEMENTS WRITTEN BY A MODEL · DEVELOPMENT QUESTIONS · 17 TO 24 DECEMBER 2026",
        [Panel("A · Released by the checks", "statements by human verdict", released, SHARE, stacked=True),
         Panel("B · Not released by the checks", "statements by human verdict", withheld, SHARE, stacked=True)],
        "The author rated all statements, and the three sets were judged against different excerpts of the evidence, so a bar describes its own set and is "
        "not compared with another. Entry 31 holds only the local model in use since 24 December and shows the first check alone: the second one still let "
        f"{again[0]}, {again[1]} and {again[2]} of its {again[3]} partly supported statements through in three passes. The product page shows no such statement: since "
        "20 December code builds its answer from approved sentences.",
        f"{path}, entries 14, 25 and 31", ((PLAIN, "fully supported"), (PARTLY, "partly supported"), (ACCENT, "not supported")))


def false_reasons() -> Chart:
    path = "docs/evidence/2026-12-25-causal-judges.md"
    false, controls = counts(r"\| Check \| False accepted, of (\d+) \| Controls withheld, of (\d+) \|", page(path))
    accepted, withheld = f"False accepted, of {false}", f"Controls withheld, of {controls}"
    rows = {r["Check"]: r for r in table(path, "Check", accepted, withheld)}
    rated = {r["Check"]: r for r in table(path, "Check", "Not fully supported, accepted, of 42")}["Product, all together"]
    let = {int(n) for n in rated["Not fully supported, accepted, of 42"].split(" / ")}
    names = {"Code alone, every model agreeing": "Code alone", "Source check: luna": "Source check: luna", "Source check: astra": "Source check: astra",
             "Source check, both": "Source check, both", "Second check V1b": "Second check V1b", "Product, all together": "All checks together"}

    def passes(check: str, column: str) -> list[int]:
        return [int(n) for n in rows[check][column].split(" / ")]

    def bars(column: str, whole: int) -> list:
        out = []
        for check, name in names.items():
            seen = passes(check, column)
            words = f"{seen[0]} of {whole}" if len(set(seen)) == 1 else f"{seen[0]}, {seen[1]} and {seen[2]} of {whole}"
            out.append((name, [Bar(max(seen) / whole, words, ACCENT if name == "All checks together" else CONTEXT)]))
        return out

    code, together = passes("Code alone, every model agreeing", accepted), passes("Product, all together", accepted)
    single = [max(passes(f"Source check: {m}", accepted)) for m in ("luna", "astra")]
    title = f"Code alone accepted {code[0]} of {false} false reasons, all checks together none"
    return Chart(
        "measurement-false-reasons", claim(not any(together) and all(single) and let == {1}, title),
        f"CHECKS OF THE COMPARISON PAGE · {false + controls} CONSTRUCTED STATEMENTS, 3 PASSES · 25 DECEMBER 2026",
        [Panel("A · False reasons accepted", f"{false} statements, lower is better", bars(accepted, false), SHARE),
         Panel("B · Controls withheld", f"{controls} statements with the right reason, lower is better", bars(withheld, controls), SHARE)],
        "A bar shows the highest of three passes over the same statements. Where the passes differ, all three figures stand beside it. The statements were "
        f"constructed to test the checks and rated by the author, so the shares do not say how often a model names a false reason, and none of {false} is no proof "
        "that none gets through. All checks together did accept one control that the author had found only partly supported. On the product page no model "
        "states a reason.",
        path, ((ACCENT, "all checks together, as on the comparison page"), (CONTEXT, "one check alone")))


def agent() -> Chart:
    first = "docs/evidence/2026-12-21-search-ways/counts.json"
    second = "docs/evidence/2026-12-24-local-model-switch.md"
    routes = json.loads(page(first))["counted"]["routes"]
    ways = {"Simple search, no model": routes["claude"]["einfach"], "Agent with Claude": routes["claude"]["agent"],
            "Agent with Qwen3-4B": routes["local"]["agent"]}
    found = {name: (w["fully_found"], w["sentences"]) for name, w in ways.items()}
    seconds = {name: w["client_ms"]["median"] / 1000 for name, w in ways.items()}
    new = {r["R3, six questions, three rounds"]: r for r in table(second, "R3, six questions, three rounds", "Qwen3.5-9B")}
    gaps = {m: counts(r"^(\d+) of (\d+)$", new["gaps closed over all runs"][m]) for m in ("Qwen3.5-9B", "Qwen3-4B")}
    same = counts(r"^(\d+) of (\d+)$", new["H1: the evidence answer stays the same"]["Qwen3.5-9B"])
    step = new["agent step, seconds: least / median / most"]["Qwen3.5-9B"].split(" / ")[1]
    colour = {"Simple search, no model": CONTEXT}
    top = 10
    title = "The agent finds missing sentences with two of three models, and the shown answer stays the same"
    simple, claude, small = found.values()
    return Chart(
        "measurement-agent", claim(claude > simple == small and gaps["Qwen3.5-9B"][0] > 0 == gaps["Qwen3-4B"][0] and same[0] == same[1], title),
        "SIMPLE SEARCH AGAINST THE AGENT · 6 QUESTIONS, 3 RUNS EACH · 21 AND 24 DECEMBER 2026",
        [Panel("A · Approved sentences found, 21 December", f"{simple[1]} = 38 sentences in 3 runs, higher is better",
               [(name, [of(*f, colour.get(name, ACCENT))]) for name, f in found.items()], SHARE),
         Panel("B · Missing sentences the local agent then found, 24 December", f"{gaps['Qwen3-4B'][1]} gaps, higher is better",
               [("Agent with " + m, [of(*g, ACCENT)]) for m, g in gaps.items()], SHARE),
         Panel("C · Time until the page is complete, 21 December", "median of 18 runs in the browser, lower is better",
               [(name, [Bar(s / top, f"{s:.1f} s", colour.get(name, ACCENT))]) for name, s in seconds.items()],
               [(0, "0"), (.25, "2.5 s"), (.5, "5 s"), (.75, "7.5 s"), (1, "10 s")])],
        "Panels A and B count different gaps and are not compared. The agent only adds passages beside the answer, which code builds from approved "
        f"sentences: it was the same in {same[0]} of {same[1]} answers. Simple search is the default. Qwen3.5-9B, the local agent since "
        f"24 December, took a median of {step} s for the agent step. A sentence found is not always useful: see the page of 24 December.",
        f"{first} and {second.rsplit('/', 1)[1]}", ((CONTEXT, "simple search"), (ACCENT, "agent")))


def adapters() -> Chart:
    path = "tools/commentary_rag/results/2026-12-23-z3-dataset-v2/report.json"
    arms = json.loads(page(path))["arme"]
    whole = arms["regex"]["eintraege"]
    page_of = "docs/evidence/2026-12-23-z3-dataset-v2.md"
    forgiven = {r["Arm"]: r for r in table(page_of, "Arm", "Entries found")}["base model"]["Found with `art` as a string forgiven"]
    v = {(d, s): arms[f"v{d}-seed-{s}"]["gefunden"] for d in (1, 2) for s in range(3)}
    rows = [("Base model, no adapter", [of(arms["base"]["gefunden"], whole, PLAIN)])]
    rows += [(f"Adapter, seed {s}", [of(v[1, s], whole, CONTEXT), of(v[2, s], whole, ACCENT)]) for s in range(3)]
    rows += [("Regular expression", [of(arms["regex"]["gefunden"], whole, PLAIN)])]
    gain = [v[2, s] - v[1, s] for s in range(3)]
    title = "Two of three adapters found more with the new data, the third found nothing"
    return Chart(
        "measurement-lora", claim(sum(g > 0 for g in gain) == 2 and v[2, gain.index(min(gain))] == 0, title),
        "LORA EXPERIMENT · QWEN3-4B · DEVELOPMENT SENTENCES · 23 DECEMBER 2026",
        [Panel("Changed positions found", f"{whole} entries in {arms['regex']['saetze']} sentences, higher is better", rows, SHARE)],
        "The result is «not decidable»: the rule fixed beforehand asks for a gain in every seed, and seed 0 lost. The sentences come from only four "
        "families of related texts. The regular expression finds every entry by construction, because it returns every written position, and it names "
        f"the kind of change for none of these entries. The base model finds {forgiven} if one slip of form is forgiven. The adapters are an experiment beside the product.",
        f"{path} and {page_of.rsplit('/', 1)[1]}", ((CONTEXT, "training data V1"), (ACCENT, "training data V2"), (PLAIN, "no adapter")))


def product_answers() -> Chart:
    path = "docs/evidence/2026-12-26-product-answers/README.md"
    groups = {"Runde 1, 20 Antworten": "Round 1, 20 answers", "Runde 2, dieselben 20": "Round 2, the same 20", "Runde 2, fünf nie gezeigte": "Round 2, five new ones",
              "Runde 3, die zehn aus Runde 2": "Round 3, ten of round 2", "Runde 3, fünf nie gezeigte": "Round 3, five new ones"}
    again = ("Runde 2, dieselben 20", "Runde 3, die zehn aus Runde 2")
    rows = {r["Runde und Gruppe"]: r for r in table(path, "Runde und Gruppe", "korrekt", "vollständig", "brauchbar")}

    def verdicts(column: str, group: str) -> list[int]:
        return [int(n) for n in re.match(r"(\d+) von (\d+)", rows[group][column]).groups()]

    def bars(column: str) -> list:
        return [(name, [of(*verdicts(column, group), CONTEXT if group in again else ACCENT)]) for group, name in groups.items()]

    small = [g for g in rows if g.startswith("Runde 3") and g not in groups]
    complete = {g: verdicts("vollständig", g) for g in rows if g.startswith("Runde")}
    early = all(yes < n for g, (yes, n) in complete.items() if not g.startswith("Runde 3"))
    late = all(yes == n for g, (yes, n) in complete.items() if g.startswith("Runde 3"))
    rest = all(verdicts(c, g)[0] == verdicts(c, g)[1] for g in small for c in ("korrekt", "vollständig", "brauchbar"))
    title = "The author found gaps in rounds 1 and 2, and none after the second correction"
    return Chart(
        "measurement-product-answers", claim(early and late and rest and len(small) == 2, title),
        "ANSWERS OF THE PRODUCT PAGE · A CHOSEN SAMPLE, JUDGED BY THE AUTHOR · 25 DECEMBER 2026",
        [Panel("A · Complete", "nothing important is missing, answers judged «ja»", bars("vollständig"), SHARE),
         Panel("B · Correct", "agrees with the original and does not mislead", bars("korrekt"), SHARE),
         Panel("C · Useful", "easy to find, to understand and to work with", bars("brauchbar"), SHARE)],
        "The answers were chosen by the kind of change, so the shares do not hold for all 174 positions. One person judged them: the author, who builds the system, "
        "had approved the sentences shown and knew the findings from round 2 on. He judged completeness more strictly in round 2 than in round 1. Groups are "
        "not added, because many answers come back. Round 3 also held two answers shown before and one new one, too few for a bar: all three «ja» in every question, "
        "and on the new one he still noted a reference that points to nothing.",
        path, ((ACCENT, "first judgement in this sample"), (CONTEXT, "same answers again, after a correction")))


CHARTS = (search, edition_filter, judges, statements, false_reasons, agent, adapters, product_answers)


def text(x: float, y: float, words: str, size: float, family=SANS, colour: str = INK, weight: int = 400, anchor: str = "start",
         room: float | None = None, extra: str = "") -> str:
    if room is not None and len(words) * size * family[1] > room:
        raise SystemExit(f"too long for its place ({room:.0f} pixels): {words}")
    return (f'<text x="{x:g}" y="{y:g}" fill="{colour}" font-size="{size:g}" font-weight="{weight}" font-family="{family[0]}" '
            f'text-anchor="{anchor}"{extra}>{escape(words)}</text>')


def wrap(words: str, size: float, family, room: float) -> list[str]:
    lines = [""]
    for word in words.split():
        longer = f"{lines[-1]} {word}".strip()
        if len(longer) * size * family[1] > room:
            lines.append(word)
        else:
            lines[-1] = longer
    return lines


def bar(x: float, y: float, width: float, height: float, colour: str, words: str, last: bool = True) -> str:
    """Square where it starts, rounded where it ends; a value of zero keeps a thin mark, so it does not look forgotten."""
    width, r = max(width, 2), 4 if last and width > 8 else 0
    d = f"M{x:g} {y:g}h{width - r:g}" + (f"q{r} 0 {r} {r}v{height - 2 * r:g}q0 {r} -{r} {r}" if r else f"v{height:g}") + f"h-{width - r:g}z"
    return f'<path d="{d}" fill="{colour}"><title>{escape(words)}</title></path>'


def draw(chart: Chart) -> str:
    span, out, y = FULL - ZERO, [], 24
    for line in wrap(chart.title, 28, SERIF, RIGHT - LEFT):
        y += 32
        out.append(text(LEFT, y, line, 28, SERIF))
    y += 26
    out.append(text(LEFT, y, chart.line, 12, MONO, MUTED, 500, room=RIGHT - LEFT, extra=' letter-spacing="0.4"'))
    if chart.legend:
        y, x = y + 30, LEFT
        for colour, name in chart.legend:
            out += [f'<rect x="{x:g}" y="{y - 11:g}" width="12" height="12" rx="2" fill="{colour}"/>', text(x + 20, y, name, 14, SANS)]
            x += 52 + len(name) * 14 * .48
    for panel in chart.panels:
        y += 46
        out += [text(LEFT, y, panel.heading, 16, weight=600), text(RIGHT, y, panel.measure, 13, colour=MUTED, anchor="end")]
        if (len(panel.heading) * 16 + len(panel.measure) * 13) * SANS[1] > RIGHT - LEFT:
            raise SystemExit(f"heading and measure do not fit beside each other: {panel.heading}")
        y += 14 + (18 if panel.limit else 0)
        top, marks = y, []
        for label, bars in panel.rows:
            if max(b.value for b in bars) > panel.ticks[-1][0]:
                raise SystemExit(f"a bar is longer than its scale: {panel.heading}, {label}")
            height, gap = (18, 0) if panel.stacked or len(bars) == 1 else (14, 2)
            block = height if panel.stacked else len(bars) * height + (len(bars) - 1) * gap
            y += 8
            marks.append(text(ZERO - 14, y + block / 2 + 5, label, 14, anchor="end", room=ZERO - 14 - LEFT))
            if panel.stacked:
                x, shown = ZERO, [b for b in bars if b.value]
                for b in shown:
                    marks.append(bar(x, y, b.value * span - (2 if b is not shown[-1] else 0), height, b.colour, f"{label}: {b.text}", b is shown[-1]))
                    marks.append(text(x + b.value * span / 2, y + 13.5, b.text, 13, MONO, INK if b.colour == PARTLY else "#ffffff", 500, "middle", b.value * span))
                    x += b.value * span
            for i, b in enumerate(() if panel.stacked else bars):
                at = y + i * (height + gap)
                marks.append(bar(ZERO, at, b.value * span, height, b.colour, f"{label}: {b.text}"))
                x, room = ZERO + max(b.value * span, 2) + 10, len(b.text) * 13 * MONO[1]
                if panel.limit and x - 4 < ZERO + panel.limit[0] * span < x + room + 4:
                    x = ZERO + panel.limit[0] * span + 10  # never write across the line of a limit
                marks.append(text(x, at + height / 2 + 4.5, b.text, 13, MONO, INK, 500, extra=HALO))
            y += block + 8
        for value, label in panel.ticks:
            x = ZERO + value * span
            out += [f'<path d="M{x:g} {top:g}V{y:g}" stroke="{LINE if value else MUTED}" stroke-width="1"/>',
                    text(x, y + 18, label, 12, colour=MUTED, anchor="middle")]
        out += marks
        if panel.limit:
            x = ZERO + panel.limit[0] * span
            out += [f'<path d="M{x:g} {top - 4:g}V{y:g}" stroke="{INK}" stroke-width="1.5" stroke-dasharray="6,4"/>',
                    text(x, top - 10, panel.limit[1], 13, colour=INK, weight=600, anchor="middle")]
        y += 18
    y += 20
    for line in wrap("How to read it: " + chart.note, 14, (SANS[0], .5), RIGHT - LEFT):
        y += 21
        out.append(text(LEFT, y, line, 14, colour=INK))
    y += 28
    out.append(text(LEFT, y, "Source: " + chart.source, 12, MONO, MUTED, 500, room=RIGHT - LEFT))
    y += 28
    said = " ".join(f"{p.heading} ({p.measure}): " + "; ".join(
        f"{label}: " + (" / " if p.stacked else " and ").join(b.text for b in bars) for label, bars in p.rows) + "." for p in chart.panels)
    names = f" Colours, in this order: {', '.join(name for _, name in chart.legend)}." if chart.legend else ""
    svg = (f'<svg width="{WIDTH}" height="{y:g}" viewBox="0 0 {WIDTH} {y:g}" xmlns="http://www.w3.org/2000/svg" role="img" '
           f'aria-labelledby="{chart.name}-title {chart.name}-desc">\n<title id="{chart.name}-title">{escape(chart.title)}</title>\n'
           f'<desc id="{chart.name}-desc">{escape(f"{said}{names} How to read it: {chart.note}")}</desc>\n'
           f'<rect width="{WIDTH}" height="{y:g}" fill="{PAPER}"/>\n'
           + "\n".join(out) + "\n</svg>\n")
    if wrong := findings(svg):
        raise SystemExit(f"{chart.name}: {'; '.join(wrong)}")
    return embed(svg)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="write nothing; exit 1 if a chart no longer matches its evidence")
    args = ap.parse_args()
    bad = 0
    for make in CHARTS:
        chart = make()
        path, svg = OUT / f"{chart.name}.svg", draw(chart)
        stale = args.check and (not path.exists() or path.read_text(encoding="utf-8") != svg)
        if not args.check:
            path.write_text(svg, encoding="utf-8")
        bad += stale
        print(f"{path.relative_to(ROOT)}: {'no longer matches its evidence' if stale else 'ok'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
