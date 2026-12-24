"""Every number of the measurement, computed offline from the committed files. Nothing is asked here.

    python evaluate.py limits                 # the four limits, before the verdicts exist
    python evaluate.py numbers                # everything, once the verdicts and V1b's log exist

The arithmetic of rules 4 and 5 is the frozen one: ``judge_eval.sheet_rules`` itself reads the rows.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from statistics import median

from design import (
    ARMS, COLD_S, COMPARISON, CONTROL, DEMO_MEDIAN_S, DROPPED, ENOUGH, EVIDENCE, FLOOR_SUPPORTED, FLOOR_UNSUPPORTED,
    FOLDER, MOST_WITHOUT_ANSWER, READER, ROOT, SELECTIONS, SWAP_GROWTH_MB, TECHNICAL_AGENT_RUNS, WARM_S,
)  # fmt: skip

sys.path.insert(0, str(ROOT / "tools/commentary_rag"))
sys.path.append(str(EVIDENCE / "2026-12-21-search-ways/scripts"))

import judge_eval as je
import memory
import metrics

LABEL = je.VERDICTS  # belegt, teilweise, unbelegt to the frozen code's words


def load(name: str, folder: Path | None = None) -> dict:
    """One committed file."""
    return json.loads(((folder or FOLDER) / name).read_text(encoding="utf-8"))


def final(run: Mapping) -> Mapping:
    """The try that counts as the run."""
    return [t for t in run["tries"] if not t["halt"]][-1]


def of_arm(bundle: Mapping, arm: str) -> list[dict]:
    """The runs of one arm."""
    return [r for r in bundle["runs"] if r["arm"] == arm]


def as_sheet_runs(bundle: Mapping, arm: str) -> list[dict]:
    """The last tries of R1 as ``sheet.eligible`` reads them."""
    out = []
    for run in of_arm(bundle, arm):
        t = final(run)
        record = t["record"] or {"answer": None, "gate": {"statements": []}}
        out.append({"id": run["id"], "judge_failed": t["judge_failed"], "answer": record["answer"], "gate": record["gate"]})
    return out


# --- the limits, from NEW alone ----------------------------------------------------------------------------


def answered(t: Mapping) -> bool:
    """A valid answer; «insufficient_evidence» is one."""
    return t["record"] is not None and t["record"]["outcome"] == "answer"


def limit_1(comparison: Mapping) -> dict:
    """At most one in ten of the questions of R1 ends without a valid answer."""
    of = of_arm(comparison, "new")
    without = [r["id"] for r in of if not answered(final(r))]
    k, n = MOST_WITHOUT_ANSWER
    return {"without_answer": len(without), "questions": len(of), "runs": without, "holds": len(without) * n <= len(of) * k}


def times(tries: Sequence[Mapping]) -> dict:
    """Seconds as the API reports them, warm and cold apart, and the model's own share."""
    out = {}
    for name, cold in (("warm", False), ("cold", True)):
        of = [t for t in tries if t["cold"] is cold]
        seconds = [t["record"]["elapsed_s"] if t["record"] else t["seconds"] for t in of]
        share = [t["record"]["model"]["seconds"] / t["record"]["elapsed_s"] for t in of if t["record"] and t["record"]["elapsed_s"]]
        out[name] = {"runs": len(of), **_spread(seconds), "model_share_median": round(median(share), 3) if share else None}
    return out


def _spread(values: Sequence[float]) -> dict:
    if not values:
        return {"min": None, "median": None, "max": None}
    return {"min": round(min(values), 1), "median": round(median(values), 1), "max": round(max(values), 1)}


def limit_2(comparison: Mapping, rule: Mapping) -> dict:
    """Every run of the comparison path, each try counted, warm and cold."""
    made = times([t for b in (comparison, rule) for r in of_arm(b, "new") for t in r["tries"]])
    warm, cold = made["warm"]["max"] or 0, made["cold"]["max"] or 0
    return {**made, "holds": warm <= WARM_S and cold <= COLD_S}


def on_gpu(comparison: Mapping, rule: Mapping, page: Mapping, arm: str) -> dict:
    """After every run: what ``ollama ps`` lists runs wholly on the GPU, and after a run that asked the model
    the model is listed."""
    model, runs, not_so = ARMS[arm]["model"], 0, []
    tried = [(r["id"], t["ollama_ps"], True) for b in (comparison, rule) for r in of_arm(b, arm) for t in r["tries"]]
    tried += [(r["id"], r["ollama_ps"], bool(r["ollama_sent"])) for r in of_arm(page, arm)]
    for name, rows, asked in tried:
        runs += 1
        if any(row["processor"] != "100% GPU" for row in rows) or (asked and model not in {row["name"] for row in rows}):
            not_so.append(name)
    return {"runs": runs, "not_on_gpu": not_so}


