"""DEVELOPMENT, no measurement: two ways to tell the reviewed reader what earlier history is, tried on cases already judged.

    scripts/analyst python trial.py plan       what is asked; no model
    scripts/analyst python trial.py run        the first instruction, A and B, three passes each; again to go on after a stop
    scripts/analyst python trial.py count      the table and which variant meets the four points; no model

``run`` needs TARIFHUB_ANTHROPIC_KEY. The answers stand in trial/answers, the table in trial/table.json. No number of it says
how good the reader is. The 46 cases that rule.md repeats (N01 to N16 and the 30 untouched ones of the experiment) are never
asked here. The four points are those of rule.md, «The trial».
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import demo_passages  # noqa: E402 - from the path above
import repeat  # noqa: E402 - it adds the paths of the product
from repeat import measure, score  # noqa: E402

VARIANTS, PASSES = ("base", "A", "B"), (1, 2, 3)
JULY = "2026-07-01"
NEVER = tuple((code, *sentence.split("/")) for code, listed in demo_passages.filed_away().items() for sentence in listed)
ALWAYS = (("c045", "", "S4"), ("c045", "", "S6"), ("1368.00", "2.5", "S16"))
LESS_FOUND = 3
TABLE = HERE / "trial/table.json"


def setup() -> tuple[dict, dict, dict, dict]:
    """The cases of one pass, his ticks on those of the experiment, the ten of July 2026 and his ticks there."""
    repeat.into(HERE / "trial")
    known = score.load(repeat.FIRST / "cases.json")
    new = {(c["edition"], c["section"], g["gid"]) for c in known["new"] for g in c["groups"]}
    july = {name: pair for name, pair in measure.pairs().items() if name.startswith(JULY)}
    july = {name: pair for name, pair in july.items() if (JULY, pair[0].number, pair[1].gid) not in new}
    cases = {name: measure.rr.case_of(group, section) for name, (section, group) in july.items()}
    cases |= measure._first("learn") | measure._first("select")
    first = score.load(score.FIRST / "judgement.json")["tasks"]
    by_hand = [c for c in cases if not c.startswith(JULY)]
    ticks, _ = score.judged(first, by_hand)
    a_cases = {c["id"]: c for c in known["known"] if c["edition"] == JULY}
    a_ticks, _ = score.judged(score.load(score.KNOWN)["tasks"], list(a_cases))
    for name in [c for c in by_hand if c not in ticks]:
        del cases[name]  # the ten of July 2026: asked as pairs of the import, judged on 24 December
    return cases, ticks, a_cases, a_ticks


def use(variant: str) -> None:
    repeat.use("1" if variant == "base" else variant)


def shown_of(cases: dict, done: dict) -> tuple[dict, int]:
    """Per case and section the sentences shown as a reason, by the import's own rules for July 2026."""
    rr = measure.rr
    july = {name: measure._pair_reading(name, done[name]) for name in cases if name.startswith(JULY)}
    linked = measure._shown(JULY, list(july.values()), hold=rr.hold, role_of=rr.roles)
    out = {(JULY, *key): set(quotes["reasons"]) for key, quotes in linked.items()}
    out |= {name: set(done[name].kept) if done[name].status == "read" else set() for name in cases if name not in july}
    return out, sum(r.status != "read" for r in done.values())


def table() -> dict:
    """What the four points need, per variant, from the stored answers alone."""
    cases, ticks, a_cases, a_ticks = setup()
    groups_of = measure.steps()[JULY][0]
    gid = {p: next(g.gid for g in groups_of if p in g.positions) for p in ("4700.00", "1368.00")}
    out = {}
    for variant in VARIANTS:
        use(variant)
        row = {"cases": 0, "wrong": 0, "found": 0.0, "ticked": 0, "error_free": 0, "unread": 0, "never": {}, "always": {}, "wrong_where": {}}
        for number in PASSES:
            done = measure.read(f"{variant}-{number}", None, cases, say=lambda *_: None)
            shown, unread = shown_of(cases, done)
            row["unread"] += unread
            for name, points in (("never", NEVER), ("always", ALWAYS)):
                for case, section, sid in points:
                    label = f"{case} {section + '/' if section else ''}{sid}"
                    there = sid in (shown[JULY, section, gid[case]] if section else shown[case])
                    row[name][label] = row[name].get(label, 0) + there
            results = {c: score.compare({"": {"reasons": shown[c], "status": done[c].status}}, t) for c, t in ticks.items()}
            for c, t in a_ticks.items():
                groups = {}
                section = a_cases[c]["section"]
                for group in a_cases[c]["groups"]:
                    group_id = group["gid"]
                    reading = done.get(f"{JULY}/s{section}/{group_id}")
                    groups[group_id] = {
                        "reasons": shown.get((JULY, section, group_id), set()),
                        "status": reading.status if reading else "not_asked",
                    }
                results[c] = score.compare(groups, t)
            for c, r in results.items():
                row["wrong"] += len(r["wrong"])
                row["found"] += sum(r["found"].values())
                row["ticked"] += len(r["found"])
                row["error_free"] += r["error_free"]
                for sid in r["wrong"]:
                    row["wrong_where"][f"{c} {sid}"] = row["wrong_where"].get(f"{c} {sid}", 0) + 1
            row["cases"] = len(results)
        row["never"] = {label: n for label, n in row["never"].items() if n}  # of all that are watched, those that were shown
        row["found"] = round(row["found"], 2)
        out[variant] = row
    return out | {"goes_on": goes_on(out)}


def goes_on(found: dict) -> str | None:
    """The variant that meets all four points; it also writes into each which ones it meets."""
    base = found["base"]
    for variant in ("A", "B"):
        r = found[variant]
        r["meets"] = {
            "1 earlier history is no reason": not any(r["never"].values()),
            "2 the three reasons stay": all(n >= 2 for n in r["always"].values()),
            "3 nothing lost elsewhere": r["wrong"] <= base["wrong"] and r["found"] >= base["found"] - LESS_FOUND,
            "4 read": r["unread"] <= 1,
        }
    good = [v for v in ("A", "B") if all(found[v]["meets"].values())]
    return min(good, key=lambda v: (found[v]["wrong"], -sum(found[v]["always"].values()), -found[v]["found"], v)) if good else None


def main(args: list[str]) -> None:
    if len(args) != 1 or args[0] not in ("plan", "run", "count"):
        raise SystemExit(__doc__)
    if args[0] == "count":
        found = {"kind": "DEVELOPMENT, no measurement"} | table()
        TABLE.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(found, ensure_ascii=False, indent=1))
        print("GOES ON:", found["goes_on"] or "none, the reader stays off")
        return
    cases, ticks, a_cases, _ = setup()
    print(f"DEVELOPMENT: {len(cases)} changes a pass, {len(ticks) + len(a_cases)} of them judged cases, {len(VARIANTS)} instructions, {len(PASSES)} passes")
    if args[0] == "plan":
        return
    if not os.environ.get("TARIFHUB_ANTHROPIC_KEY"):
        raise SystemExit("STOP: TARIFHUB_ANTHROPIC_KEY is not set")
    if TABLE.exists():
        raise SystemExit("STOP: the trial is counted already; there is one round")
    _lock = repeat.alone()
    for number in PASSES:  # the three take turns, so that none has the better hour
        for variant in VARIANTS:
            use(variant)
            measure.read(f"{variant}-{number}", measure._model(), cases)
    print("DONE. Now: count")


if __name__ == "__main__":
    main(sys.argv[1:])
