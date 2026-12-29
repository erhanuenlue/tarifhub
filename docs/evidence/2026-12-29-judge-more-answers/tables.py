"""The tables of this page, made from results.json, afterwards.json and the results of 28 December. Offline.

    python3 docs/evidence/2026-12-29-judge-more-answers/tables.py          # writes them into README.md and tables.md
    python3 docs/evidence/2026-12-29-judge-more-answers/tables.py --check  # exit 1 when a table is another

Each table stands between <!-- table: NAME --> and <!-- /table -->. No figure in them is typed by hand.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERDICTS = ("ja", "teilweise", "nein")
SHOWN = {"astra-6.3 v0": "gpt-6.3-astra, V0", "astra-6.3 v1": "gpt-6.3-astra, V1", "luna v0": "gpt-6-luna", "jev v0": "jev-1.14.0"}
PAGES = ("README.md", "tables.md")
BLOCK = re.compile(r"<!-- table: ([\w-]+) -->\n.*?<!-- /table -->", re.DOTALL)


def load(name: str):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def row(*cells) -> str:
    return "| " + " | ".join(str(c) for c in cells) + " |"


def table(head: Sequence, rows: Sequence[Sequence], left: int = 1) -> str:
    """Markdown; the first ``left`` columns are text, the others figures."""
    return "\n".join([row(*head), "|" + "|".join(["---"] * left + ["---:"] * (len(head) - left)) + "|", *(row(*r) for r in rows)])


def num(value) -> str:
    """Two decimals, and no minus before a zero."""
    return "none" if value is None else f"{round(value, 2) + 0:.2f}"


def span(interval) -> str:
    return "none" if interval is None else f"{num(interval[0])} to {num(interval[1])}"


def part(share: dict) -> str:
    return f"{share['count']} of {share['of']}"


def passes(r: dict):
    """(name on the page, one pass) for every judge and pass, in the order of the rule."""
    for key, name in SHOWN.items():
        for p in r["judges"][key]["passes"]:
            yield key, f"{name}, pass {p['pass']}" if len(r["judges"][key]["passes"]) > 1 else name, p


# --- the results of the rule ----------------------------------------------------------------------------


def outcome(r: dict) -> str:
    v0 = r["judges"]["astra-6.3 v0"]
    kappa, false = ([p["kappa_main"] for p in v0["passes"]], [p["false_acceptance"]["accepted"] for p in v0["passes"]])
    return table(
        ("Threshold", "Pass 1", "Pass 2", "Pass 3", "Outcome"),
        [(f"kappa at least {r['thresholds']['kappa_min']}, over {kappa[0]['of']} main answers",
          *(f"{num(k['kappa'])} ({span(k['interval'])})" for k in kappa), f"**{v0['outcome']['kappa']}**"),
         (f"false acceptance at most {r['thresholds']['false_acceptance_max']}, over the {false[0]['of']} answers rated `nein`",
          *(f"{part(f)}: {num(f['share'])} ({span(f['interval'])})" for f in false), f"**{v0['outcome']['false_acceptance']}**")],
    )  # fmt: skip


def beside(r: dict) -> str:
    """This measurement beside E1 and the 20 of 26 December: three sets, never added."""
    old = load("../2026-12-28-judge-remeasure/results.json")
    rows = []
    for name, sums in (("E1, 11 December", "e1"), ("further 20, 26 December", "new_20")):
        of = [p[sums] for p in old["passes"]]
        nein = ", ".join(f"{p['author_nein']['ja'] + p['author_nein']['teilweise']} of {p['author_nein']['answers']}"
                         for p in old["passes"]) if sums == "new_20" else "no `nein`"  # fmt: skip
        rows.append((name, of[0]["answers"], ", ".join(num(o["kappa"]) for o in of), nein, "December's words"))
    main, strict = r["judges"]["astra-6.3 v0"]["passes"], [p["december_reading"] for p in r["judges"]["astra-6.3 v0"]["passes"]]
    for name, of in (("100 answers, December's strict reading", strict), ("100 answers, criterion of the rule", main)):
        rows.append((name, of[0]["kappa_main"]["of"], ", ".join(num(p["kappa_main"]["kappa"]) for p in of),
                     ", ".join(part(p["false_acceptance_part_1"]["accepted"]) for p in of),
                     "December's words" if of is strict else "the rule, section 3"))  # fmt: skip
    return table(("Answers", "Number", "Kappa, passes 1, 2, 3", "`nein` of the author accepted, passes 1, 2, 3", "Read by"), rows)


def added_rule(r: dict) -> str:
    rows = [(p["pass"], p["of"], p["only_v0_accepts"], p["only_v1_accepts"], f"{p['p']:.3f}",
             f"{p['author_ja_rejected_by_v1']} of {p['author_ja']}") for p in r["v0_against_v1"]["passes"]]  # fmt: skip
    return table(("Pass", "Answers the author rated `nein`", "only V0 accepts", "only V1 accepts", "p, sign test", "`ja` of the author that V1 calls `nein`"), rows)


def author(r: dict) -> str:
    a, rows = r["author"], []
    for name, of in (("main answers", a["main answers"]), ("all rated answers, with the reserve", a["all rated answers"]),
                     ("main answers, December's strict reading", a["december_reading"]["main answers"]),
                     ("all rated answers, December's strict reading", a["december_reading"]["all rated answers"]),
                     *((f"{model}, {which}", a["by_generator"][model][which]) for model in a["by_generator"]
                       for which in ("main answers", "all rated answers")),
                     *((f"{kind}, all rated", of) for kind, of in a["by_question"].items())):  # fmt: skip
        rows.append((name, of["of"], *(of[v] for v in VERDICTS)))
    return table(("Answers", "Number", *(f"`{v}`" for v in VERDICTS)), rows)


def judges(r: dict) -> str:
    rows = []
    for _, name, p in passes(r):
        k, a, f = p["kappa_main"], p["kappa_all"], p["false_acceptance"]
        rows.append((name, f"{num(k['kappa'])} ({span(k['interval'])})", f"{num(a['kappa'])} ({span(a['interval'])})",
                     f"{part(f['accepted'])} ({span(f['accepted']['interval'])})", f["as_ja"]["count"],
                     part(p["false_acceptance_part_1"]["accepted"]), a["no_judgement"]))  # fmt: skip
    first = next(passes(r))[2]
    return table(("Judge", f"Kappa, {first['kappa_main']['of']} main answers", f"Kappa, all {first['kappa_all']['of']}",
                  "`nein` accepted", "of these as `ja`", "`nein` accepted, part 1 alone", "No judgement"), rows)  # fmt: skip


def strict(r: dict) -> str:
    rows = []
    for _, name, p in passes(r):
        if d := p.get("december_reading"):
            f = d["false_acceptance"]["accepted"]
            rows.append((name, f"{num(d['kappa_main']['kappa'])} ({span(d['kappa_main']['interval'])})",
                         f"{num(d['kappa_all']['kappa'])} ({span(d['kappa_all']['interval'])})", f"{part(f)} ({span(f['interval'])})"))  # fmt: skip
    return table(("Judge", "Kappa, main answers", "Kappa, all rated", "`nein` accepted"), rows)


def unsupported(r: dict) -> str:
    rows = []
    for _, name, p in passes(r):
        u = p["unsupported_claim"]
        rows.append((name, part(u["overall_ja"]), part(u["citation_support_ja"]) if "citation_support_ja" in u else "not asked"))
    return table(("Judge", "`ja` overall", "`ja` for the citations"), rows)


def cells(t: list) -> list[str]:
    """One text per verdict of the author: the judge's ja / teilweise / nein, then what is no verdict, if there is any."""
    return [" / ".join(map(str, line[:3])) + (f" (pruefen {line[3]})" if line[3] else "") + (f" (none {line[4]})" if line[4] else "")
            for line in t]  # fmt: skip


