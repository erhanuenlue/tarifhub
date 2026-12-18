"""What the five rules say about each variant of the second judge, and what no rule asks (#184):
computed offline from ``tables-*.json``, the raw logs and Erhan's labels, as JSON and as the blocks of
Markdown of the evaluation page.

    python tools/commentary_rag/judge_decision.py --write <folder of the measurement>

The tables are those ``judge_eval.py tables`` wrote into the same folder.

The rules are read from the tables as ``judge_eval`` computed them. Everything else here is input
for a decision and no rule: it was added on 17 December 2026, after the results of S1 were known
and before S2 and S3 were opened.

* ``verdicts``: each rule per variant as passed, failed or not readable, with its counts;
* ``examples``: the rows a variant gets wrong against the human reference;
* ``false_releases``: what a variant's own decision lets through on S3, over the denominators kept
  apart, with two release columns: what the gate of the runs released as recorded, and what today's
  gate releases when pass 1 is replayed;
* ``pair``: today's gate against today's gate with a variant on top, on the same statements, every
  withheld statement by what withheld it (``KINDS``);
* ``per_answer``: the same pair as a reader of one answer sees it;
* ``added``: what the pair adds per answer, counted where the product makes its calls (``asked``);
* ``in_place``: whether a variant in the place of today's judges releases more errors than on top.

A row of a sheet counts once per route, as in ``judge_eval``. The report refuses tables that leave a
variant out (``judge_eval.final``).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_replay
import judge_eval as je
import judge_runs as jr
import judge_tables as jt
import judge_v0 as v0
import second_check_replay as scr

PAGE = jr.ROOT / "docs/evidence/2026-12-17-judge-v2-evaluation.md"
# the measurement whose report is committed: that of F07 of the review of 352d7ce (gate version 7);
# the calls and release columns of 18 December corrected (#217) stand in 2026-12-18-visible-measure
MEASURED = gate_replay.MEASURED
DERIVED = MEASURED  # the measurement whose tables are read: the command's target
FILLED = {  # the sheets as Erhan judged them: his reason stands in the last column
    "s2": jr.EVIDENCE / "erhan/facts-guard-mixed-erhan-final.md",
    "s3": jr.EVIDENCE / "erhan/blind-sheet-new-questions-erhan-v1.md",
}
SHEETS = ("s2", "s3")
VARIANTS = je.NAMES[1:]
SAID = {"supported": "belegt", "partly": "teilweise", "false": "unbelegt"}
KINDS = {  # what withheld a statement: the judge's word, code on its quotes, or a failed call
    "judge_partly": "semantic",
    "judge_unsupported": "semantic",
    "judge_quote_invalid": "evidence",
    "judge_no_verdict": "technical",
}
# Rows of S3 whose «unbelegt» says nothing against an answer: two cite no passage, two are
# confirmed by the code on the amendment and cite a passage without their numbers.
NO_CITATION, CODE_CONFIRMED = ("r049", "r060"), ("r032", "r051")
PASSED, FAILED, UNREAD = "passed", "failed", "not readable"


_tables = cache(je.tables_in)


def tables(name: str) -> dict:
    """The tables of a set in the measurement DERIVED names."""
    return _tables(DERIVED, name)


@cache
def measured(name: str) -> je.Measured:
    """A labelled sheet with every stored answer."""
    return je.Measured(name, je.units(name))


@cache
def reasons(name: str) -> dict[str, str]:
    """Erhan's «Woran es liegt» per row."""
    out = {}
    for line in FILLED[name].read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().removeprefix("|").removesuffix("|").split(" | ")]
        if len(cells) >= 5 and cells[0].isdigit():
            out[f"r{int(cells[0]):03d}"] = " | ".join(cells[4:]).strip(" |")
    return out


@cache
def cited(name: str) -> frozenset[str]:
    """The rows that cite a passage: only these are put to a variant."""
    rows = json.loads(v0.KEYS[name].read_text(encoding="utf-8"))["rows"]
    return frozenset(f"r{r['nr']:03d}" for r in rows if r["citations"])


def _rows(per_pass: Sequence[Iterable[str]]) -> dict:
    """The rows of each pass, and those that stand in every pass."""
    passes = [sorted(p) for p in per_pass]
    return {"passes": passes, "every": sorted(set.intersection(*map(set, passes)))}


# --- the rules --------------------------------------------------------------------------------------


def _ruling(holds: Sequence[bool | None], n: int) -> str:
    """A rule holds only when it holds in every pass; one over no statement is not readable,
    although the code calls 0 of 0 held."""
    return UNREAD if not n or None in holds else PASSED if all(holds) else FAILED