def limit_3(comparison: Mapping, rule: Mapping, page: Mapping, samples: Sequence[Mapping], fresh: Mapping) -> dict:
    """Swap over the stages of NEW (R4's import and agent run, R1, R2, R3) and the GPU after every run."""
    grown = {s: g for s, g in memory.growth(samples).items() if s.startswith(("r4", "new-"))}
    gpu = on_gpu(comparison, rule, page, "new")
    fine = all(row["processor"] == "100% GPU" for row in fresh["ollama_ps"])
    held = all(g["most_mb"] <= SWAP_GROWTH_MB for g in grown.values()) and len(grown) == 4
    return {"stages": grown, "gpu": gpu, "fresh_import_on_gpu": fine, "holds": held and fine and not gpu["not_on_gpu"]}


def bare(answer: Mapping) -> str:
    """An evidence answer byte for byte but for its ID and creation time; nothing else in it is computed from them."""
    return json.dumps({k: v for k, v in answer.items() if k not in ("answer_id", "created_at")}, ensure_ascii=False)


def limit_4(page: Mapping, main: Mapping) -> dict:
    """The answers of the six questions against those of origin/main, and the technical ends of the agent."""
    of = [r for r in of_arm(page, "new") if r["order"] == "fest"]
    ended = [r for r in of if not r["technical"]]
    other = [r["id"] for r in ended if bare(page["bodies"][r["body"]]) != bare(main["answers"][r["selection"]])]
    seen = {r["selection"] for r in ended}
    agent = _last_journeys([r for r in of if r["way"] == "agent"])
    technical = [r["id"] for r in agent if r["technical"] or r["agent"]["technical"]]
    return {
        "compared": len(ended), "questions": len(seen), "other_than_main": other, "agent_runs": len(agent), "technical": technical,
        "holds": not other and seen == set(SELECTIONS) and len(agent) == 18 and len(technical) <= TECHNICAL_AGENT_RUNS,
    }  # fmt: skip


def _last_journeys(rows: Sequence[Mapping]) -> list[Mapping]:
    return list({r["id"]: r for r in rows}.values())  # the last try of each


def limits(files: Mapping[str, Mapping]) -> dict:
    """The four limits and which model the local route uses by them."""
    comparison, rule, page = (files[f"runs-{n}.json"] for n in ("comparison", "rule", "page"))
    out = {
        "L1": limit_1(comparison),
        "L2": limit_2(comparison, rule),
        "L3": limit_3(comparison, rule, page, files["memory.json"]["samples"], files["fresh-import.json"]),
        "L4": limit_4(page, files["answers-of-main.json"]),
    }
    held = all(v["holds"] for v in out.values())
    return {"limits": out, "all_hold": held, "arm": "new" if held else "old", "model": ARMS["new" if held else "old"]["model"]}


# --- R1 to R4 side by side -----------------------------------------------------------------------------------


def counts_1(comparison: Mapping, arm: str) -> dict:
    """R1: answers, statements and what the checks of today's code and V0 made of them. Runs in which a judge of
    V0 failed twice stay out of the counts of the checks."""
    of = of_arm(comparison, arm)
    last = [final(r) for r in of]
    judged = [t for t in last if t["record"] and not t["judge_failed"]]
    rows = [s for t in judged for s in t["record"]["gate"]["statements"] if s["where"] == "claims"]
    by = Counter((s.get("attribution") or {}).get("released_before") or s["confirmed_by"] for s in rows if _was_released(s))
    kinds = Counter(w["kind"] for t in judged for w in t["record"]["check"]["withheld_by_code"] if w["where"] == "claims")
    records = [t["record"] for t in last if t["record"]]
    return {
        "questions": len(of),
        "tries": sum(len(r["tries"]) for r in of),
        "repeated": [r["id"] for r in of if len(r["tries"]) > 1],
        "valid_answers": sum(map(answered, last)),
        "outcomes": dict(Counter(f"{r['outcome']}{' ' + r['detail'] if r['detail'] else ''}" for r in records)),
        "status": dict(Counter(r["status"] for r in records if r["outcome"] == "answer")),
        "judge_failed_twice": [r["id"] for r in of if final(r)["judge_failed"]],
        "statements": len(rows),
        "confirmed_by_code": by["brief"],
        "released_by_v0": sum(s["released"] and s["confirmed_by"] == "judges" for s in rows),
        "withheld_by_attribution": sum("attribution" in s and s["attribution"] is not None for s in rows),
        "contradicted_by_code": sum(n for k, n in kinds.items() if k != "uncited"),
        "contradicted_by_code_kinds": dict(kinds),
        "times": times(last),
        "tokens": {"input": _spread([r["input_tokens"] for r in records]), "output": _spread([r["output_tokens"] for r in records])},
        "searches": sum(r["searches"] for r in records),
        "usd_v0": round(sum(j["cost_usd"] for r in of for t in r["tries"] if t["record"] for j in t["record"]["source_check"]["judges"]), 4),
    }  # fmt: skip


