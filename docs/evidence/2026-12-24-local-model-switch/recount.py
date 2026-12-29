"""Builds every table and counted phrase of docs/evidence/2026-12-24-local-model-switch.md and compares.

    scripts/analyst python docs/evidence/2026-12-24-local-model-switch/recount.py          # exit 1 on a difference
    scripts/analyst python docs/evidence/2026-12-24-local-model-switch/recount.py --write  # write the tables

Offline, about two seconds; no model is asked. Written after the runs, outside the frozen ``scripts/``: the
numbers are those of ``evaluate.numbers()``, this file only words them. Before a number is compared it checks
that the pinned files are those of the freeze, that runs, key and sheet have the SHA-256 published with the
blank sheet, that the draw made again gives the key and every row stands word for word in exactly the runs it
names, that the filled sheet is made from Erhan's verdicts, that V1b was asked after his export, and which model each request went to.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path
from statistics import median

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PAGE = HERE.parent / "2026-12-24-local-model-switch.md"
NAMED = {  # every other place that names rule 4, and how often: it says the counts and which statements the rule reads
    "docs/agents/change-analyst.md": 1, "docs/adr/030-change-analyst-api.md": 1, "docs/adr/033-local-models.md": 1,
    "docs/method/changes-since-interim-reports.md": 2, "docs/evidence/2026-12-17-judge-v2-evaluation.md": 1,
}  # fmt: skip
sys.path.insert(0, str(HERE / "scripts"))

import evaluate
import freeze
import sheet
import verdicts
from design import QUESTIONS, READER

BLOCK = re.compile(r"<!-- recount: (\w+) -->\n(.*?)<!-- /recount -->", re.DOTALL)


def same(what: str, left: object, right: object) -> None:
    """A check that names what differs."""
    if left != right:
        raise SystemExit(f"{what}: differ")


# --- the files behind the numbers ------------------------------------------------------------------------


def files() -> None:
    """Nothing the freeze pins offline has changed, and the committed files are those hashed before the verdicts."""
    held = json.loads(freeze.FILE.read_text(encoding="utf-8"))
    same("the freeze", freeze.pinned(), {k: held[k] for k in ("files", "frozen")})
    published = evaluate.load("hashes.json")["sha256"]
    same("the published SHA-256", {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in published}, published)
    same("limits.json", evaluate.load("limits.json"), evaluate.limits({n: evaluate.load(n) for n in evaluate.FILES}))


def rows() -> None:
    """The draw made again from the runs gives the key, and every row stands word for word in exactly those runs."""
    key, made = evaluate.load("key.json"), evaluate.load("blind-sheet.json")
    runs = evaluate.as_sheet_runs(evaluate.load("runs-comparison.json"), key["arm"])
    chosen = sheet.eligible(runs)
    same("the draw", sheet.draw(chosen["groups"]), key["rows"])
    same("what was left out", chosen["left_out"], key["left_out"])
    same("the sheet", sheet.problems(made, (HERE / "blind-sheet.md").read_text(encoding="utf-8"), key["rows"], runs), [])


def judged() -> None:
    """The filled sheet is made from the verdicts, and V1b's first call is later than their export."""
    blank = (HERE / "blind-sheet.json").read_bytes()
    given, below = verdicts.split((HERE / "verdicts-erhan.json").read_text(encoding="utf-8"))
    same("the checks of the pasted text", (verdicts.problems(given, blank), below), ([], ""))
    made = verdicts.filled(json.loads(blank), verdicts.read(given), given["exported"])
    same("the filled sheet", (HERE / "blind-sheet-erhan.md").read_text(encoding="utf-8"), made)
    exported = dt.datetime.fromisoformat(given["exported"])
    calls = [json.loads(line) for line in (HERE / "raw/sheet.jsonl").read_text(encoding="utf-8").splitlines()]
    same("a call of V1b before the export", [c["at"] for c in calls if dt.datetime.fromisoformat(c["at"]) <= exported], [])