def verdicts(variant: str, reading: str) -> dict:
    """Each rule's counts per pass and its ruling: 1 to 3 on S1, 4 on S2, 5 on both sheets."""
    first = tables("s1")["rules"][variant][reading]
    out = {
        "1": {
            "originals_withheld": [r["1"]["originals_withheld"] for r in first],
            "corrected_withheld": [r["1"]["corrected_withheld"] for r in first],
            "ruling": _ruling([r["1"]["holds"] for r in first], 6),
        }
    }
    for rule in ("2", "3"):
        counts = [r[rule]["withheld"] for r in first]
        out[rule] = {
            "withheld": counts,
            "ruling": _ruling([r[rule]["holds"] for r in first], counts[0][1]),
        }
    for route in je.ROUTES:
        for name, rule, counted in (
            ("s2", "4", "released"),
            ("s2", "5", "withheld"),
            ("s3", "5", "withheld"),
        ):
            of = [r[route][rule] for r in tables(name)["rules"][variant][reading]]
            out.setdefault(route, {})[f"{rule} {name}"] = {
                counted: [r[counted] for r in of],
                "ruling": _ruling([r["holds"] for r in of], of[0][counted][1]),
            }
    return out


def conclusion(of: Mapping, route: str) -> dict:
    """The rules a variant failed on a route, and those that cannot be read there."""
    every = {r: of[r]["ruling"] for r in ("1", "2", "3")}
    every |= {k: v["ruling"] for k, v in of[route].items()}
    return {
        "failed": [k for k, ruling in every.items() if ruling == FAILED],
        "not_readable": [k for k, ruling in every.items() if ruling == UNREAD],
    }


def supplement(variant: str) -> dict:
    """No rule: rule 5's count over both sheets together, and rule 4's arithmetic on the
    «teilweise» statements of S3."""
    out = {}
    for route in je.ROUTES:
        of = [tables(n)["rules"][variant]["own"] for n in SHEETS]
        both = [[r[route]["5"]["withheld"] for r in passes] for passes in zip(*of, strict=True)]
        rows = [
            je.decided(measured("s3"), variant, "own", p, route, measured("s3").units)
            for p in measured("s3").passes
        ]
        partly = [[d for u, d in decided if u.label == "partly"] for decided in rows]
        out[route] = {
            "5 over both sheets": [
                [sum(k), sum(n)] for k, n in (zip(*b, strict=True) for b in both)
            ],
            "4 on s3": [[sum(d.released for d in ds), len(ds)] for ds in partly],
        }
    return out


# --- the examples against the human reference -----------------------------------------------------------


def _columns() -> list[tuple[str, str, str]]:
    """Today's two judges, today's whole gate, and every variant's own decision."""
    return [("V0 judges", "V0", "own"), ("V0 gate", "V0", "on_top")] + [
        (v, v, "own") for v in VARIANTS
    ]


def examples(name: str) -> dict:
    """The insufficiently supported rows somebody releases, with the passes, and the «belegt» rows
    somebody withholds in every pass that has a decision, with the causes."""
    m, out = measured(name), {"released": [], "withheld": []}
    for route in je.ROUTES:
        for u in je._in(route, m.units):
            row = {"row": u.id, "route": route, "label": SAID[u.label], "text": u.text}
            found = {}
            for column, variant, reading in _columns():
                decided = {p: m.decide(variant, reading, p, u, route) for p in m.passes}
                known = {p: d for p, d in decided.items() if d is not None}
                through = [p for p, d in known.items() if d.released]
                if u.insufficient and through:
                    found[column] = through
                if not u.insufficient and known and not through:
                    found[column] = sorted({d.cause for d in known.values()})
            if found:
                row |= {"reason": reasons(name)[u.id], "by": found}
                out["released" if u.insufficient else "withheld"].append(row)
    return out


# --- beyond the rules -------------------------------------------------------------------------------------


def unanswered(name: str, route: str) -> list[int]:
    """Per pass the rows of a route on which a judge of today's check gave no usable verdict."""
    m, out = measured(name), []
    for number in m.passes:
        judged = (
            m.v0[p.answer, number]["verdicts"].get(f"claims:{p.index}", {})
            for u in je._in(route, m.units)
            for p in u.places
            if p.route == route
        )
        out.append(sum(any(v["relation"] is None for v in of.values()) for of in judged))
    return out


def v0_cited(name: str, route: str) -> dict:
    """Today's own decision over the statements that cite a passage. The plan gives one without a
    citation no own decision; ``judge_eval`` counts it for today's check, whose judges read it."""
    m = measured(name)
    chosen = [u for u in m.units if u.id in cited(name)]
    runs = [je.decided(m, "V0", "own", n, route, chosen) for n in m.passes]
    return {
        "false_releases": [je.figures(r)["false_releases"] for r in runs],
        "stability": je._stable(runs),
    }


