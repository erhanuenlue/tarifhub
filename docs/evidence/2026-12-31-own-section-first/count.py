"""Counts part B by rule.md and says whether the change is taken over. Asks no model.

    scripts/analyst python docs/evidence/2026-12-31-own-section-first/count.py [--write | --tables]

Reads start.json, runs-claude.json, runs-local.json and, once the author has judged, judgement.json and sheet.json, all in
this folder. --write keeps the result as result.json, --tables prints it as the two tables of the page. Without either it
compares its result with result.json and ends with 1 if they differ.
"""

from __future__ import annotations

import json
import re
import sys
from itertools import combinations
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ARMS = ("before", "with_rule")
ROUNDS = {"claude": 10, "local": 5}
EDITION = "2026-07-01/"
REASONS = {
    # the sentence «the waiver must not raise what laboratories are paid» names the waiver too, and is no reason
    "Z37": (
        "p4/s2.4/1",
        (
            r"fees?.for.service",
            r"geeinigt|vereinbart|verzichtet|verzichten|nicht mehr|entfallen|entfällt|wegfallen|wegfällt|abgeschafft"
            r"|keine[nr]? .{0,3}fees?.for|keine[nr]? .*fees?.for.service.* mehr\b",
        ),
    ),
    "Z38": ("p4/s2.4/1", (r"Fehlanreiz",)),
    "Z02": ("p4/s2.4/2", (r"verursach",)),
    "Z04": ("p5/s2.4/2", (r"Hälfte|Wirtschaftlichkeit|Billigkeit|8 bis",)),
}
CONSEQUENCE = {"Z14": ("p6/s2.5/5", (r"1368\.00", r"64[.,]4"))}


def named(statements: list[dict], wanted: dict = REASONS) -> list[str]:
    """The approved sentences these statements name: one statement cites the passage and says the content."""
    return [
        row
        for row, (passage, patterns) in wanted.items()
        if any(
            EDITION + passage in s["citations"] and all(re.search(p, s["text"], re.IGNORECASE) for p in patterns)
            for s in statements
        )
    ]


def counted(runs: list[dict]) -> dict[str, list[dict]]:
    """Per arm the run that counts in each round: the last one of the round."""
    last = {(r["arm"], r["round"]): r for r in runs}
    if any(r["technical"] and r["attempt"] < 5 for r in last.values()):
        raise SystemExit("STOP: a broken run is not complete")
    return {arm: [last[key] for key in sorted(last) if key[0] == arm] for arm in ARMS}


def complete(route: str, runs: list[dict]) -> dict[str, list[dict]]:
    """Both the sheet and the decision need every round of both arms."""
    arms = counted(runs)
    if any([r["round"] for r in arms[arm]] != list(range(1, ROUNDS[route] + 1)) for arm in ARMS):
        raise SystemExit(f"STOP: the runs of the route {route} are not complete")
    return arms


def permutation(a: list[int], b: list[int]) -> float:
    """The exact two-sided permutation test on the difference of the means of two groups."""
    both, total, n = a + b, sum(a + b), len(a)
    # in whole numbers, so that equal differences stay equal
    seen = abs(sum(a) * len(both) - total * n)
    splits = [abs(sum(both[i] for i in pick) * len(both) - total * n) for pick in combinations(range(len(both)), n)]
    return sum(d >= seen for d in splits) / len(splits)


def arm_table(runs: list[dict]) -> dict:
    """The figures of one arm of one route."""
    shown = [named(r.get("shown", [])) for r in runs]
    return {
        "runs": len(runs),
        "reasons_shown": [len(n) for n in shown],
        "mean_shown": round(mean(len(n) for n in shown), 2),
        "by_reason": {row: sum(row in n for n in shown) for row in REASONS},
        "mean_written": round(mean(len(named(r.get("written", []))) for r in runs), 2),
        "statements_shown": sum(len(r.get("shown", [])) for r in runs),
        "statements_written": sum(len(r.get("written", [])) for r in runs),
        "runs_without_a_shown_statement": sum(not r.get("shown") for r in runs),
        "consequence_1368_shown": sum(bool(named(r.get("shown", []), CONSEQUENCE)) for r in runs),
        "different_answers": len({
            tuple((s["text"], tuple(s["citations"])) for s in r.get("written", [])) for r in runs
        }),
        "same_reasons": len({tuple(ids) for ids in shown}) == 1,
        "searches": sum(len(r.get("searches", [])) for r in runs),
        "output_tokens": sum((r.get("tokens") or {}).get("output_tokens", 0) for r in runs),
        "mean_seconds": round(mean(r.get("seconds") or 0 for r in runs), 1),
        "cost_usd": round(sum(r.get("cost_usd") or 0 for r in runs), 2),
    }


