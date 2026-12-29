"""Every number of this measurement, from the stored rankings, the export and places.json. No model, standard library only.

    python3 docs/evidence/2026-12-29-context-search/score.py          # exit 1 if results.json differs
    python3 docs/evidence/2026-12-29-context-search/score.py write    # writes results.json

The rules are in rule.md beside this file; both were committed before the questions were in.
"""

from __future__ import annotations

import hashlib
import json
import statistics
import sys
import types
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WILCOXON, PLACES = "experiments/context-search/wilcoxon.py", "experiments/context-search/data/places.json"
COUNTED_WITH = ("docs/evidence/2026-12-29-context-search/score.py", WILCOXON, PLACES)  # what decides a number after the run
_held = getattr(getattr(__spec__, "loader", None), "held", {})  # loaded by run.py: the bytes it has checked, never the disk
if missing := [name for name in COUNTED_WITH if ROOT / name not in _held and not (ROOT / name).is_file()]:
    raise SystemExit(f"refused: missing, and nothing works without it: {', '.join(missing)}")
READ = {name: _held.get(ROOT / name) or (ROOT / name).read_bytes() for name in COUNTED_WITH}  # read once, compared with rule.md, computed from

_test = types.ModuleType("wilcoxon")
exec(compile(READ[WILCOXON], WILCOXON, "exec"), _test.__dict__)  # from these bytes, not from a stored .pyc
CAP, wilcoxon = _test.CAP, _test.wilcoxon

LEVEL = Fraction(5, 100)
FEWEST = 30  # with fewer questions nothing is tested
KINDS = ("alltag", "abgelehnt", "zeit", "verlauf")
MEASURED = ("T", "U", "K")


# --- one question ------------------------------------------------------------------------------------------


def read_until(ranking: list[str], selections: list) -> int:
    """How many passages must be read, from the top, until everything needed is there; more than 30 counts as 30.

    ``selections[].[sentence].[possible place].[passage]``: a sentence is there when all passages of one of its places
    are read, a selection when all its sentences are, the question when one of its selections is."""
    at = {pid: n for n, pid in enumerate(ranking, start=1)}
    never = len(ranking) + CAP + 1  # a passage outside a restricted search
    return min(
        CAP,
        min(max(min(max(at.get(pid, never) for pid in place) for place in sentence) for sentence in selection) for selection in selections),
    )


def selections(task: dict) -> list[list[str]]:
    """The alternative selections that hold a sentence."""
    return [chosen for chosen in task["auswahl"] if chosen]


def counts(task: dict) -> bool:
    """Whether a question counts: finished, not struck, worded, and at least one selection with a sentence."""
    return bool(task["fertig"] and not task["gestrichen"] and (task["frage"] or "").strip() and selections(task))


def dissimilar(tasks: dict[str, dict]) -> list[str]:
    """In the sheet's order: a question is kept if no section of any of its selections belongs to one kept before."""
    kept, taken = [], set()
    for qid, task in tasks.items():
        sections = {sentence.rsplit("/", 1)[0] for chosen in selections(task) for sentence in chosen}
        if not sections & taken:
            kept.append(qid)
            taken |= sections
    return kept


# --- several questions ------------------------------------------------------------------------------------


def against(before: dict[str, int], after: dict[str, int], ids: list[str]) -> dict:
    """In how many questions ``after`` needs fewer passages than ``before``, more, or the same number."""
    differences = [before[q] - after[q] for q in ids]
    return {"fewer": sum(d > 0 for d in differences), "more": sum(d < 0 for d in differences), "same": differences.count(0)}


def test(before: dict[str, int], after: dict[str, int], ids: list[str]) -> dict:
    """The counts with the exact test and its direction."""
    p, fewer, more = wilcoxon([before[q] - after[q] for q in ids])
    direction = "fewer" if fewer > more else "more" if more > fewer else "none"
    return against(before, after, ids) | {"p": float(p), "rank_sums": [float(fewer), float(more)], "direction": direction, "below_level": p < LEVEL}


def describe(numbers: dict[str, int], ids: list[str]) -> dict:
    """Mean, median and how many questions are complete in the first 5 and the first 10."""
    values = [numbers[q] for q in ids]
    if not values:
        return {"questions": 0}
    return {
        "questions": len(values),
        "mean": round(statistics.mean(values), 2),
        "median": statistics.median(values),
        "first_5": sum(v <= 5 for v in values),
        "first_10": sum(v <= 10 for v in values),
    }


def group(numbers: dict[str, dict[str, int]], ids: list[str]) -> dict:
    """What stands beside the two comparisons, for some of the questions."""
    return {
        "arms": {arm: describe(numbers[arm], ids) for arm in MEASURED},
        "K_against_T": against(numbers["T"], numbers["K"], ids),
        "K_against_U": against(numbers["U"], numbers["K"], ids),
        "U_against_T": against(numbers["T"], numbers["U"], ids),
    }