@cache
def released_then(name: str) -> frozenset[tuple[str, int]]:
    """The claims (run, index) the gate of the runs released as they ran, from their records."""
    runs = {r["run_id"]: r for r in v0.new_runs()} if name == "s3" else {}
    return frozenset(
        (run_id, s["index"])
        for run_id in measured(name).answers
        for s in runs[run_id]["gate"]["statements"]
        if s["where"] == "claims" and s["released"]
    )


def false_releases(variant: str, route: str) -> dict:
    """What a variant's own decision releases on S3, over denominators kept apart: the «teilweise»
    statements, every insufficiently supported one with a citation, those of them the product can
    put to a judge (the code confirmed the others), and of these the ones a gate released: the gate
    of the runs as recorded, and today's gate replayed under the verdicts of pass 1. The two differ
    where a later gate decides otherwise."""
    m = measured("s3")
    bad = [u for u in je._in(route, m.units) if u.insufficient and u.id in cited("s3")]
    reach = [u for u in bad if not m.confirmed_by_code(u, route)]
    then = released_then("s3")
    groups = {
        "partly": [u for u in bad if u.label == "partly"],
        "with_citation": bad,
        "reachable": reach,
        "reachable_released_recorded": [
            u for u in reach if any((p.answer, p.index) in then for p in u.places if p.route == route)
        ],
        "reachable_released_today": [
            u for u in reach if m.decide("V0", "on_top", 1, u, route).released
        ],
    }

    def released(u: je.Unit, number: int) -> bool:
        decision = m.decide(variant, "own", number, u, route)
        return decision is not None and decision.released

    return {
        k: {
            "n": len(of),
            "rows": sorted(u.id for u in of),
            **_rows([[u.id for u in of if released(u, p)] for p in m.passes]),
        }
        for k, of in groups.items()
    }


def pair(name: str, variant: str, route: str) -> dict:
    """Today's gate against the gate with a variant on top, over the statements today's gate shows:
    what the pair withholds by ``KINDS``, what it confirms with valid quotes, and what it never
    asks about (confirmed by the code, or without a citation)."""
    m = measured(name)
    out: dict = {}
    for said, insufficient in (("insufficient", True), ("supported", False)):
        kept: dict[str, list[list[str]]] = defaultdict(lambda: [[] for _ in m.passes])
        for n, number in enumerate(m.passes):
            for u in je._in(route, m.units):
                if u.insufficient is not insufficient:
                    continue
                if not m.decide("V0", "on_top", number, u, route).released:
                    continue
                kept["shown_today"][n].append(u.id)
                after = m.decide(variant, "on_top", number, u, route)
                asked = u.id in cited(name) and not m.confirmed_by_code(u, route)
                kind = KINDS.get(after.cause) or ("confirmed" if asked else "not_asked")
                kept[kind][n].append(u.id)
        keys = ("shown_today", "semantic", "evidence", "technical", "confirmed", "not_asked")
        out[said] = {k: _rows(kept[k]) for k in keys}
    return out


def per_answer(variant: str) -> dict:
    """The pair over each answer of S3: statements shown before and after per pass, whether nothing
    is left, and the «belegt» rows a reader no longer sees in an answer that keeps others."""
    m, out = measured("s3"), {}
    held = {(p.answer, p.index): (u, p) for u in m.units for p in u.places}
    questions = {r["run_id"]: r for r in v0.new_runs()}
    for name, answer in m.answers.items():
        rows = [held[name, n] for n in range(len(answer.answer["claims"]))]
        before, after, lost = [], [], []
        for number in m.passes:
            now = [(u, m._at("V0", "on_top", number, u, p).released) for u, p in rows]
            then = [(u, m._at(variant, "on_top", number, u, p).released) for u, p in rows]
            before.append(sum(shown for _, shown in now))
            after.append(sum(shown for _, shown in then))
            lost.append(
                {
                    u.id
                    for (u, was), (_, still) in zip(now, then, strict=True)
                    if was and not still and not u.insufficient
                }
            )
        out[name] = {
            "route": questions[name]["route"],
            "positions": questions[name]["positions"],
            "statements": len(rows),
            "before": before,
            "after": after,
            "emptied": [bool(b) and not a for b, a in zip(before, after, strict=True)],
            "lost_supported": _rows(lost),
        }
    return out


@cache
def asked(name: str, answer: str, number: int) -> tuple[int, ...]:
    """The claims of an answer the product puts to the second judge in one pass: every statement
    the judges of today's check release, asked before the attribution reads the answer. Read from
    the second check's protocol of the product's own gate under that pass's verdicts."""
    kept = scr.enforced(measured(name), number, answer).protocol["second_check"]
    return tuple(
        s["index"]
        for s in kept["statements"]
        if s["where"] == "claims" and s["state"] != "not_asked"
    )