def requests() -> dict:
    """Every request of the counted runs went to the arm's model with its settings; the reader's to Qwen3-4B."""
    noted, out = evaluate.load("requests.json")["arms"], {}
    want = {"new": ("qwen3.5:9b-q4_K_M", False, 8192), "old": ("qwen3:4b-instruct-2507-q4_K_M", "not sent", 2048)}
    for arm, groups in noted.items():
        model, think, most = want["old" if arm == "old" else "new"]
        for g in groups:
            if g["caller"] == "section reader":
                same("the section reader's model", f"ollama/{g['model']}", READER)
            else:
                same(f"a request of {arm}", (g["model"], g["think"], g["options"]["num_ctx"]), (model, think, 16384))
                same(f"the output limit of {arm}", g["options"]["num_predict"] in (1, most), True)
            out[arm, g["caller"]] = out.get((arm, g["caller"]), 0) + g["requests"]
    return out


# --- words -----------------------------------------------------------------------------------------------------


def yes(held: bool | None) -> str:
    return {True: "holds", False: "**fails**", None: "not readable"}[held]


def of(pair: tuple[int, int] | list[int]) -> str:
    return f"{pair[0]} of {pair[1]}"


def row(*cells: object) -> str:
    return f"| {' | '.join(str(c) for c in cells)} |"


def s(value: float | None) -> str:
    return "none" if value is None else f"{value:.1f}"


def spread(t: dict) -> str:
    return "none" if t["median"] is None else f"{t['min']:g} / {t['median']:g} / {t['max']:g}"


def passes(each: dict) -> str:
    """Counts of the three passes in one phrase."""
    return ", ".join(of(each[n]) for n in sorted(each))


def limits(n: dict) -> str:
    one, two, three, four = (n["limits"][k] for k in ("L1", "L2", "L3", "L4"))
    grown = max(g["most_mb"] for g in three["stages"].values())
    return "\n".join([
        row("Limit", "Allowed", "Measured", "Result"), "|---|---|---|---|",
        row("L1, valid answers", "at most 1 in 10 of the questions without one", f"{one['without_answer']} of {one['questions']} without one", yes(one["holds"])),
        row("L2, time", "each run at most 300 s warm, 600 s cold", f"{two['warm']['runs']} warm runs, slowest {s(two['warm']['max'])} s; {two['cold']['runs']} cold runs", yes(two["holds"])),
        row("L3, memory", "swap grows by at most 500 MB in a stage; 100% GPU after every run",
            f"growth {grown:g} MB in each of {len(three['stages'])} stages; {len(three['gpu']['not_on_gpu'])} of {three['gpu']['runs']} runs of R1 to R3 not on the GPU, and the agent run of R4 {'on it too' if three['fresh_import_on_gpu'] else 'not on it'}", yes(three["holds"])),
        row("L4, product page", "the six evidence answers equal those of `main`; at most 1 of 18 agent runs ends technically",
            f"{four['compared'] - len(four['other_than_main'])} of {four['compared']} answers equal; {len(four['technical'])} of {four['agent_runs']} agent runs", yes(four["holds"])),
    ])  # fmt: skip


def rules(n: dict) -> str:
    r = n["sheet"]["rules"]
    out = [row("Rule", "Read on", "Allowed", "Pass 1", "Pass 2", "Pass 3", "Result"), "|---|---|---|---:|---:|---:|---|"]
    out.append(row("4: releases a statement that is only partly supported", f"the {r['4']['of']} «teilweise» rows of group 1", "at most a quarter",
                   *(of(p["released"]) for p in r["4"]["passes"]), yes(r["4"]["holds"])))  # fmt: skip
    out.append(row("5: withholds a supported statement", f"the {r['5']['of']} «belegt» rows of both groups", "at most 5 %",
                   *(of(p["withheld"]) for p in r["5"]["passes"]), yes(r["5"]["holds"])))  # fmt: skip
    out.append(row("5 on group 1 alone, no rule", f"{r['5_group_1_alone_no_rule'][0][1]} «belegt» rows", "", *map(of, r["5_group_1_alone_no_rule"]), ""))
    return "\n".join(out)