def _was_released(s: Mapping) -> bool:
    return s["released"] or bool(s.get("attribution"))


STEPS = {"4700.00": re.compile(r"21[.,]6\D+16[.,]6"), "1368.00": re.compile(r"59[.,]4\D+64[.,]4")}
BOTH = (re.compile(r"4700\.00|Auftragstaxe"), re.compile(r"1368\.00|Neugeborenen-?\s?Screening", re.IGNORECASE))


def _supports(t: Mapping, question: Sequence[str]) -> dict:
    """Condition 2 on one greedy answer: the code's check, the steps it names, and whether a claim the check
    did not withhold names both positions and cites section 2.5."""
    record = t["record"] or {}
    held = {(w["where"], w["index"]) for w in (record.get("check") or {}).get("withheld_by_code", [])}
    claims = [c for n, c in enumerate((record.get("answer") or {"claims": []})["claims"]) if ("claims", n) not in held]
    linked = any(all(p.search(c["text"]) for p in BOTH) and any("/s2.5/" in pid for pid in c["citations"]) for c in claims)
    return {
        "consistent": answered(t) and not held,
        "with_v0": (record.get("check") or {}).get("status"),
        "steps": all(any(STEPS[p].search(c["text"]) for c in claims) for p in question if p in STEPS),
        "linked": linked if len(question) > 1 else None,
    }


def rule_13(rule: Mapping, samples: Sequence[Mapping], arm: str, reading: Mapping | None = None) -> dict:
    """R2: the six conditions of 13 December. 2, 4, 5 and 6 by code; 1 and 3 from a session's reading."""
    of = {r["id"].removeprefix(f"{arm}-r2-"): r for r in of_arm(rule, arm)}
    last = {k: final(r) for k, r in of.items()}
    second = {q: _supports(last[q.lower()], CONTROL[q]) for q in ("Q1", "Q2")}
    shapes = [s for t in last.values() if t["record"] for s in t["record"]["model"]["shapes"]]
    took = times([t for r in of.values() for t in r["tries"]])
    grown = memory.growth(samples).get(f"{arm}-r2")
    out = {
        "1": None if reading is None else reading["1"],
        "2": {**second, "holds": all(v["consistent"] and v["steps"] and v["linked"] is not False for v in second.values())},
        "3": None if reading is None else reading["3"],
        "4": {"answers": sum(map(answered, last.values())), "runs": len(last), "holds": all(map(answered, last.values())),
              "passes_off_the_schema": sum(s != "fits" for s in shapes),
              "outcomes": dict(Counter(f"{t['record']['outcome']} {t['record']['detail'] or ''}".strip() for t in last.values() if t["record"]))},
        "5": {**took, "holds": (took["warm"]["max"] or 0) <= WARM_S and (took["cold"]["max"] or 0) <= COLD_S},
        "6": {**(grown or {}), "holds": bool(grown) and grown["most_mb"] <= 0},
    }  # fmt: skip
    return out


def _as_record(run: Mapping, page: Mapping) -> dict:
    """A journey as the metrics of 21 December read one. The page of today draws the pair first and derived
    statements beside the cards: the cards are the answer's, in another order, and are counted in the answer's."""
    answer = page["bodies"][run["body"]]
    kinds = metrics._shown(answer)[1]
    drawn = Counter(u["kind"] for u in page["views"][run["view"]])
    drawn.pop("statement", None)
    if drawn != Counter(kinds):
        raise ValueError(f"{run['id']}: the page draws other cards than the answer holds")
    return {**run, "tag": run["id"], "route": "local", "answer": answer, "state": {"units": [{"kind": k} for k in kinds]}}