def added(name: str, variant: str, route: str) -> dict:
    """What the pair adds per answer, counted where the product makes its calls (``asked``), all
    calls of one answer side by side. A call is one the log holds, answered or failed; a statement
    the product asks whose call the log does not hold is replay coverage (``not_recorded``), never a
    call. ``not_shown_today``: the calls about statements today's gate does not show, by the cause it
    gives (``baseline``) and the one with the variant on top (``enforced``). Until 18 December only
    the statements still shown after the attribution were counted (F13 of the review of 352d7ce)."""
    m = measured(name)
    held = {(p.answer, p.index): (u, p) for u in m.units for p in u.places if p.route == route}
    answers = sorted({answer for answer, _ in held})
    per: dict[tuple[str, int], list[dict]] = defaultdict(list)
    count: Counter = Counter()
    hidden: dict[str, Counter] = {"baseline": Counter(), "enforced": Counter()}
    for answer in answers:
        for number in m.passes:
            for index in asked(name, answer, number):
                unit, place = held[answer, index]
                found = m.entries.get((variant, number, unit.id))
                if found is None:
                    count["not_recorded"] += 1
                    continue
                entry = found[0]
                per[answer, number].append(entry)
                count["answered" if entry["answer"] is not None else "failed"] += 1
                today = m._at("V0", "on_top", number, unit, place)
                if not today.released:
                    hidden["baseline"][today.cause] += 1
                    hidden["enforced"][m._at(variant, "on_top", number, unit, place).cause] += 1
    of = list(per.values())
    return {
        "answers": len(answers) * len(m.passes),
        "calls": count["answered"] + count["failed"],
        "answered": count["answered"],
        "failed": count["failed"],
        "not_recorded": count["not_recorded"],
        "not_shown_today": {mode: dict(c.most_common()) for mode, c in hidden.items()},
        **je._cost(
            [],
            [
                (
                    sum(e["cost_usd"] for e in es),
                    None if any(map(je._held, es)) else max(e["latency_s"] for e in es),
                )
                for es in of
            ],
        ),
    }


def shown_false(variant: str, reading: str, route: str) -> dict:
    """The «unbelegt» statements an answer of S3 shows, with and without the four rows whose label
    says nothing against the statement."""
    m = measured("s3")
    aside = {*NO_CITATION, *CODE_CONFIRMED}
    out: dict = {"all": [], "without_the_four": []}
    for number in m.passes:
        shown = [
            u.id
            for u in m.units
            for p in u.places
            if u.label == "false"
            and p.route == route
            and m._at(variant, reading, number, u, p).released
        ]
        out["all"].append(shown)
        out["without_the_four"].append([i for i in shown if i not in aside])
    return out


def in_place() -> dict:
    """Per set, route and variant the insufficiently supported and the supported statements shown
    on top of today's gate and in the place of today's judges, per pass; and whether in place ever
    releases more errors."""
    cells, holds = [], True
    for name in ("s1", *SHEETS):
        for route, parts in tables(name)["statement_level"].items():
            for part, variants in parts.items():
                for variant in VARIANTS:
                    of = {r: variants[variant][r]["passes"] for r in ("on_top", "in_place")}
                    errors = {r: [p["false_releases"]["k"] for p in ps] for r, ps in of.items()}
                    shown = {
                        r: [p["false_withholdings"]["n"] - p["false_withholdings"]["k"] for p in ps]
                        for r, ps in of.items()
                    }
                    pairs = zip(errors["in_place"], errors["on_top"], strict=True)
                    holds = holds and all(a <= b for a, b in pairs)
                    if part in ("all", "sheet"):
                        n = of["on_top"][0]
                        cells.append(
                            {
                                "set": name,
                                "route": route,
                                "variant": variant,
                                "errors": errors | {"n": n["false_releases"]["n"]},
                                "supported_shown": shown | {"n": n["false_withholdings"]["n"]},
                            }
                        )
    return {"never_more_false_releases": holds, "cells": cells}


def report() -> dict:
    """Everything the evaluation page states beyond the tables of the three sets."""
    readings = {v: je.READINGS[: 2 if v == "V0" else 3] for v in je.NAMES}
    rulings = {v: {r: verdicts(v, r) for r in of} for v, of in readings.items()}
    return {
        "_label": "REPLAY: computed offline from stored LIVE answers; development measurement",
        "rules": rulings,
        "conclusion": {
            v: {route: conclusion(rulings[v]["own"], route) for route in je.ROUTES}
            for v in je.NAMES
        },
        "supplement": {v: supplement(v) for v in je.NAMES},
        "examples": {name: examples(name) for name in SHEETS},
        "false_releases_s3": {v: {r: false_releases(v, r) for r in je.ROUTES} for v in je.NAMES},
        "pair": {v: {n: {r: pair(n, v, r) for r in je.ROUTES} for n in SHEETS} for v in VARIANTS},
        "per_answer": {v: per_answer(v) for v in VARIANTS},
        "added": {v: {n: {r: added(n, v, r) for r in je.ROUTES} for n in SHEETS} for v in VARIANTS},
        "shown_false": {
            v: {rd: {r: shown_false(v, rd, r) for r in je.ROUTES} for rd in of if rd != "own"}
            for v, of in readings.items()
        },
        "unanswered": {n: {r: unanswered(n, r) for r in je.ROUTES} for n in SHEETS},
        "v0_cited": {n: {r: v0_cited(n, r) for r in je.ROUTES} for n in SHEETS},
        "in_place": in_place(),
    }