def verdict_table(n: dict) -> str:
    x = n["sheet"]
    out = [row("Group", "Rows judged", "belegt", "teilweise", "unbelegt"), "|---|---:|---:|---:|---:|"]
    names = {1: "1, released by the source check", 2: "2, every other statement"}
    for g, name in names.items():
        c = x["per_group"][g]
        out.append(row(name, sum(c.values()), *(c.get(v, 0) for v in verdicts.VERDICTS)))
    out.append(row("both", x["judged"], *(x["verdicts"].get(v, 0) for v in verdicts.VERDICTS)))
    return "\n".join(out)


def reader(n: dict) -> str:
    r = n["sheet"]["reader"]
    second = r["shown_by_v0_and_v1b"]
    return "\n".join([
        row("What a reader sees of the 36 rows of group 1", "Source check alone", "With V1b, pass 1", "Pass 2", "Pass 3"), "|---|---:|---:|---:|---:|",
        row("not fully supported, of the statements shown", of(r["not_fully_supported_shown_by_v0_alone"]), *(of(second[k]) for k in sorted(second))),
        row("supported, but withheld", f"0 of {r['supported_lost_to_v1b'][1][1]}", *(of(v) for _, v in sorted(r["supported_lost_to_v1b"].items()))),
    ])  # fmt: skip


def example_table(n: dict) -> str:
    """The first rows of group 1 V1b released in most passes although not fully supported."""
    chosen, key = n["sheet"]["examples"], {k["row"]: k for k in evaluate.load("key.json")["rows"]}
    his, released = {r["row"]: r for r in evaluate.judged_rows()[0]}, evaluate_answers()
    out = [row("Row", "Statement", "Released by V1b", "His verdict and reason"), "|---:|---|---|---|"]
    for number in chosen["released_not_fully_supported"]:
        times = sum(released[p, number].released for p in (1, 2, 3))
        out.append(row(number, f"«{key[number]['text']}»", f"in {times} of 3 passes", f"{his[number]['verdict']}: {his[number]['reason']}"))
    same("supported statements V1b withheld in most passes", chosen["withheld_supported"], [])
    return "\n".join(out)


def evaluate_answers() -> dict:
    import second_passes

    return second_passes.answers()


def side_by_side(n: dict) -> str:
    a, b = n["R1"]["new"], n["R1"]["old"]

    def both(name: str, read) -> str:
        return row(name, read(a), read(b))

    return "\n".join([
        row("R1, 32 questions, one run each", "Qwen3.5-9B", "Qwen3-4B"), "|---|---:|---:|",
        both("valid answers", lambda x: f"{x['valid_answers']} of {x['questions']}"),
        both("of these «answered» / partial / insufficient evidence", lambda x: " / ".join(str(x["status"].get(k, 0)) for k in ("answered", "partial", "insufficient_evidence"))),
        both("statements", lambda x: x["statements"]),
        both("confirmed by code", lambda x: x["confirmed_by_code"]),
        both("shown on the word of the source check", lambda x: x["released_by_v0"]),
        both("withheld by the attribution after it", lambda x: x["withheld_by_attribution"]),
        both("contradicted by code", lambda x: x["contradicted_by_code"]),
        both("seconds of all warm runs, without V1b: least / median / most", lambda x: spread(x["times"]["warm"])),
        both("cold runs, seconds", lambda x: f"{x['times']['cold']['runs']}" + (f" ({s(x['times']['cold']['max'])})" if x["times"]["cold"]["runs"] else "")),
        both("the model's own share of the time, median", lambda x: f"{x['times']['warm']['model_share_median']:.0%}"),
        both("output tokens, median", lambda x: f"{x['tokens']['output']['median']:g}"),
        both("follow-up searches", lambda x: x["searches"]),
    ])  # fmt: skip


