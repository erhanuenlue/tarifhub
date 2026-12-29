"""Prints the tables of the evidence page from results.json, afterwards.json, remarks.json and GEPA's candidates. Asks no model.

    python tables.py            prints them
    python tables.py --check    ends with 1 if one of them does not stand in the page like this
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE.parent / "2026-12-28-reason-review.md"
ARMS = {
    "S": "S: small reader",
    "L": "L: large reader",
    "SC": "SC: small reader and critic",
    "SG": "SG: small reader, GEPA's instruction",
    "described-product": "small reader, the product's instruction",
    "described-large-critic": "large reader and critic",
    "described-small-critic": "small reader, small model as critic",
    "described-no-code-line": "small reader and critic, without code's line",
    "described-reread": "small reader and critic, second reading allowed",
}
QUESTIONS = {"A1": "A1, larger model", "A2": "A2, critic", "A3": "A3, GEPA's instruction"}


def data(name: str) -> dict:
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def table(head: list[str], rows: list[list], left: int = 1) -> str:
    line = "|" + "|".join(["---"] * left + ["---:"] * (len(head) - left)) + "|"
    return "\n".join(["| " + " | ".join(head) + " |", line, *("| " + " | ".join(str(c) for c in row) + " |" for row in rows)])


def clock(seconds: float) -> str:
    return f"{int(seconds + 0.5) // 60} min {int(seconds + 0.5) % 60:02d} s"


def arms(result: dict, names: list[str]) -> str:
    rows = []
    for name in names:
        if (a := result["arms"].get(name)) is None:
            continue
        rows.append([ARMS[name], f"{a['error_free']} of {a['changes']}", f"{a['clear']['error_free']} of {a['clear']['changes']}", a["wrongly_shown"],
                     f"{a['wrongly_missed']} of {a['reasons_times_passes']}", len(a["unreadable"])])
    return table(["Arm", "Error-free", "of the clear changes", "Sentences wrongly shown", "Reasons wrongly missed", "Unreadable passes"], rows)


def effort(result: dict, names: list[str]) -> str:
    rows = []
    for name in names:
        if (a := result["arms"].get(name)) is None:
            continue
        rows.append([ARMS[name], ", ".join(f"`{m}`" for m in a["models"]), a["passes"], a["answers"], clock(a["seconds"]), f"{a['input_tokens']:,}", f"{a['output_tokens']:,}", f"{a['cost_usd']:.2f}"])
    return table(["Arm", "Models that answered", "Passes", "Answers", "Model time", "Input tokens", "Output tokens", "USD"], rows, 2)


def comparisons(result: dict) -> str:
    rows = []
    for name, words in QUESTIONS.items():
        c = result["comparisons"].get(name)
        if c is None or "n" not in c:
            continue
        first, second = c["arms"]
        said = f"shown, {c['better']} is ahead" if c["shown"] else "not shown" if c["tested"] else "hint only, not tested"
        s = c["sections"]
        rows.append([words, f"{first} {c['a']}, {second} {c['b']}", c["only_a"], c["only_b"], f"{c['p']:.5f}" if c["tested"] else "none", said, f"{first} {s['a']}, {second} {s['b']}, equal {s['equal']}"])
    return table(["Question", "Error-free", "Only the first", "Only the second", "p", "By the rule", "Sections (described only)"], rows, 2)


def search(found: dict) -> str:
    rows = []
    for c in found["candidates"]:
        parents = [str(p) for p in c["parents"] or [] if p is not None]
        origin = f"written from {' and '.join(parents)}" if parents else "by hand"
        rows.append([c["number"], origin, f"{c['score']:.3f}", c["found_after_calls"], "yes" if c["number"] == found["winner"] else ""])
    return table(["Candidate", "Origin", "Score on select", "Found after calls", "Chosen"], rows, 2)


def afterwards(after: dict) -> str:
    ids, names = after["changes"], [n for n in ("S", "L", "SC", "SG") if n in after["arms"]]
    rows = []
    for kind, words in (("without_a_reason", "Changes without a reason"), ("reason_elsewhere", "Reason named elsewhere"), ("partial", "Partial reasons")):
        if not ids[kind]:
            continue
        rows.append([f"{words} ({len(ids[kind])}): error-free", *(len(after["arms"][n][kind]["error_free_changes"]) for n in names)])
        rows.append([f"{words} ({len(ids[kind])}): sentences wrongly shown, three passes", *(after["arms"][n][kind]["wrongly_shown"] for n in names)])
    for change in ids["earlier"]:
        rows.append([f"Earlier history, {change}: passes of 3 that showed the sentence", *(after["arms"][n]["earlier"][change] for n in names)])
    return table(["Counted", *names], rows)


def remarks(labels: dict, tasks: dict) -> str:
    rows = [[i, " ".join(tasks[i]["bemerkung"].split()).replace("|", "\\|"), x["label"] + (f" ({', '.join(x['sentences'])})" if x.get("sentences") else "")] for i, x in labels.items()]
    return table(["Change", "Remark, word for word", "Label"], rows, 3)


def tables() -> dict[str, str]:
    result = data("results.json")
    four, rest = [n for n in ARMS if not n.startswith("described")], [n for n in ARMS if n.startswith("described")]
    out = {"comparisons": comparisons(result), "arms": arms(result, four), "effort": effort(result, four), "described": arms(result, rest), "described effort": effort(result, rest)}
    if (HERE / "answers/gepa/candidates.json").is_file():
        out["search"] = search(data("answers/gepa/candidates.json"))
    if (HERE / "afterwards.json").is_file():
        out |= {"afterwards": afterwards(data("afterwards.json")), "remarks": remarks(data("remarks.json")["labels"], data("judgement.json")["tasks"])}
    return out


def main() -> int:
    if "--check" not in sys.argv[1:]:
        print("\n\n".join(f"<!-- {name} -->\n{text}" for name, text in tables().items()))
        return 0
    page = PAGE.read_text(encoding="utf-8")
    wrong = [name for name, text in tables().items() if text not in page]
    print(*(f"the page does not hold this table as it is counted: {name}" for name in wrong), f"{len(wrong)} difference(s)", sep="\n")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