# --- as text -----------------------------------------------------------------------------------------------


def _numbers(ids: Iterable[str]) -> str:
    return ", ".join(str(int(i[1:])) for i in ids)


def said(rows: Mapping) -> str:
    """The rows of three passes: those of every pass, then the others with their passes."""
    passes = rows["passes"]
    others = sorted({i for p in passes for i in p} - set(rows["every"]))
    parts = [_numbers(rows["every"])] if rows["every"] else []
    for i in others:
        at = ", ".join(str(n) for n, p in enumerate(passes, start=1) if i in p)
        parts.append(f"{_numbers([i])} (pass {at})")
    return "; ".join(parts) or "none"


def counted(rows: Mapping) -> str:
    """The counts per pass, and their rows."""
    number = jt.passes([len(p) for p in rows["passes"]])
    if number == "0":
        return number
    one = len({i for p in rows["passes"] for i in p}) == 1
    return f"{number} ({'row' if one else 'rows'} {said(rows)})"


def _of(cells: Sequence[Sequence[int]]) -> str:
    """``k of n`` per pass; the denominator of today's live run may differ from the later passes."""
    if len({n for _, n in cells}) == 1:
        return jt._of(cells)
    return " / ".join(f"{k} of {n}" for k, n in cells)


def _cell(of: Mapping) -> str:
    counts = " and ".join(_of(v) for k, v in of.items() if k != "ruling")
    if not (of.get("released") or of.get("withheld") or [[0, 1]])[0][1]:
        return "0 statements: not countable"
    return f"{counts}: {of['ruling']}"


def _concluded(of: Mapping) -> str:
    failed, unread = (
        list(dict.fromkeys(k.partition(" ")[0] for k in of[kind]))
        for kind in ("failed", "not_readable")
    )
    if failed:
        return f"failed {'rule' if len(failed) == 1 else 'rules'} {', '.join(failed)}"
    if unread:
        return f"failed none; rules {' and '.join(unread)} not readable"
    return "passed all five"


def rules_text(made: Mapping) -> str:
    """The rules per route: the variant's own decision, which counts, then the other readings."""
    parts = []
    keys = ("4 s2", "5 s2", "5 s3")
    heads = (
        "4: «teilweise» released, S2",
        "5: «belegt» withheld, S2",
        "5: «belegt» withheld, S3",
    )
    parts.append(
        "**Rules 1 to 3, the same on both routes (S1), own decision**\n\n"
        + jt.table(
            ("Variant", "1: originals and corrected texts withheld", "2: omissions withheld",
             "3: local sentence withheld"),
            [(v, *(_cell(of["own"][r]) for r in ("1", "2", "3"))) for v, of in made["rules"].items()],
        )
    )  # fmt: skip
    for route in je.ROUTES:
        parts.append(
            f"**Rules 4 and 5, {jt.ROUTE[route]} route, own decision, and the result over all five**\n\n"
            + jt.table(
                ("Variant", *heads, "All five rules"),
                [
                    (
                        v,
                        *(_cell(of["own"][route][k]) for k in keys),
                        _concluded(made["conclusion"][v][route]),
                    )
                    for v, of in made["rules"].items()
                ],
            )
        )
    parts.append(
        "**The other two readings, beside it**\n\n"
        + jt.table(
            ("Variant", "Reading", "1", "2", "3", "4, Claude S2", "5, Claude S2", "5, Claude S3"),
            [
                (
                    v,
                    jt.READING[reading],
                    *(_cell(of[reading][r]) for r in ("1", "2", "3")),
                    *(_cell(of[reading]["claude"][k]) for k in keys),
                )
                for v, of in made["rules"].items()
                for reading in of
                if reading != "own"
            ],
        )
    )
    parts.append(
        "**Supplementary lines, no rule**\n\n"
        + jt.table(
            ("Variant", "Route", "Rule 5 over both sheets together", "Rule 4's arithmetic on S3"),
            [
                (
                    v,
                    jt.ROUTE[route],
                    f"{_of(of[route]['5 over both sheets'])} withheld",
                    f"{_of(of[route]['4 on s3'])} released",
                )
                for v, of in made["supplement"].items()
                for route in je.ROUTES
            ],
        )
    )
    return "\n\n".join(parts) + "\n"


