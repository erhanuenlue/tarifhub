"""Recounted afterwards («nachträglich»): the same results, with cases that belong together counted as one.

    python3 docs/evidence/2026-12-29-logic-check/recount.py          # exit 1 if recount.json differs
    python3 docs/evidence/2026-12-29-logic-check/recount.py write    # writes recount.json

Decided after every result was known, so it is no part of any rule and replaces no result. It reads stored files only,
asks no model and shares no code with the scripts that computed the results. The test is the exact two-sided sign-flip
test: the sign of a whole group turns at once, and every combination of signs is counted. With one case per group it is
the sign test (readers) or the Wilcoxon signed-rank test (search) of the rules.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Hashable, Iterable, Mapping
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EVIDENCE = ROOT / "docs/evidence"


def read(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def p_value(sums: Iterable[int]) -> float:
    """Two-sided p over all sign combinations of the sums that are not zero."""
    values = [s for s in sums if s]
    reached = Counter({0: 1})
    for value in values:
        turned: Counter = Counter()
        for total, ways in reached.items():
            turned[total + value] += ways
            turned[total - value] += ways
        reached = turned
    observed = abs(sum(values))
    return sum(
        ways for total, ways in reached.items() if abs(total) >= observed
    ) / 2 ** len(values)


def grouped(difference: Mapping[str, int], group: Callable[[str], Hashable]) -> dict:
    """The groups, those ahead and behind by their sum, and p."""
    sums: dict[Hashable, int] = defaultdict(int)
    for case, value in difference.items():
        sums[group(case)] += value
    return {
        "groups": len(sums),
        "ahead": sum(v > 0 for v in sums.values()),
        "behind": sum(v < 0 for v in sums.values()),
        "p": round(p_value(sums.values()), 5),
    }


def readers() -> dict:
    """Three comparisons on the same 30 changes: single changes, and the changes of one section as one."""
    changes = {
        c["id"]: c
        for c in read("experiments/reason-review/data/cases.json")["changes"]
        if c["group"] == "untouched"
    }
    arms = read("docs/evidence/2026-12-28-reason-review/results.json")["arms"]
    free = {arm: set(arms[arm]["error_free_changes"]) for arm in ("S", "L", "SC")}
    passes = read("docs/evidence/2026-12-29-reviewed-reader/result.json")["cases"]
    free["import"] = {
        c for c in changes if sum(bool(passes[p][c]["error_free"]) for p in "123") >= 2
    }

    def section(change: str) -> tuple[str, str]:
        return changes[change]["edition"], changes[change]["section"]

    out = {}
    for name, first in (
        ("larger model", "L"),
        ("critic", "SC"),
        ("reader of the import", "import"),
    ):
        difference = {c: (c in free[first]) - (c in free["S"]) for c in changes}
        out[f"{name} against the small reader"] = {
            "error_free": [len(free[first]), len(free["S"])],
            "each change": grouped(difference, lambda c: c),
            "changes of one section together": grouped(difference, section),
        }
    return out


class Linked:
    """Questions that share a key, directly or over other questions, fall into one group."""

    def __init__(self, keys: Mapping[str, Iterable[Hashable]]) -> None:
        self.above: dict[Hashable, Hashable] = {}
        for question, shared in keys.items():
            for key in shared:
                self.above[self.top(("question", question))] = self.top(("key", key))

    def top(self, item: Hashable) -> Hashable:
        """Return the root of the group containing this question or shared key."""
        self.above.setdefault(item, item)
        while self.above[item] != item:
            item = self.above[item]
        return item

    def __call__(self, question: str) -> Hashable:
        """Identify the group whose questions change sign together."""
        return self.top(("question", question))


def ranks(difference: Mapping[str, int]) -> dict[str, int]:
    """Twice the signed mean rank of each difference, zeros left out (whole numbers, so nothing is rounded)."""
    sizes = sorted(abs(v) for v in difference.values() if v)
    first = {size: sizes.index(size) + 1 for size in set(sizes)}
    rank = {size: 2 * first[size] + sizes.count(size) - 1 for size in first}
    return {
        q: 0 if not v else rank[abs(v)] * (1 if v > 0 else -1)
        for q, v in difference.items()
    }


def search() -> dict:
    """The context line against today's search and against the heading: five ways to say what belongs together."""
    folder = "docs/evidence/2026-12-29-context-search"
    tasks = read(f"{folder}/export.json")["tasks"]
    needed = read(f"{folder}/results.json")[
        "questions"
    ]  # per search: passages read until everything needed is there
    places = read("experiments/context-search/data/places.json")
    ticked = {
        q: [s for s in tasks[q]["auswahl"] if s] for q in needed
    }  # one or two selections of sentences

    def passages(sentence: str) -> list[set[str]]:
        return [set(place) for place in places[sentence]]

    def indispensable(question: str) -> set[str]:
        """The passages that every selection of the question needs."""
        return set.intersection(
            *(
                set().union(*(set.intersection(*passages(s)) for s in chosen))
                for chosen in ticked[question]
            )
        )

    sentences = {q: {s for chosen in ticked[q] for s in chosen} for q in needed}
    shared = {
        q: {p for s in sentences[q] for place in passages(s) for p in place}
        for q in needed
    }
    ways: dict[str, Callable[[str], Hashable]] = {
        "each question": lambda q: q,
        "linked by a shared passage": Linked(shared),
        "linked by a passage both need": Linked({q: indispensable(q) for q in needed}),
        "linked by a shared section": Linked(
            {q: {s.rsplit("/", 1)[0] for s in sentences[q]} for q in needed}
        ),
        "linked by a shared sentence": Linked(sentences),
        "exactly the same passages": lambda q: frozenset(shared[q]),
    }
    out = {}
    for name, other in (
        ("line against today's search", "T"),
        ("line against the heading", "U"),
    ):
        difference = {
            q: needed[q][other] - needed[q]["K"] for q in needed
        }  # above 0: fewer passages with the line
        signed = ranks(difference)
        out[name] = {
            "fewer, same, more": [
                sum(v > 0 for v in difference.values()),
                sum(v == 0 for v in difference.values()),
                sum(v < 0 for v in difference.values()),
            ]
        }
        out[name] |= {way: grouped(signed, group) for way, group in ways.items()}
    return out


