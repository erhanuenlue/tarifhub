"""The measurement counted by rule.md. Offline, no model.

    scripts/analyst python <this file> --answers <file> --verdicts <file>                 # the author's answers only
    scripts/analyst python <this file> --answers <file> --verdicts <file> --open-results  # then the check's results

The verdicts are a JSON list (or an object with the list under «verdicts») of {id, supported, applies}: supported is
«belegt», «teilweise» or «nicht belegt», applies is «ja», «unklar» or «nein».

Without --open-results no result of the check is read. With too few cases on a route it stops there; when the reserve
selections are judged too and it is still too few, --reserve-judged opens the results and that route is «not decidable».
The cases have to be those the first pass was begun with, also for the first count. The reserve counts once, and only on a
route that had too few without it. The results need all three passes, complete, and a verdict on every statement that
counts. If the author was not given the statements the product withholds today,
--withheld-not-judged opens the results without them: they decide nothing, and the results say so. The results are printed
and written beside the answers.

Counted is one statement for one question. What an outcome counts for says ``position_check.OUTCOMES``, the table of the
development. Point 4 of the rule counts every call a route's decision rests on: its own and those of the controls.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure
import runner
from runner import FOLDER, pc

SUPPORTED, APPLIES = ("belegt", "teilweise", "nicht belegt"), ("ja", "unklar", "nein")
MIN_NOT_APPLYING, MIN_RIGHT, MIN_CONTROLS = 10, 30, 10
RESAMPLES, SEED = 2000, 20261229
CLASSES = ("not_applying", "right", "not_in_the_passage", "applies_but_not_fully_supported")


def reference(verdict: Mapping) -> str:
    """The author's two answers as one class of the rule."""
    if verdict["supported"] == "nicht belegt":
        return "not_in_the_passage"
    if verdict["applies"] != "ja":
        return "not_applying"
    return "right" if verdict["supported"] == "belegt" else "applies_but_not_fully_supported"


def verdicts(path: Path, rows: Sequence[Mapping]) -> dict[str, str]:
    """The class of every judged statement. An unknown id or answer is refused, and so is a missing verdict on a
    statement the check has a say in: leaving one out could make a figure nicer."""
    given = json.loads(path.read_text(encoding="utf-8"))
    given = given["verdicts"] if isinstance(given, dict) else given
    if len({v["id"] for v in given}) != len(given):
        raise SystemExit("refused: an id has two verdicts")
    if unknown := {v["id"] for v in given} - {r["id"] for r in rows}:
        raise SystemExit(f"refused: a verdict without a statement: {sorted(unknown)[0]}")
    for v in given:
        if v["supported"] not in SUPPORTED or v["applies"] not in APPLIES:
            raise SystemExit(f"refused: {v['id']}: unknown answer")
    return {v["id"]: reference(v) for v in given}


def case_counts(rows: Sequence[Mapping], known: Mapping[str, str]) -> dict:
    """The author's answers per route, for what the product shows today, and for the controls; whether they are enough."""
    out: dict = {"routes": {}}
    for route in measure.ROUTES:
        c = Counter(known.get(r["id"], "without_a_verdict") for r in rows if _of(route)(r) and r["shown_today"])
        out["routes"][route] = {
            "shown_today": {k: c[k] for k in (*CLASSES, "without_a_verdict")},
            "enough": c["not_applying"] >= MIN_NOT_APPLYING and c["right"] >= MIN_RIGHT,
        }
    c = Counter(known.get(r["id"], "without_a_verdict") for r in rows if measure.is_control(r))
    out["controls"] = {k: c[k] for k in (*CLASSES, "without_a_verdict")}
    return out


def reserve_allowed(every: Sequence[Mapping], known: Mapping[str, str], first: Collection[str]) -> None:
    """Refuse a reserve on a route that had enough cases without it: the rule runs it only where they were too few."""
    before = case_counts(measure.sorted_out([r for r in every if r["id"] in first])[0], known)["routes"]
    for route in measure.ROUTES:
        if before[route]["enough"] and any(r["id"] not in first and _of(route)(r) for r in every):
            raise SystemExit(f"refused: the route {route} had enough cases, its reserve does not count")


def _of(route: str) -> Callable[[Mapping], bool]:
    return lambda r: not measure.is_control(r) and r["route"] == route


# --- the figures ------------------------------------------------------------------------------------


def answer_of(row: Mapping) -> str:
    """The answer a statement stands in: its field ``answer``, else its id up to «#», else its question."""
    if row.get("answer"):
        return str(row["answer"])
    if "#" in row["id"]:
        return row["id"].rsplit("#", 1)[0]
    return json.dumps([row["route"], row["group"], row["edition"], row["positions"]])


