"""Counts for the section "Described afterwards": asked for after the judging was complete and before any arm had run.

    python afterwards.py              prints them
    python afterwards.py --write      also writes afterwards.json beside it

Untouched changes only. Points 2 and 3 rest on the author's remarks and on remarks.json, whose labels were set from the
words of the remarks before any arm ran. score.py, results.json and the comparisons are not touched by this.
"""

from __future__ import annotations

import json
import sys

import score

ARMS = ("S", "L", "SC", "SG")


def groups(cases: dict, tasks: dict, labels: dict) -> dict[str, list[str]]:
    counted = [c["id"] for c in cases["changes"] if c["group"] == "untouched" and tasks[c["id"]]["gelesen"] and not tasks[c["id"]]["nicht_entscheidbar"]]
    empty = [i for i in counted if not tasks[i]["grund"]]
    return {
        "without_a_reason": [i for i in empty if not tasks[i]["anderswo"].strip()],
        "reason_elsewhere": [i for i in empty if tasks[i]["anderswo"].strip()],
        "partial": [i for i in counted if labels.get(i, {}).get("label") == "partial"],
        "earlier": [i for i in counted if labels.get(i, {}).get("label") == "earlier"],
    }


def count(cases: dict, tasks: dict, labels: dict, records: list[dict]) -> dict:
    found = groups(cases, tasks, labels)
    sentences = {(s["edition"], s["section"]): [x["sid"] for x in s["sentences"]] for s in cases["sections"]}
    sids = {c["id"]: sentences[c["edition"], c["section"]] for c in cases["changes"]}
    stored = {(r["arm"], r["change"], r["pass"], r["role"], r["round"], r.get("sid"), r["attempt"]): r for r in records if "raw" in r}
    result: dict = {"changes": found, "arms": {}}
    for name in ARMS:
        if name not in {r["arm"] for r in records}:
            continue
        arm = score.Arm(name, stored, sids)
        passes = {i: [arm.shown(i, n) for n in range(1, arm.passes + 1)] for ids in found.values() for i in ids}
        counts = {}
        for kind in ("without_a_reason", "reason_elsewhere", "partial"):
            right = {i: set(tasks[i]["grund"]) for i in found[kind]}
            counts[kind] = {
                "error_free_changes": [i for i in right if sum(readable and set(shown) == right[i] for readable, shown in passes[i]) >= 2],
                "wrongly_shown": sum(len(set(shown) - right[i]) for i in right for _, shown in passes[i]),
                "wrongly_shown_by_change": {i: k for i in right if (k := sorted({s for _, shown in passes[i] for s in set(shown) - right[i]}))},
            }
        counts["earlier"] = {i: sum(bool(set(labels[i].get("sentences", [])) & set(shown)) for _, shown in passes[i]) for i in found["earlier"]}
        result["arms"][name] = counts
    return result


def main() -> None:
    lines = [line for file in sorted((score.HERE / "answers").glob("*.jsonl")) for line in file.read_text(encoding="utf-8").splitlines()]
    raw_cases = score.CASES.read_bytes()
    result = count(
        json.loads(raw_cases),
        score.sheet(json.loads((score.HERE / "judgement.json").read_text(encoding="utf-8")), raw_cases),
        json.loads((score.HERE / "remarks.json").read_text(encoding="utf-8"))["labels"],
        [json.loads(line) for line in lines],
    )
    text = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
    if "--write" in sys.argv[1:]:
        (score.HERE / "afterwards.json").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