def page_metrics(page: Mapping, arm: str) -> dict:
    """R3 with the metrics M1, M5, M6 and M7 of 21 December and its hypotheses H1 to H3, on today's approvals.
    An agent run with a technical end closes no gap and is no renunciation; it stays out of M5 to M7."""
    of = _last_journeys([r for r in of_arm(page, arm) if r["order"] == "fest"])
    reference = {r["selection"]: (r["body"], r["view"]) for r in of if r["way"] == "einfach" and r["round"] == 1}
    same = [r["id"] for r in of if (r["body"], r["view"]) == reference.get(r["selection"])]
    usable = [r for r in of if not r["technical"] and not (r["agent"] or {}).get("technical")]
    questions = {}
    everything: dict[str, list] = {"einfach": [], "agent": []}
    for q in SELECTIONS:
        made = {w: [metrics.measure(_as_record(r, page)) for r in usable if r["selection"] == q and r["way"] == w] for w in everything}
        for way, rows in made.items():
            everything[way] += rows
        gap = made["einfach"][0]["beyond_10"] > 0
        improved, none = sum(r["improved"] for r in made["agent"]), sum(r["requested"] == 0 for r in made["agent"])
        questions[q] = {
            **{w: metrics._summary(rows) if rows else None for w, rows in made.items()},
            "stability": metrics._stability(made["agent"]),
            "H2": {"holds": improved >= 2, "improved": improved, "of": 3} if gap else None,
            "H3": None if gap else {"holds": none == 3, "without_a_search": none, "of": 3},
        }
    two, three = ([q[h] for q in questions.values() if q[h]] for h in ("H2", "H3"))
    return {
        "runs": len(of),
        "technical": [r["id"] for r in of if r not in usable],
        "outcomes": dict(Counter(r["agent"]["outcome"] for r in of if r["agent"])),
        "H1": {"holds": len(same) == len(of) == 36, "same": len(same), "of": len(of)},
        "H2": {"holds": all(x["holds"] for x in two), "questions": len(two), "met": sum(x["holds"] for x in two),
               "improved": sum(x["improved"] for x in two), "of": 3 * len(two)},
        "H3": {"holds": all(x["holds"] for x in three), "questions": len(three), "met": sum(x["holds"] for x in three),
               "without_a_search": sum(x["without_a_search"] for x in three), "of": 3 * len(three)},
        **{w: metrics._summary(rows) for w, rows in everything.items() if rows},
        "questions": questions,
        "agent_step_s": _spread([r["agent"]["elapsed_ms"] / 1000 for r in of if r["agent"]]),
    }  # fmt: skip


def only_new(page: Mapping) -> dict:
    """Passages the new agent found and neither the simple search nor the old agent, and how Erhan rated those
    of them that stood on his sheet of 21 December (version 2). No new rating is asked for."""

    def found(arm: str) -> set[tuple[str, str]]:
        return {
            (r["selection"], rank["passage_id"])
            for r in of_arm(page, arm) if r["agent"] for s in r["agent"]["searches"][1:] for rank in s["ranks"]
        }  # fmt: skip

    simple = {
        (q, rank["passage_id"])
        for r in page["runs"] if r["body"] and r["order"] == "fest" and (q := r["selection"])
        for s in page["bodies"][r["body"]]["search"]["runs"] for rank in s["ranks"]
    }  # fmt: skip
    new = found("new") - simple - found("old")
    ratings = rated()
    return {
        "found_only_by_new": len(new),
        "rated_on_21_december": dict(Counter(ratings[p] for p in new if p in ratings)),
        "not_rated": sum(p not in ratings for p in new),
    }


def rated() -> dict[tuple[str, str], str]:
    """(question, passage) to Erhan's mark in part C of the sheet of 21 December, version 2."""
    folder = EVIDENCE / "2026-12-21-search-ways"
    text = (folder / "sheet-erhan.md").read_text(encoding="utf-8")
    marks = {}
    for row, line in re.findall(r"^(C\d\d) (\[.+)$", text, flags=re.MULTILINE):
        (marks[row],) = (m.strip() for m in re.findall(r"\[x\] ([^·\[]+)", line))
    key = json.loads((folder / "sheet-key.json").read_text(encoding="utf-8"))["C"]
    return {(r["question"], r["passage_id"]): marks[r["row"]] for r in key}