def training() -> dict:
    """The 17 entries: how many positions they name, and how often a run also gave the right kind of change."""
    report = read("tools/commentary_rag/results/2026-12-23-z3-dataset-v2/report.json")
    entries = report["arme"]["regex"]["treffer"]  # the pattern finds every entry
    out: dict = {
        "entries": len(entries),
        "different positions": len({position for _, position in entries}),
    }
    for data in ("v1", "v2"):
        runs = [f"{data}-seed-{seed}" for seed in range(3)]
        out[f"{data}: position named"] = [
            report["arme"][run]["gefunden"] for run in runs
        ]
        out[f"{data}: position and kind right"] = [
            report["bewertung"][run]["change_type"]["per_class"]["text"]["tp"]
            for run in runs
        ]
    copied = report["arme"]["regex"]
    out["copying every number, whole sentence as evidence"] = {
        "found": copied["gefunden"],
        "evidence F1": round(copied["beleg_f1_ganzer_satz"], 3),
    }
    return out


def main(write: bool) -> None:
    result = {
        "schema": "logic-check-recount/1",
        "decided": "after the results were known",
        "readers": readers(),
        "search": search(),
        "training": training(),
    }
    text = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
    stored = HERE / "recount.json"
    if write:
        stored.write_text(text, encoding="utf-8")
    elif stored.read_text(encoding="utf-8") != text:
        raise SystemExit("recount.json differs")
    print(text, end="")


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["write"]):
        raise SystemExit(__doc__)
    main(sys.argv[1:] == ["write"])