def decide(numbers: dict[str, dict[str, int]], ids: list[str]) -> dict:
    """B1, K against T; then B2, K against U, tested only if B1 is shown in either direction."""
    if len(ids) < FEWEST:
        return {"tested": False, "why": f"fewer than {FEWEST} questions: described only"}
    b1, b2 = test(numbers["T"], numbers["K"], ids), test(numbers["U"], numbers["K"], ids)
    b1["shown"] = b1["below_level"]
    b2["role"] = "tested" if b1["shown"] else "hint only"
    b2["shown"] = b1["shown"] and b2["below_level"]
    return {"tested": True, "B1_K_against_T": b1, "B2_K_against_U": b2}


def origin(tasks: dict[str, dict]) -> dict:
    """Where the questions come from: proposals taken unchanged, reworded or struck, and questions written without one."""
    proposed = [t for t in tasks.values() if t["vorschlag"]]
    kept = [t for t in proposed if not t["gestrichen"]]
    same = sum((t["frage"] or "").strip() == t["vorschlag"].strip() for t in kept)
    own = [t for t in tasks.values() if not t["vorschlag"]]
    return {
        "proposed": len(proposed),
        "unchanged": same,
        "reworded": len(kept) - same,
        "struck": len(proposed) - len(kept),
        "self_written": sum(bool((t["frage"] or "").strip()) and not t["gestrichen"] for t in own),
        "self_written_empty_or_struck": sum(not (t["frage"] or "").strip() or t["gestrichen"] for t in own),
    }


def score(rankings: dict, export: dict, places: dict) -> dict:
    """All results from the stored files."""
    tasks = {qid: task for qid, task in export["tasks"].items() if counts(task)}
    needed = {qid: [[places[sentence] for sentence in chosen] for chosen in selections(task)] for qid, task in tasks.items()}
    numbers: dict[str, dict[str, int]] = {}
    for row in rankings["rows"]:
        if row["question"] in tasks:
            ranking = [rankings["passages"][n] for n in row["ranking"]]
            numbers.setdefault(row["arm"], {})[row["question"]] = read_until(ranking, needed[row["question"]])
    ids = list(tasks)
    if any(sorted(found) != sorted(ids) for found in numbers.values()) or not set(MEASURED) <= set(numbers):
        raise SystemExit("refused: the rankings do not hold every counted question in every arm")
    apart = dissimilar(tasks)
    by_kind = {kind: [q for q in ids if tasks[q]["art"] == kind] for kind in KINDS}
    by_origin = {"proposed": [q for q in ids if tasks[q]["vorschlag"]], "self_written": [q for q in ids if not tasks[q]["vorschlag"]]}
    return {
        "schema": "context-search-results/1",
        "sheet": origin(export["tasks"]) | {"tasks": len(export["tasks"]), "counted": len(ids)},
        "decision": decide(numbers, ids),
        "all": group(numbers, ids),
        "by_kind": {kind: group(numbers, some) for kind, some in by_kind.items()},
        "by_origin": {name: group(numbers, some) for name, some in by_origin.items()},
        "without_similar": group(numbers, apart),
        "described_only": {
            arm: describe(found, ids) | {"against_T": against(numbers["T"], found, ids), "against_K": against(numbers["K"], found, ids)}
            for arm, found in numbers.items()
            if arm not in MEASURED
        },
        "questions": {q: {"kind": tasks[q]["art"], "self_written": not tasks[q]["vorschlag"]} | {arm: found[q] for arm, found in numbers.items()} for q in ids},
    }


def changed(rule: str) -> list[str]:
    """The files of this count that are not as rule.md froze them."""
    frozen = rule.splitlines()
    return [name for name, data in READ.items() if f"{hashlib.sha256(data).hexdigest()}  {name}" not in frozen]


def main(write: bool) -> None:
    raw = {"export": (HERE / "export.json").read_bytes(), "places": READ[PLACES], "rule": (HERE / "rule.md").read_bytes()}
    rankings = json.loads((HERE / "rankings.json").read_text(encoding="utf-8"))
    for name, data in raw.items():
        if hashlib.sha256(data).hexdigest() != rankings["inputs_sha256"][name]:
            raise SystemExit(f"refused: the rankings belong to another {name}")
    if other := changed(raw["rule"].decode()):
        raise SystemExit(f"refused: not as rule.md froze it: {', '.join(other)}")
    results = score(rankings, json.loads(raw["export"]), json.loads(raw["places"]))
    text = json.dumps(results, ensure_ascii=False, indent=1) + "\n"
    if write:
        (HERE / "results.json").write_text(text, encoding="utf-8")
    elif (HERE / "results.json").read_text(encoding="utf-8") != text:
        raise SystemExit("results.json differs")
    print(json.dumps(results["decision"], indent=1))


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["write"]):
        raise SystemExit(__doc__)
    main(sys.argv[1:] == ["write"])