def interval(rows: Sequence[Mapping], counts: Callable[[Mapping], bool]) -> list[float] | None:
    """The 95 % interval of a share, by drawing whole answers with replacement."""
    if not rows:
        return None
    answers: dict[str, list[int]] = {}
    for r in rows:
        of = answers.setdefault(answer_of(r), [0, 0])
        of[0] += counts(r)
        of[1] += 1
    drawn, groups = random.Random(SEED), [answers[k] for k in sorted(answers)]
    shares = []
    for _ in range(RESAMPLES):
        sample = drawn.choices(groups, k=len(groups))
        shares.append(sum(a for a, _ in sample) / sum(n for _, n in sample))
    shares.sort()
    return [round(shares[int(q * (RESAMPLES - 1))], 3) for q in (0.025, 0.975)]


def figure(rows: Iterable[Mapping], outcome: Mapping[str, str], wanted: str) -> dict:
    """How many of ``rows`` an arm withholds, by ``wanted`` («caught» or «lost») of OUTCOMES, and what that rests on."""
    rows = list(rows)

    def withheld(r: Mapping) -> bool:
        return r["id"] in outcome and getattr(pc.OUTCOMES[outcome[r["id"]]], wanted)

    kinds = Counter(outcome.get(r["id"], "confirmed_by_code") for r in rows)
    return {
        "statements": len(rows), "withheld": sum(map(withheld, rows)), "interval_95": interval(rows, withheld),
        "of_these_yes_without_a_quote_that_holds": kinds["unquoted"], "technical": kinds["technical"],
        "outcomes": dict(sorted(kinds.items())),
    }  # fmt: skip


def arms(rows: Sequence[Mapping], known: Mapping[str, str], outcome: Mapping[str, str]) -> dict:
    """Figures 1 to 3 for a set of statements: arm C (the check) and arm B (code only) on what the product shows today."""
    by_code = {i: "by_code" if o == "by_code" else "confirmed" for i, o in outcome.items()}
    of = {k: [r for r in rows if r["shown_today"] and known.get(r["id"]) == k] for k in CLASSES[:2]}
    return {
        name: {"not_applying": figure(of["not_applying"], what, "caught"), "right": figure(of["right"], what, "lost")}
        for name, what in (("check", outcome), ("code_only", by_code))
    }


def gate(rows: Sequence[Mapping], known: Mapping[str, str], outcome: Mapping[str, str]) -> dict:
    """Figure 5: every statement the model wrote, by the author's reference, and how many each arm shows. A call without a
    usable reply counts against the check here too: a right statement as not shown, every other one as shown. How many the
    product would withhold for that reason stands apart. So does every «ja» without a quote that holds."""
    out = {}
    for name in (*CLASSES, "without_a_verdict"):
        own = [r for r in rows if known.get(r["id"], "without_a_verdict") == name]
        shown = [r for r in own if r["shown_today"]]
        kinds = Counter(outcome.get(r["id"], "confirmed_by_code") for r in shown)
        passed = kinds["confirmed"] + kinds["confirmed_by_code"]
        out[name] = {
            "written": len(own), "shown_by_A": len(shown), "shown_by_B": len(shown) - kinds["by_code"],
            "shown_by_C": passed + (0 if name == "right" else kinds["technical"]),
            "without_a_usable_reply": kinds["technical"], "yes_without_a_quote_that_holds": kinds["unquoted"],
        }  # fmt: skip
    return out


def one_pass(rows: Sequence[Mapping], known: Mapping[str, str], outcome: Mapping[str, str]) -> dict:
    """Everything the rule reports of one pass."""
    controls = [r | {"shown_today": True} for r in rows if measure.is_control(r)]
    held = arms(controls, known, outcome)
    out: dict = {"routes": {}, "controls": held}
    for route in measure.ROUTES:
        own = [r for r in rows if _of(route)(r)]
        found = arms(own, known, outcome)
        called = [r["id"] for r in (*own, *controls) if outcome.get(r["id"], "by_code") != "by_code"]
        technical = sum(outcome[i] == "technical" for i in called)
        out["routes"][route] = {
            **found,
            "groups": {g: arms([r for r in own if r["group"] == g], known, outcome) for g in ("search", "p")},
            "whole_gate": gate(own, known, outcome),
            "calls": {"statements": len(called), "technical": technical},
            "points": points(found["check"], held["check"]["not_applying"], len(called), technical),
        }
    return out