# --- the sheet: rules 4 and 5, the floor, the two groups --------------------------------------------------------


class _Read:
    """Rows as the frozen ``sheet_rules`` reads a set: its name lets rule 4 be read."""

    name = "s2"

    def __init__(self, rows: Sequence[Mapping], released: Mapping[tuple[int, int], object], route: str = "local") -> None:
        self.units = [je.Unit(str(r["row"]), LABEL[r["verdict"]], "sheet", "not given", (je.Place("", route, 0),), "") for r in rows]
        self._released = released

    def decide(self, _variant: str, _reading: str, number: int, unit: je.Unit, _route: str) -> je.Decision:
        """V1b's own decision on a row in a pass."""
        found = self._released[number, int(unit.id)]
        return je.Decision(found.released, found.cause)


def rules(rows: Sequence[Mapping], released: Mapping, passes: Sequence[int] = (1, 2, 3)) -> dict:
    """Rule 4 on group 1 and rule 5 on both groups, per pass and over all three. ``rows`` are the judged rows
    with ``row``, ``group`` and ``verdict``."""

    def read(chosen: Sequence[Mapping], number: int) -> dict:
        return je.sheet_rules(_Read(chosen, released), "V1b", "own", number)["local"]

    first = [r for r in rows if r["group"] == 1]
    fourth, fifth, alone = [], [], []
    for n in passes:
        four, five, one = read(first, n)["4"], read(rows, n)["5"], read(first, n)["5"]
        fourth.append(four if four["released"][1] else {**four, "holds": None})
        fifth.append(five)
        alone.append(one)

    def over(each: Sequence[Mapping]) -> bool | None:
        held = [e["holds"] for e in each]
        return None if None in held else all(held)

    return {
        "4": {"passes": fourth, "holds": over(fourth), "of": fourth[0]["released"][1]},
        "5": {"passes": fifth, "holds": over(fifth), "of": fifth[0]["withheld"][1]},
        "5_group_1_alone_no_rule": [e["withheld"] for e in alone],
    }


def floor(rows: Sequence[Mapping]) -> dict:
    """The floor against a bad surprise, on the judged rows of group 1."""
    first = Counter(r["verdict"] for r in rows if r["group"] == 1)
    n = first.total()
    low = first["belegt"] < FLOOR_SUPPORTED * n
    high = first["unbelegt"] > FLOOR_UNSUPPORTED * n
    return {"rows": n, "verdicts": dict(first), "too_few_supported": low, "too_many_unsupported": high, "holds": n > 0 and not low and not high}


def for_a_reader(rows: Sequence[Mapping], released: Mapping, passes: Sequence[int] = (1, 2, 3)) -> dict:
    """What a reader of the comparison page sees: group 1 with V0 alone and with V1b, and what V0 withholds."""
    first, second = ([r for r in rows if r["group"] == g] for g in (1, 2))
    weak = [r for r in first if r["verdict"] != "belegt"]
    good = [r for r in first if r["verdict"] == "belegt"]
    through = {n: [r["row"] for r in weak if released[n, r["row"]].released] for n in passes}
    return {
        "group_1": je.proportion(len(weak), len(first)) if first else {"k": 0, "n": 0},
        "not_fully_supported_shown_by_v0_alone": [len(weak), len(first)],
        "shown_by_v0_and_v1b": {n: [len(through[n]), sum(released[n, r["row"]].released for r in first)] for n in passes},
        "supported_lost_to_v1b": {n: [sum(not released[n, r["row"]].released for r in good), len(good)] for n in passes},
        "unsupported_through": {n: [r["row"] for r in weak if r["verdict"] == "unbelegt" and r["row"] in through[n]] for n in passes},
        "supported_withheld_by_v0": [sum(r["verdict"] == "belegt" for r in second), len(second)],
        "group_2": dict(Counter(r["verdict"] for r in second)),
    }


def examples(rows: Sequence[Mapping], released: Mapping, passes: Sequence[int] = (1, 2, 3)) -> dict:
    """The first two rows of group 1, by row number, that V1b released in most passes although not fully
    supported, and that it withheld in most passes although supported."""
    first = sorted((r for r in rows if r["group"] == 1), key=lambda r: r["row"])

    def times_released(r: Mapping) -> int:
        return sum(released[n, r["row"]].released for n in passes)

    return {
        "released_not_fully_supported": [r["row"] for r in first if r["verdict"] != "belegt" and times_released(r) >= 2][:2],
        "withheld_supported": [r["row"] for r in first if r["verdict"] == "belegt" and times_released(r) <= 1][:2],
    }