def part_a(start: dict) -> bool:
    """Whether the start changed as the rule expects it, and nowhere else."""
    s, own = start["summary"], start["questions"]["4700.00"]
    return (
        s["positions"] == 174
        and s["tasks_changed"] == ["4700.00"]
        and not s["fewer_with_rule"]
        and own["before"]["whole"] == []
        and own["with_rule"]["whole"] == sorted(REASONS)
    )


def judged(sheet: dict, judgement: dict) -> dict:
    """The author's three answers per route and arm: how many of them were yes."""
    if judgement["sheet"] != sheet["sheet"]:
        raise SystemExit("STOP: the judgement belongs to another sheet")
    out: dict = {}
    for answer in sheet["answers"]:
        own = judgement["antworten"][answer["id"]]
        if any(own.get(q) not in ("ja", "nein", "offen") for q in ("korrekt", "vollstaendig", "brauchbar")):
            raise SystemExit(f"STOP: answer {answer['id']} is not judged completely")
        cell = out.setdefault(answer["route"], {arm: {"answers": 0, "korrekt": 0, "vollstaendig": 0, "brauchbar": 0} for arm in ARMS})[answer["arm"]]
        cell["answers"] += 1
        for q in ("korrekt", "vollstaendig", "brauchbar"):
            cell[q] += own[q] == "ja"
    return out


def result(folder: Path = HERE) -> dict:
    """The whole count, and the decision as far as it can be made."""
    read = lambda name: json.loads((folder / name).read_text(encoding="utf-8"))  # noqa: E731
    first, starts = "1 the start changes only where it should", part_a(read("start.json"))
    if not starts and not any((folder / f"runs-{route}.json").exists() for route in ROUNDS):
        return {"points": {first: False}, "decision": "leave as it is"}  # part B is not run then
    routes = {}
    total = 0.0
    for route, rounds in ROUNDS.items():
        kept = read(f"runs-{route}.json")
        runs = kept["runs"]
        total += sum(r.get("cost_usd") or 0 for r in runs + kept.get("setup_errors", []))
        arms = complete(route, runs)
        tables = {arm: arm_table(arms[arm]) for arm in ARMS}
        for arm, cell in tables.items():
            cell["all_attempts_usd"] = round(sum(r.get("cost_usd") or 0 for r in runs if r["arm"] == arm), 2)
        b, w = tables["before"], tables["with_rule"]
        # answers that repeat each other are one observation, so there is nothing to test
        one_each = all(a["different_answers"] == 1 and a["same_reasons"] for a in (b, w))
        p = None if one_each else permutation(b["reasons_shown"], w["reasons_shown"])
        # over all rounds, in whole numbers: as a difference of two means, 1.4 - 0.4 comes out below 1.0
        gain = sum(w["reasons_shown"]) - sum(b["reasons_shown"])
        routes[route] = {
            **tables,
            "broken_attempts": {arm: sum(r["arm"] == arm and bool(r["technical"]) for r in runs) for arm in ARMS},
            "gain": round(gain / rounds, 2),
            "p": None if p is None else round(p, 5),
            "benefit": gain >= rounds and (p is None or p < 0.025),
            "no_harm": 2 * gain >= -rounds and w["runs_without_a_shown_statement"] <= b["runs_without_a_shown_statement"] + 1,
        }
    points = {
        first: starts,
        "2 a benefit on at least one route": any(r["benefit"] for r in routes.values()),
        "3 no harm in the count on either route": all(r["no_harm"] for r in routes.values()),
    }
    out = {"routes": routes, "points": points, "total_usd": round(total, 2)}
    if (folder / "judgement.json").is_file():
        out["judgement"] = judged(read("sheet.json"), read("judgement.json"))
        points["4 no harm in the author's judgement"] = all(
            r["with_rule"]["answers"] - r["with_rule"]["korrekt"] <= r["before"]["answers"] - r["before"]["korrekt"]
            for r in out["judgement"].values()
        )
        out["decision"] = "take over" if all(points.values()) else "leave as it is"
    elif all(r["with_rule"]["runs_without_a_shown_statement"] == ROUNDS[route] for route, r in routes.items()):
        out["decision"] = "leave as it is"  # there is no draft to judge, and no benefit either
    else:
        out["decision"] = "open: the author has not judged yet"
    return out