def rule_13(n: dict) -> str:
    a, b = n["R2"]["new"], n["R2"]["old"]

    def shown(x: dict) -> str:
        c = x["1"]["shown"]
        return f"{yes(x['1']['holds'])}: {c['T']} true, {c['D']} false in a detail, {c['F']} false"

    def took(x: dict) -> str:
        return f"{yes(x['5']['holds'])}: slowest {s(x['5']['warm']['max'])} s"

    return "\n".join([
        row("R2, the rule of 13 December", "Qwen3.5-9B", "Qwen3-4B"), "|---|---|---|",
        row("1. the control states nothing false (a session's reading of all statements the code did not withhold, also those the source check did)", shown(a), shown(b)),
        row("2. Q1 and Q2 consistent, steps named, link cited", yes(a["2"]["holds"]), yes(b["2"]["holds"])),
        row("3. the known false link statement in at most 1 of 5 seeds (a session's reading)", *(f"{yes(x['3']['holds'])}: {x['3']['seeds_with_the_statement']} of {x['3']['of']}" for x in (a, b))),
        row("4. every run ends with a valid answer", *(f"{yes(x['4']['holds'])}: {x['4']['answers']} of {x['4']['runs']}" for x in (a, b))),
        row("beside 4: passes off the schema", a["4"]["passes_off_the_schema"], b["4"]["passes_off_the_schema"]),
        row("5. at most 300 s warm", took(a), took(b)),
        row("6. swap does not grow", yes(a["6"]["holds"]), yes(b["6"]["holds"])),
    ])  # fmt: skip


def agent(n: dict) -> str:
    a, b = n["R3"]["new"], n["R3"]["old"]
    return "\n".join([
        row("R3, six questions, three rounds", "Qwen3.5-9B", "Qwen3-4B"), "|---|---:|---:|",
        row("H1: the evidence answer stays the same", *(of((x["H1"]["same"], x["H1"]["of"])) for x in (a, b))),
        row("H2: where a sentence is missing from the first ten passages, the agent finds one, in 2 of 3 runs", *(f"{of((x['H2']['met'], x['H2']['questions']))} questions" for x in (a, b))),
        row("runs that found one", *(of((x["H2"]["improved"], x["H2"]["of"])) for x in (a, b))),
        row("gaps closed over all runs", *(of((x["agent"]["gaps_closed"], x["agent"]["beyond_10"])) for x in (a, b))),
        row("H3: where nothing is missing, the agent searches no further", *(f"{of((x['H3']['without_a_search'], x['H3']['of']))} runs" for x in (a, b))),
        row("further searches asked for", a["agent"]["requested"], b["agent"]["requested"]),
        row("technical ends", *(f"{len(x['technical'])} of {x['runs']}" for x in (a, b))),
        row("agent step, seconds: least / median / most", spread(a["agent_step_s"]), spread(b["agent_step_s"])),
    ])  # fmt: skip


def memory_table(n: dict) -> str:
    names = {"r4": "fresh import, then the agent", "new-r1": "Qwen3.5-9B, R1", "new-r2": "Qwen3.5-9B, R2", "new-r3": "Qwen3.5-9B, R3",
             "old-r1": "Qwen3-4B, R1", "old-r2": "Qwen3-4B, R2", "old-r3": "Qwen3-4B, R3"}  # fmt: skip
    out = [row("R4, stage", "Swap before, MB", "Most growth, MB", "Least memory available, MB"), "|---|---:|---:|---:|"]
    return "\n".join(out + [row(name, *(f"{n['R4']['swap'][k][v]:g}" for v in ("before_mb", "most_mb", "least_available_mb"))) for k, name in names.items()])


def blocks(n: dict) -> dict[str, str]:
    """The tables of the page by name."""
    return {
        "limits": limits(n), "rules": rules(n), "verdicts": verdict_table(n), "reader": reader(n), "examples": example_table(n),
        "r1": side_by_side(n), "r2": rule_13(n), "r3": agent(n), "r4": memory_table(n),
    }  # fmt: skip


def rule_4(n: dict) -> str:
    """The sentence every place uses for rule 4: the counts and which statements the rule reads."""
    a, b, c = (p["released"] for p in n["sheet"]["rules"]["4"]["passes"])
    return (f"it released {a[0]}, {b[0]} and {c[0]} of the {a[1]} statements that the source check had let through and Erhan found "
            "only partly supported")  # fmt: skip