def judged_rows(folder: Path = FOLDER) -> tuple[list[dict], dict]:
    """The rows Erhan judged with their group, and what is said of part 2."""
    import verdicts  # noqa: PLC0415

    blank = (folder / "blind-sheet.json").read_bytes()
    given, _ = verdicts.split((folder / "verdicts-erhan.json").read_text(encoding="utf-8"))
    if found := verdicts.problems(given, blank):
        raise SystemExit("\n".join(found))
    judged = verdicts.read(given)
    key = load("key.json", folder)["rows"]
    rows = [{"row": k["row"], "group": k["group"], "part": k["part"], **judged[k["row"]]} for k in key if k["row"] in judged]
    return rows, verdicts.part_2(json.loads(blank), judged)


def sheet_numbers(folder: Path = FOLDER) -> dict:
    """Everything read from Erhan's verdicts and V1b's three passes."""
    import second_passes  # noqa: PLC0415

    rows, part = judged_rows(folder)
    released = second_passes.answers()
    if set(released) != {(n, r["row"]) for n in second_passes.PASSES for r in rows}:
        raise SystemExit("V1b has not exactly one final answer per judged row and pass")
    per_group = {g: dict(Counter(r["verdict"] for r in rows if r["group"] == g)) for g in (1, 2)}
    return {
        "judged": len(rows), "verdicts": dict(Counter(r["verdict"] for r in rows)), "per_group": per_group, "part_2": part,
        "rules": rules(rows, released), "floor": floor(rows), "reader": for_a_reader(rows, released),
        "examples": examples(rows, released), "calls": second_passes.state(), "enough": ENOUGH,
    }  # fmt: skip


FILES = ("runs-comparison.json", "runs-rule.json", "runs-page.json", "memory.json", "answers-of-main.json", "fresh-import.json")


def numbers(folder: Path = FOLDER) -> dict:
    """Every number of the page."""
    files = {n: load(n, folder) for n in FILES}
    comparison, rule, page = files["runs-comparison.json"], files["runs-rule.json"], files["runs-page.json"]
    samples = files["memory.json"]["samples"]
    reading = load("session-reading.json", folder)["arms"] if (folder / "session-reading.json").exists() else {}
    out = {
        **limits(files),
        "dropped": DROPPED,
        "R1": {arm: counts_1(comparison, arm) for arm in ARMS},
        "R2": {arm: rule_13(rule, samples, arm, reading.get(arm)) for arm in ARMS},
        "R3": {arm: page_metrics(page, arm) for arm in ARMS} | {"only_new": only_new(page), "ordered": [
            {"arm": r["arm"], **{k: (r["ordered"] or {}).get(k) for k in ("status", "origin", "moved", "groups", "elapsed_ms", "technical")}}
            for r in page["runs"] if r["order"] == "modell"]},
        "R4": {"swap": memory.growth(samples), "gpu_old": on_gpu(comparison, rule, page, "old"),
               "fresh_import": {k: files["fresh-import.json"][k] for k in ("comparison", "reader", "seconds")}
               | {"same_as_stored": files["fresh-import.json"]["comparison"] == COMPARISON,
                  "reader_kept": files["fresh-import.json"]["reader"] == READER}},
        "sheet": {k: v for k, v in load("key.json", folder).items() if k != "rows"} | sheet_numbers(folder),
        "usd_v0": round(sum(j["cost_usd"] for b in (comparison, rule) for r in b["runs"] for t in r["tries"] if t["record"]
                            for j in t["record"]["source_check"]["judges"]), 4),
        "demo_shows_local_route": None,
    }  # fmt: skip
    slow = out["R3"][out["arm"]]["agent_step_s"]["median"]
    out["demo_shows_local_route"] = slow is not None and slow <= DEMO_MEDIAN_S
    return out


def main(argv: Sequence[str] | None = None) -> int:
    """See the module's head."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("limits", "numbers"))
    parser.add_argument("--folder", type=Path, default=FOLDER)
    args = parser.parse_args(argv)
    limits_only = args.command == "limits"
    made = limits({n: load(n, args.folder) for n in FILES}) if limits_only else numbers(args.folder)
    print(json.dumps(made, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