def tables(made: dict) -> str:
    """The count and the judgement as the page shows them."""
    names = {"claude": "Claude", "local": "local"}
    cells = [(route, arm) for route in ROUNDS for arm in ARMS]
    of = lambda route, arm, key: made["routes"][route][arm][key]  # noqa: E731
    rows = [
        ("Reasons shown per run, of 4", lambda r, a: ", ".join(map(str, of(r, a, "reasons_shown")))),
        ("Mean", lambda r, a: f"**{of(r, a, 'mean_shown'):.2f}**"),
        *((f"Runs that show `{row}`", lambda r, a, row=row: of(r, a, "by_reason")[row]) for row in REASONS),
        ("Runs without a shown statement", lambda r, a: of(r, a, "runs_without_a_shown_statement")),
        ("Mean in all statements written, shown or not", lambda r, a: f"{of(r, a, 'mean_written'):.2f}"),
        ("Statements shown, of written", lambda r, a: f"{of(r, a, 'statements_shown')} of {of(r, a, 'statements_written')}"),
        ("Runs that show the consequence for 1368.00", lambda r, a: of(r, a, "consequence_1368_shown")),
        ("Searches of the model, all runs", lambda r, a: of(r, a, "searches")),
        ("Different answers", lambda r, a: of(r, a, "different_answers")),
        ("Seconds per run, mean", lambda r, a: of(r, a, "mean_seconds")),
        ("Cost of counted runs, USD", lambda r, a: f"{of(r, a, 'cost_usd'):.2f}"),
        ("Cost including earlier attempts, USD", lambda r, a: f"{of(r, a, 'all_attempts_usd'):.2f}"),
    ]
    head = ["", *(f"{names[route]}, {'before' if arm == 'before' else 'with the change'}" for route, arm in cells)]
    lines = [head, ["---", *["---:"] * len(cells)], *([name, *(str(cell(*c)) for c in cells)] for name, cell in rows)]
    text = "\n".join("| " + " | ".join(line) + " |" for line in lines)
    for route, r in made["routes"].items():
        tested = "no test, one observation per version" if r["p"] is None else f"p = {r['p']}"
        text += f"\n\n{names[route]}: difference of the means {r['gain']:+.2f}, {tested}. Broken attempts: {r['broken_attempts']['before']} before, {r['broken_attempts']['with_rule']} with the change."
    if "judgement" in made:
        text += "\n\n| Drafts read | Correct | Complete | Useful |\n| --- | ---: | ---: | ---: |"
        for route, arm in cells:
            cell = made["judgement"].get(route, {}).get(arm)
            if cell and cell["answers"]:
                own = " | ".join(f"{cell[q]} of {cell['answers']}" for q in ("korrekt", "vollstaendig", "brauchbar"))
                text += f"\n| {names[route]}, {'before' if arm == 'before' else 'with the change'} | {own} |"
    return text


def main() -> None:
    made = result()
    if "--tables" in sys.argv[1:]:
        print(tables(made))
        return
    print(json.dumps(made, ensure_ascii=False, indent=1))
    path = HERE / "result.json"
    text = json.dumps(made, ensure_ascii=False, indent=1) + "\n"
    if "--write" in sys.argv[1:]:
        path.write_text(text, encoding="utf-8")
    elif not path.is_file() or path.read_text(encoding="utf-8") != text:
        raise SystemExit("DIFFERENT from result.json")
    else:
        print("THE SAME as result.json")


if __name__ == "__main__":
    main()