def statements_text(made: Mapping) -> str:
    """S2 and S3 by each variant's own decision, in short; the files hold every reading. Today's
    check is read over the statements that cite a passage, as a variant is (``v0_cited``)."""
    rows = []
    for name in SHEETS:
        of = tables(name)
        for route in je.ROUTES:
            for v, cell in of["statement_level"][route]["sheet"].items():
                technical = of["technical"].get(v, {}).get(route, {}).get("sheet", [])
                own = (
                    made["v0_cited"][name][route]
                    if v == "V0"
                    else {
                        "false_releases": [c["false_releases"] for c in cell["own"]["passes"]],
                        "stability": cell["own"]["stability"],
                    }
                )
                rows.append(
                    (
                        name.upper(),
                        jt.ROUTE[route],
                        v,
                        jt.counts(own["false_releases"]),
                        jt.counts([c["false_withholdings"] for c in cell["own"]["passes"]]),
                        jt.counts([own["stability"]]),
                        jt.passes(
                            [sum(c["no_usable_verdict"].values()) for c in technical]
                            or made["unanswered"][name][route]
                        ),
                        jt.passes([c["withheld_for_a_quote"] for c in technical] or ["no quotes"]),
                    )
                )
    head = ("Set", "Route", "Variant", "False releases", "False withholdings",
            "Same decision in all passes", "Without a usable verdict", "Withheld for a quote")  # fmt: skip
    return jt.table(head, rows) + "\n"


def answers_text(made: Mapping) -> str:
    """The product figures of S3: what a reader is shown, with and without the four rows whose
    label says nothing against the statement."""
    title, head, rows = jt._answers(tables("s3"))
    parts = [f"**{title}**\n\n" + jt.table(head, rows)]
    parts.append(
        "**«unbelegt» statements shown, with their rows, and without rows 32, 49, 51 and 60**\n\n"
        + jt.table(
            ("Variant", "Reading", "Route", "Shown", "Without the four rows"),
            [
                (
                    v,
                    jt.READING[reading],
                    jt.ROUTE[route],
                    counted(_rows(cell["all"])),
                    counted(_rows(cell["without_the_four"])),
                )
                for v, readings in made["shown_false"].items()
                for reading, routes in readings.items()
                for route, cell in routes.items()
            ],
        )
    )
    level = tables("s3")["answer_level"]
    parts.append(
        "**Why «belegt» statements of the answers are not shown**\n\n"
        + jt.table(
            ("Variant", "Reading", "Route", "Group of causes"),
            [
                (v, jt.READING[reading], jt.ROUTE[route],
                 jt._merged([p["routes"][route]["lost_by_group"] for p in passes]))
                for v, readings in level.items()
                for reading, passes in readings.items()
                for route in je.ROUTES
            ],
        )
    )  # fmt: skip
    outcomes = tables("s3")["outcomes"]
    parts.append(
        "**The answers themselves**\n\n"
        + jt.table(
            ("Route", "Refused", "Without a statement", "Statements per question"),
            [
                (
                    jt.ROUTE[route],
                    of["refused"],
                    of["without_statement"],
                    "; ".join(f"{q}: {n}" for q, n in of["statements"].items()),
                )
                for route, of in outcomes.items()
            ],
        )
    )
    return "\n\n".join(parts) + "\n"


def _quoted(text: str) -> str:
    return text.replace("|", "/").replace("\n", " ")


def examples_text(made: Mapping) -> str:
    """Per sheet the rows somebody gets wrong, with the counts above them."""
    parts = []
    columns = [c for c, *_ in _columns()]
    for name in SHEETS:
        of = made["examples"][name]
        counts = {
            kind: {
                route: Counter(c for r in of[kind] if r["route"] == route for c in r["by"])
                for route in je.ROUTES
            }
            for kind in of
        }
        m = measured(name)
        for kind, title, insufficient in (
            ("released", "insufficiently supported rows released in any pass", True),
            ("withheld", "«belegt» rows withheld in every pass", False),
        ):
            n = {
                r: sum(u.insufficient is insufficient for u in je._in(r, m.units))
                for r in je.ROUTES
            }
            parts.append(
                f"**{name.upper()}, {title}: how many**\n\n"
                + jt.table(
                    ("Route", "Of", *columns),
                    [
                        (jt.ROUTE[r], n[r], *(counts[kind][r][c] for c in columns))
                        for r in je.ROUTES
                    ],
                )
            )
            rows = [
                (
                    int(r["row"][1:]),
                    jt.ROUTE[r["route"]],
                    r["label"],
                    _quoted(r["text"]),
                    _quoted(r["reason"]) or "(no note)",
                    *(_by(r["by"].get(c)) for c in columns),
                )
                for r in of[kind]
            ]
            said_by = "passes" if kind == "released" else "cause"
            head = ("Row", "Route", "Label", "Statement", "Erhan's «Woran es liegt»")
            if rows:
                parts.append(
                    f"**{name.upper()}, {title}: which ({said_by} per column)**\n\n"
                    + jt.table((*head, *columns), rows)
                )
    return "\n\n".join(parts) + "\n"