def three_by_three(r: dict) -> str:
    rows = [(name, of, *cells(p[key]["table"])) for _, name, p in passes(r) for of, key in (("main", "kappa_main"), ("all", "kappa_all"))]
    return table(("Judge", "Answers", "Author `ja`", "Author `teilweise`", "Author `nein`"), rows, 2)


def apart(r: dict, key: str) -> str:
    rows = [(name, of, x["answers"], *cells(x["table"])) for _, name, p in passes(r) for of, x in p[key].items()]
    return table(("Judge", "Answers of" if key == "by_generator" else "Question", "Number", "Author `ja`", "Author `teilweise`", "Author `nein`"), rows, 2)


def same(r: dict) -> str:
    of = {k: r["judges"][k]["same_verdict_in_every_pass"] for k in ("astra-6.3 v0", "astra-6.3 v1")}
    return table(("Instruction", "Same verdict in all three passes"), [(SHOWN[k], part(s)) for k, s in of.items()])


def written(r: dict) -> str:
    rows = []
    for model, w in r["written"].items():
        for kind, of in (("main", "100 main answers"), ("reserve", "61 of the reserve")):
            out = w[kind]["fell_out"]
            rows.append((f"`{model}`", of, w[kind]["asked"], *out.values()))
    classes = next(iter(r["written"].values()))["main"]["fell_out"]
    return table(("Generator", "Part of", "Asked", *classes), rows, 2)


def calls(r: dict) -> str:
    rows = []
    for key, name in SHOWN.items():
        for c in r["calls"][key]:
            s = c["seconds"]
            rows.append((f"{name}, pass {c['pass']}", c["first_call"][11:19], c["last_reply"][11:19], c["calls"], len(c["technical_failures"]),
                         sum(c["unusable"].values()), f"{c['input_tokens']:,}", f"{c['output_tokens']:,}", f"{s['median']} / {s['max']}",
                         f"{c['cost_micro_usd'] / 1e6:.2f}"))  # fmt: skip
    for model, w in r["written"].items():
        s = w["seconds"]
        rows.append((f"answers of `{model}`", w["first_call"][11:19], w["last_reply"][11:19], w["calls"], sum(w["without_a_reply"].values()), "see above",
                     f"{w['input_tokens']:,}", f"{w['output_tokens']:,}", f"{s['median']:.1f} / {s['max']:.1f}", f"{w['cost_micro_usd'] / 1e6:.2f}"))  # fmt: skip
    return table(("Run", "First call (UTC)", "Last reply (UTC)", "Calls", "Technical failures", "Replies without a judgement", "Input tokens",
                  "Output tokens", "Seconds, median / max", "Cost (USD)"), rows)  # fmt: skip