def points(check: Mapping, controls: Mapping, called: int, technical: int) -> dict[str, bool]:
    """The four points of the rule, in whole numbers: no share is rounded before it is compared."""
    wrong, right = check["not_applying"], check["right"]
    return {
        "1_two_thirds_of_the_not_applying_withheld": wrong["statements"] > 0 and 3 * wrong["withheld"] >= 2 * wrong["statements"],
        "2_at_most_a_tenth_of_the_right_withheld": right["statements"] > 0 and 10 * right["withheld"] <= right["statements"],
        "3_four_fifths_of_the_not_applying_controls_withheld": controls["statements"] >= MIN_CONTROLS
        and 5 * controls["withheld"] >= 4 * controls["statements"],
        "4_at_most_two_percent_without_a_usable_reply": 50 * technical <= called,
    }


def decide(passes: Sequence[Mapping], enough: Mapping[str, bool]) -> dict[str, str]:
    """Per route: switched on only when every point holds in each of the three passes."""
    out = {}
    for route in measure.ROUTES:
        held = len(passes) == len(measure.PASSES) and all(all(p["routes"][route]["points"].values()) for p in passes)
        out[route] = "not decidable" if not enough[route] else "switched on" if held else "stays as it is"
    return out


def outcomes(answers: Path, number: int, rows: Sequence[Mapping], records: Mapping[str, Mapping]) -> dict[str, str]:
    """The outcome of every statement of a pass, from its ledger. An incomplete pass is refused."""
    if not measure.ledger_path(answers, number).exists():
        raise SystemExit(f"refused: pass {number} has not run")
    chosen, book = measure.prepared(rows, records), measure.ledger(answers, number)
    if not book.starts or book.starts[-1]["cases"] != measure.as_cases(measure.statements(answers, records)):
        raise SystemExit(f"refused: pass {number} was not run over these cases")
    for p in chosen:
        if any(r["request_sha256"] != p.sha256 for r in book.replies.get(p.case.id, ())):
            raise SystemExit(f"refused: pass {number} holds a reply to another request: {p.case.id}")
    found = runner.result(chosen, pc.question(), book)
    if not found.complete:
        raise SystemExit(f"refused: pass {number} is not complete")
    return {i: r.outcome for i, r in found.readings.items()}


def beside() -> dict:
    """The development figures of the frozen question, named as such, and what the author found on 18 December."""
    made = json.loads((FOLDER / "results.json").read_text(encoding="utf-8"))
    keys = ("pass", "caught", "not_tied", "lost", "right")
    return {
        "development_figures_on_known_cases": [{k: p[k] for k in keys} for p in made["passes"] if p["question"] == pc.question().id],
        "fully_supported_of_the_shown_statements_judged_on_18_december": [36, 71],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--verdicts", type=Path, required=True)
    parser.add_argument("--open-results", action="store_true")
    parser.add_argument("--reserve-judged", action="store_true", help="the reserve selections are judged too")
    parser.add_argument("--withheld-not-judged", action="store_true", help="the author was not given what the product withholds today")
    args = parser.parse_args(argv)
    measure.frozen()
    records = runner.commentary()
    every = measure.statements(args.answers, records)
    known = verdicts(args.verdicts, every)
    first = measure.same_cases(args.answers, every, reserve=args.reserve_judged)
    reserve_allowed(every, known, first)
    rows, out = measure.sorted_out(every, first)
    counts = case_counts(rows, known) | {"left_out": dict(sorted(Counter(out.values()).items()))}
    print(json.dumps({"the_authors_answers": counts}, ensure_ascii=False, indent=1))
    enough = {route: c["enough"] for route, c in counts["routes"].items()}
    if not all(enough.values()):
        print("too few cases:", ", ".join(route for route, held in enough.items() if not held))
        if not args.reserve_judged:
            return 2
    if not args.open_results:
        return 0
    unjudged = [r["id"] for r in rows if r["id"] not in known]
    needed = [r["id"] for r in rows if r["id"] in unjudged and (r["shown_today"] or measure.is_control(r) or not args.withheld_not_judged)]
    if needed:
        raise SystemExit(f"refused: {len(needed)} statements without a verdict, the first is {needed[0]}")
    passes = [one_pass(rows, known, outcomes(args.answers, n, rows, records)) for n in measure.PASSES]
    text = json.dumps(
        {"the_authors_answers": counts, "reserve_judged": args.reserve_judged, "statements_of_the_reserve": len(every) - len(first),
         "withheld_today_and_not_judged": len(unjudged), "passes": dict(zip(("1", "2", "3"), passes, strict=True)),
         "decision": decide(passes, enough), "beside_it": beside()},
        ensure_ascii=False, indent=1,
    ) + "\n"  # fmt: skip
    args.answers.with_name(f"{args.answers.stem}.check-results.json").write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