def _by(found: Sequence | None) -> str:
    return ", ".join(map(str, found)) if found else ""


def beyond_text(made: Mapping) -> str:
    """The decision input no rule asks for: (a) to (e)."""
    parts = []
    keys = (
        "partly",
        "with_citation",
        "reachable",
        "reachable_released_recorded",
        "reachable_released_today",
    )
    for route in je.ROUTES:
        n = {k: made["false_releases_s3"]["V0"][route][k]["n"] for k in keys}
        parts.append(
            f"**(a) Released on S3 by the own decision, {jt.ROUTE[route]} route**\n\n"
            + jt.table(
                (
                    "Variant",
                    f"Of the {n['partly']} «teilweise» (a quarter is {n['partly'] / 4:g})",
                    f"Of the {n['with_citation']} insufficiently supported with a citation",
                    f"Of the {n['reachable']} the product can reach",
                    (
                        f"Of the {n['reachable_released_recorded']} of these the historical gate "
                        "released (recorded)"
                    ),
                    (
                        f"Of the {n['reachable_released_today']} of these today's gate releases "
                        "(replayed, pass 1)"
                    ),
                ),
                [
                    (v, *(counted(of[route][k]) for k in keys))
                    for v, of in made["false_releases_s3"].items()
                ],
            )
        )
    for said_as, title in (
        ("insufficient", "insufficiently supported statements today's gate shows"),
        ("supported", "«belegt» statements today's gate shows"),
    ):
        what = "blocked" if said_as == "insufficient" else "lost"
        parts.append(
            f"**(b, c) The product pair: {title}, and what the variant on top does with them**\n\n"
            + jt.table(
                ("Set", "Route", "Variant", "Shown today", f"{what.capitalize()}: semantic",
                 f"{what.capitalize()}: evidence", f"{what.capitalize()}: technical",
                 "Confirmed with valid quotes", "Not asked", f"{what.capitalize()} in every pass"),
                [
                    (name.upper(), jt.ROUTE[route], v, *_pair_row(made["pair"][v][name][route][said_as], said_as))
                    for name in SHEETS
                    for route in je.ROUTES
                    for v in VARIANTS
                ],
            )
        )  # fmt: skip
    parts.append(
        "**(b) The plan's fixed pair «V0 with V1b» (own decisions)**\n\n"
        + jt.table(
            ("Set", "Route", "Statements", "Both withhold", "Only V0", "Only V1b", "Neither"),
            [
                (name.upper(), jt.ROUTE[route], title,
                 *(jt.passes([p[k][f] for p in tables(name)["pairs"]["V0-V1b"][route]])
                   for f in ("both", "only_left", "only_right", "neither")))
                for name in SHEETS
                for route in je.ROUTES
                for k, title in (("caught", "insufficiently supported"), ("lost", "supported"))
            ],
        )
    )  # fmt: skip
    parts.append(
        "**(d) The pair per answer of S3**\n\n"
        + jt.table(
            ("Variant", "Route", "Positions", "Statements", "Shown today", "Shown by the pair",
             "Becomes empty", "Loses a «belegt» row"),
            [
                (v, jt.ROUTE[a["route"]], " and ".join(a["positions"]), a["statements"],
                 jt.passes(a["before"]), jt.passes(a["after"]),
                 jt.passes(["yes" if e else "no" for e in a["emptied"]]), said(a["lost_supported"]))
                for v, of in made["per_answer"].items()
                for a in sorted(of.values(), key=lambda a: (a["route"], a["positions"]))
            ],
        )
    )  # fmt: skip
    parts.append(
        "**(e) Added per answer by the calls the product makes (every statement the judges release, "
        "asked before the attribution reads the answer), side by side**\n\n"
        + jt.table(
            ("Variant", "Set", "Route", "Answers and passes", "Of these asked", "Calls",
             "Answered", "Failed", "Asked, no call in the log", "USD mean", "USD max",
             "Seconds mean", "Seconds max"),
            [
                (v, name.upper(), jt.ROUTE[route], of["answers"], *_added_row(of))
                for v, sets in made["added"].items()
                for name, routes in sets.items()
                for route, of in routes.items()
            ],
        )
    )  # fmt: skip
    parts.append(
        "**(e) Of these calls, those about statements today's gate does not show, by cause**\n\n"
        + jt.table(
            ("Variant", "Set", "Route", "Calls", "Today's gate (baseline)",
             "With the variant on top (enforced)"),
            [
                (v, name.upper(), jt.ROUTE[route], sum(of["not_shown_today"]["baseline"].values()),
                 _causes(of["not_shown_today"]["baseline"]),
                 _causes(of["not_shown_today"]["enforced"]))
                for v, sets in made["added"].items()
                for name, routes in sets.items()
                for route, of in routes.items()
            ],
        )
    )  # fmt: skip
    return "\n\n".join(parts) + "\n"