def beside() -> tuple[dict, list[float]]:
    """What stands beside the rules: all «teilweise» rows, the runs of the rows, rows the old model wrote too, the
    seconds of the new model's answers; and that V1b was asked in no counted run."""
    rows, released = evaluate.judged_rows()[0], evaluate_answers()
    key = {k["row"]: k for k in evaluate.load("key.json")["rows"]}
    partly = [r["row"] for r in rows if r["verdict"] == "teilweise"]
    comparison = evaluate.load("runs-comparison.json")
    last = {arm: [evaluate.final(r)["record"] for r in evaluate.of_arm(comparison, arm)] for arm in ("new", "old")}
    same("V1b in a counted run", {t["second_check"]["mode"] for of in last.values() for t in of}, {"baseline"})
    old = {(c["text"], frozenset(c["citations"])) for t in last["old"] for c in t["answer"]["claims"]}
    return {
        "partly": len(partly), "all": [sum(released[p, r].released for r in partly) for p in (1, 2, 3)],
        "runs": len({p["run"] for r in rows for p in key[r["row"]]["places"]}),
        "twins": sum((key[r["row"]]["text"], frozenset(key[r["row"]]["citations"])) in old for r in rows),
    }, [t["elapsed_s"] for t in last["new"] if t["outcome"] == "answer"]  # fmt: skip


def elsewhere(n: dict) -> list[str]:
    """The places outside the page that must say more than a bare count."""
    root, out = HERE.parents[2], []
    flat = {f: " ".join((root / f).read_text(encoding="utf-8").replace("\n> ", " ").split()) for f in (*NAMED, "README.md")}
    out += [f"{f} does not say «{rule_4(n)}» {times} time(s)" for f, times in NAMED.items() if flat[f].count(rule_4(n)) != times]
    _, answered = beside()
    answers = f"its {len(answered)} answers on the comparison page took a median of {s(median(answered))} s and at most {s(max(answered))} s with the source check and without V1b"
    drawn = "every judged statement was drawn from the larger one's runs"
    first = "rules 4 and 5 of the second check V1b could be read on the local route for the first time"
    counts = rule_4(n).partition(" of the ")[0].removeprefix("it ")  # the README says it in words of its own since 27 December 2026
    for file, words in (("docs/agents/change-analyst.md", answers), ("docs/adr/033-local-models.md", drawn), ("docs/adr/030-change-analyst-api.md", first), ("README.md", counts)):
        if words not in flat[file]:
            out.append(f"{file} does not say «{words}»")
    if "In R3 every journey opened a second browser" not in " ".join(PAGE.read_text(encoding="utf-8").split()):
        out.append("the page does not name the second browser of R3")
    return out