# --- described afterwards --------------------------------------------------------------------------------

ROUTES = (("claude", "Claude"), ("local", "local"))


def his_two_answers(_: dict) -> str:
    rows = []
    for name, of in load("afterwards.json")["a_his_two_answers"].items():
        for which, part_of in (("a position in the question", of["asked_about_a_position"]), ("of these shown by the product today", of.get("shown_today"))):
            for route, shown in ROUTES if part_of else ():
                x = part_of[route]
                t, listed = x["table"], of["shown_today"]["statements_with_checks"][route] if which.startswith("of") else None
                rows.append((name, shown, which + (f" ({listed} have checks)" if listed is not None else ""), x["statements"],
                             *(" / ".join(str(t[s][f]) for f in ("ja", "unklar", "nein")) for s in t)))  # fmt: skip
        for route, shown in ROUTES if "no_position_in_the_question" in of else ():
            x = of["no_position_in_the_question"][route]
            if x["statements"]:
                rows.append((name, shown, "no position in the question", x["statements"], *x["support"].values()))
    return table(("Answers", "Route", "Statements", "Number", "belegt: ja / unklar / nein", "teilweise: ja / unklar / nein", "nicht belegt: ja / unklar / nein"), rows, 3)


def repeated(_: dict) -> str:
    rows = [(name, shown, x["statements"], x["different_ones"], x["standing_more_than_once"], *x["support_each_once"].values(), x["marked_in_two_ways"])
            for name, of in load("afterwards.json")["b_repeated_statements"].items() for route, shown in ROUTES for x in (of[route],)]  # fmt: skip
    return table(("Answers", "Route", "Statements", "Different ones", "Standing more than once", "belegt", "teilweise", "nicht belegt", "Marked in two ways"), rows, 2)


def whole(_: dict) -> str:
    rows = []
    for name, x in load("afterwards.json")["c_statement_and_whole_answer"].items():
        say = lambda v: " / ".join(str(v["verdicts"][k]) for k in VERDICTS)  # noqa: E731
        rows.append((name, *(f"{part(x[k])} ({num(x[k]['share'])})" for k in ("statements_belegt", "answers_ja")),
                     f"{x['every_statement_belegt']['answers']}: {say(x['every_statement_belegt'])}",
                     f"{x['without_a_statement']['answers']}: {say(x['without_a_statement'])}"))  # fmt: skip
    return table(("Answers", "Statements «belegt»", "Answers `ja`", "Every statement «belegt»: `ja` / `teilweise` / `nein`", "Without a statement: `ja` / `teilweise` / `nein`"), rows)


def reasons(_: dict) -> str:
    rows = [(why, name, x["answers"], ", ".join(map(str, x["numbers"])))
            for name, of in load("afterwards.json")["c_statement_and_whole_answer"].items()
            for why, x in of["every_statement_belegt_and_not_ja"].items()]  # fmt: skip
    return table(("What the remark says", "Answers", "Number", "Numbers on the sheet"), rows, 2)


TABLES = {"outcome": outcome, "beside": beside, "added-rule": added_rule, "author": author, "judges": judges, "strict": strict,
          "unsupported": unsupported, "three-by-three": three_by_three, "by-generator": lambda r: apart(r, "by_generator"),
          "by-question": lambda r: apart(r, "by_question"), "same": same, "written": written, "calls": calls,
          "two-answers": his_two_answers, "repeated": repeated, "whole": whole, "reasons": reasons}  # fmt: skip


def filled(pages: dict[str, str]) -> dict[str, str]:
    """The pages with every table as it is counted now. A table that stands on no page, on two, or is not known is an error."""
    results, names = load("results.json"), [n for text in pages.values() for n in BLOCK.findall(text)]
    if sorted(names) != sorted(TABLES):
        raise ValueError(f"tables missing, unknown or twice: {sorted(set(names) ^ set(TABLES)) or sorted(names)}")
    return {page: BLOCK.sub(lambda m: f"<!-- table: {m[1]} -->\n{TABLES[m[1]](results)}\n<!-- /table -->", text) for page, text in pages.items()}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="write nothing, compare")
    check = parser.parse_args(argv).check
    now = {page: (HERE / page).read_text(encoding="utf-8") for page in PAGES}
    made = filled(now)
    for page, text in made.items():
        if check:
            print(f"{page}:", "every table is the one counted" if text == now[page] else "a table is DIFFERENT")
        else:
            (HERE / page).write_text(text, encoding="utf-8")
    return int(check and made != now)


if __name__ == "__main__":
    sys.exit(main())