def _causes(counted: Mapping[str, int]) -> str:
    return ", ".join(f"{cause} {n}" for cause, n in counted.items()) or "none"


def _pair_row(of: Mapping, said_as: str) -> tuple:
    withheld = [
        {i for k in ("semantic", "evidence", "technical") for i in of[k]["passes"][n]}
        for n in range(len(of["shown_today"]["passes"]))
    ]
    every = _rows(withheld)["every"]
    plain: Callable = counted if said_as == "insufficient" else _few
    return (
        plain(of["shown_today"]),
        *(counted(of[k]) for k in ("semantic", "evidence", "technical")),
        plain(of["confirmed"]),
        counted(of["not_asked"]),
        counted(_rows([every])),
    )


def _few(rows: Mapping) -> str:
    """Counts alone, where the rows are too many to name."""
    return jt.passes([len(p) for p in rows["passes"]])


def _added_row(of: Mapping) -> tuple:
    cell = of["per_answer"]
    counts = (of["calls"], of["answered"], of["failed"], of["not_recorded"])
    if not cell:
        return (0, *counts, "none", "none", "none", "none")
    keys = ("usd_mean", "usd_max", "seconds_mean", "seconds_max")
    return (cell["n"], *counts, *(cell[k] for k in keys))


def place_text(made: Mapping) -> str:
    """On top against in place, per set and route."""
    of = made["in_place"]
    holds = "yes" if of["never_more_false_releases"] else "no"
    rows = [
        (
            c["set"].upper(),
            jt.ROUTE[c["route"]],
            c["variant"],
            *(f"{jt.passes(c['errors'][r])} of {c['errors']['n']}" for r in ("on_top", "in_place")),
            *(
                f"{jt.passes(c['supported_shown'][r])} of {c['supported_shown']['n']}"
                for r in ("on_top", "in_place")
            ),
            jt.passes(
                [
                    b - a
                    for a, b in zip(
                        c["supported_shown"]["on_top"],
                        c["supported_shown"]["in_place"],
                        strict=True,
                    )
                ]
            ),
        )
        for c in of["cells"]
    ]
    head = ("Set", "Route", "Variant", "False releases on top", "False releases in place",
            "«belegt» shown on top", "«belegt» shown in place", "More «belegt» in place")  # fmt: skip
    return (
        f"No more false releases in place than on top, in every set, route, group and pass: **{holds}**.\n\n"
        + jt.table(head, rows)
        + "\n"
    )


BLOCKS: dict[str, Callable[[Mapping], str]] = {
    "rules": rules_text,
    "statements": statements_text,
    "answers": answers_text,
    "examples": examples_text,
    "beyond": beyond_text,
    "place": place_text,
}


def text(made: Mapping) -> str:
    """Every block of the evaluation page as the files give it."""
    return je.blocks("Decision input", {name: block(made) for name, block in BLOCKS.items()})


def report_file(folder: Path) -> Path:
    """Where a measurement's folder holds this report; its blocks stand beside it."""
    return folder / PAGE.stem / "decision.json"


def main(argv: Sequence[str] | None = None) -> int:
    """Write ``decision.json`` and its blocks beside the tables they are read from."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--write", type=Path, metavar="FOLDER", required=True,
        help="the measurement's folder, with the tables of the three sets",
    )  # fmt: skip
    args = parser.parse_args(argv)
    target = report_file(args.write)
    gate_replay.allow(target, target.with_suffix(".md"))
    for name in ("s1", *SHEETS):  # all three, tables and raw logs, before anything is computed
        if left := je.tables_in(args.write, name)["not_complete"]:
            raise SystemExit(
                f"{name}: the tables leave out {', '.join(left)}; the decision report needs every "
                "variant (judge_eval.final)"
            )
        je.final(name)  # the report also reads the raw logs: every call of every variant
        try:
            je.today_s_check(name, [a.id for a in v0.SETS[name]()])
        except je.Incomplete as refused:
            raise SystemExit(f"{refused} (not complete)") from None
    global DERIVED
    DERIVED = args.write
    made = report()
    decision = json.dumps(made, ensure_ascii=False, indent=1) + "\n"
    gate_replay.write({target: decision, target.with_suffix(".md"): text(made)})
    print(f"wrote {target} and its blocks as Markdown")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