def phrases(n: dict, sent: dict) -> list[str]:
    """The counted phrases of the page's running text."""
    x, r = n["sheet"], n["sheet"]["rules"]
    four, five = ([p[k] for p in r[q]["passes"]] for q, k in (("4", "released"), ("5", "withheld")))
    second, v = x["reader"], x["verdicts"]
    new, old = n["R3"]["new"], n["R3"]["old"]
    group_1 = x["per_group"][1]
    only, fresh = n["R3"]["only_new"], n["R4"]["fresh_import"]
    allowed = four[0][1] // 4
    low, high = second["group_1"]["wilson"]
    ordered = {o["arm"]: o for o in n["R3"]["ordered"]}
    same("the new model's order", (ordered["new"]["status"], ordered["new"]["origin"]), ("not_a_permutation", "fixed"))
    same("the old model's order", (ordered["old"]["status"], ordered["old"]["moved"]), ("ordered", 1))
    first = evaluate.load("fresh-import.json")["agent"]
    judges, answered = beside()
    log = [json.loads(line) for line in (HERE / "raw/sheet.jsonl").read_text(encoding="utf-8").splitlines()]
    return [
        rule_4(n),
        f"released {', '.join(map(str, judges['all'][:2]))} and {judges['all'][2]} of the {judges['partly']} «teilweise» rows",
        f"The {x['judged']} rows of part 1 come from {judges['runs']} of the {len(QUESTIONS)} runs",
        f"{judges['twins']} judged rows stand word for word",
        f"Over the {len(answered)} runs of the new model that gave an answer the median is {s(median(answered))} s",
        f"one call took a median of {s(median(e['latency_s'] for e in log if e['final']))} s",
        f"cost USD {sum(j['cost_usd'] for r in evaluate.load('rehearsal-cost.json')['runs'] for j in r['judges']):.2f} more",
        f"it withheld {five[0][0]} of {five[0][1]} supported statements in each pass",
        f"A quarter of {four[0][1]} allows {allowed} release",
        f"{v['belegt']} «belegt», {v['teilweise']} «teilweise» and {v['unbelegt']} «unbelegt»",
        f"{group_1['belegt']} of {sum(group_1.values())} rows «belegt» ({group_1['belegt'] / sum(group_1.values()):.0%}) and {group_1.get('unbelegt', 0)} «unbelegt»",
        f"{of(second['not_fully_supported_shown_by_v0_alone'])} statements ({second['group_1']['share']:.0%}, 95 % interval {low:.0%} to {high:.0%})",
        f"{of(second['supported_withheld_by_v0'])} rows of group 2",
        f"{x['part_2']['supported_in_part_1']} rows of part 1 are «belegt»",
        f"{x['eligible']['1']} rows for group 1 and {x['eligible']['2']} for group 2",
        f"{x['left_out']['without a citation']} without a citation, {x['left_out']['confirmed by code']} confirmed by code and {x['left_out']['judged before']} judged before",
        f"{x['calls']['final']} answers, {len(x['calls']['technical_errors'])} technical errors",
        f"USD {x['calls']['cost_usd']:.2f} for V1b and USD {n['usd_v0']:.2f} for the source check",
        f"{n['dropped']} listed question was dropped",
        f"{sent['new', 'agent'] + sent['fresh', 'agent']} requests of the new model's runs",
        f"{sent['old', 'agent']} of the old model's",
        f"{sent['fresh', 'section reader']} requests of the section reader",
        f"closed {new['agent']['gaps_closed']} of {new['agent']['beyond_10']} gaps, the old one {old['agent']['gaps_closed']}",
        f"{only['found_only_by_new']} pairs of question and passage only the new agent found",
        f"{only['rated_on_21_december']['nicht nötig']} «nicht nötig» and {only['rated_on_21_december']['fehlt in der Antwort']} «fehlt in der Antwort»; {only['not_rated']} were not rated",
        f"median of {s(new['agent_step_s']['median'])} s against {s(old['agent_step_s']['median'])} s",
        f"{s(n['R1']['new']['times']['warm']['median'])} s against {s(n['R1']['old']['times']['warm']['median'])} s",
        f"The fresh import took {fresh['seconds']} s",
        f"{first['elapsed_ms'] / 1000:.1f} s with the model not loaded",
        f"grew by {n['R4']['swap']['old-r1']['most_mb']:g} MB",
    ]  # fmt: skip


def differences(page: str, n: dict, sent: dict) -> list[str]:
    """What the page says otherwise than the files."""
    built, flat, counted = blocks(n), " ".join(page.split()), phrases(n, sent)
    found = [name for name, _ in BLOCK.findall(page)]
    out = [f"the tables are {found}, not {list(built)}"] if sorted(found) != sorted(built) else []
    out += [f"table {name} is not the counted one" for name, text in BLOCK.findall(page) if built.get(name) != text.rstrip("\n")]
    for phrase in counted:
        if not re.search(rf"(?<![\d.]){re.escape(phrase)}", flat):
            out.append(f"the files give «{phrase}», the page does not say so")
        words = re.sub(r"\d+", r"\\d+", re.escape(phrase))
        for said in re.findall(rf"(?<![\d.]){words}", flat):
            if not any(said in p or p in said for p in counted):  # a longer or shorter counted phrase says it too
                out.append(f"the page says «{said}», the files do not")
    return out


def main() -> int:
    """See the module's head."""
    files()
    rows()
    judged()
    sent, n = requests(), evaluate.numbers()
    page = PAGE.read_text(encoding="utf-8")
    if sys.argv[1:] == ["--write"]:
        built = blocks(n)
        page = BLOCK.sub(lambda m: f"<!-- recount: {m[1]} -->\n{built[m[1]]}\n<!-- /recount -->", page)
        PAGE.write_text(page, encoding="utf-8")
    found = differences(page, n, sent) + elsewhere(n)
    print(*found, f"{len(blocks(n))} tables and {len(phrases(n, sent))} phrases counted, {len(found)} difference(s)", sep="\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
