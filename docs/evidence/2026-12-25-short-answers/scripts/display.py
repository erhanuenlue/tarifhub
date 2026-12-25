"""Which answers read differently than on 24 December 2026, and by which of Erhan's answers or which rule each does.

    python3 <this file> <answers before> <page text before> <answers after> <page text after> [--write <display.json>]

The answers are recordings of ask_all.py, the page texts of page_text.mjs. A difference is named by what the answer itself
says: the approval of a statement's form (P4, P6, P8, P10 to P15), the approval of a new sentence (P1 to P3, P5, P7, P9), and the
two rules that need no approval: 3, two lists of position numbers compared as sets, and 6, the one changed item shown first.
Then all of that is taken out of the new answer and put back as it was: what is left must be the old answer, or the script
names the answer and stops. So nothing else has changed. Standard library only.
"""

from __future__ import annotations

import collections
import copy
import json
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
SHEET = "kurzfassung-c14d8c4e507b:"
SIX = ["1012.00", "1368.00", "1745.00", "4700.00", "1368.00+4700.00", "1012.00+1745.00"]
KEPT = [*SIX, "1013.00", "1281.10", "1288.00", "1744.00"]


def plain(answer: dict) -> dict:
    """An answer without its ID, its time and the rank of its search."""
    return {**answer, "answer_id": "", "created_at": ""}


def reasons(answer: dict) -> set[str]:
    """What of this answer comes from the sheet of 25 December or from rule 3 or 6."""
    out = {s["form_approval"].removeprefix(SHEET).split("-")[0] for s in (answer["overview"] or {"statements": []})["statements"] if s.get("form_approval")}
    for b in answer["positions"]:
        for e in b["elements"]:
            if e["kind"] == "commentary" and e["approval"].startswith(SHEET):
                out.add(e["approval"].removeprefix(SHEET).split("-")[0])
            if e["kind"] == "text" and e["difference"].get("sets"):
                out.add("rule 3")
            if e["kind"] == "text" and e.get("item"):
                out.add("rule 6")
    return out


def taken_back(new: dict, old: dict) -> dict:
    """The new answer without what ``reasons`` names. Only what a rule replaced is taken from the old one: the general sentence
    of a column, the difference of two lists, the statement beside a single item, the place of the note and the counts of the
    sheet."""
    out, was = copy.deepcopy(new), {b["position"]: b for b in old["positions"]}
    for b in out["positions"]:
        before = was[b["position"]]
        elements = [e for e in b["elements"] if not (e["kind"] == "commentary" and e["approval"].startswith(SHEET))]
        for e in elements:
            for field in ("item", "cells", "table"):
                e.pop(field, None)
            if e["kind"] == "text" and e["difference"]["state"] in ("sets", "several_in_item"):
                e["difference"] = next(x["difference"] for x in before["elements"] if x["kind"] == "text" and x["column"] == e["column"])
        for s in (s for s in out["overview"]["statements"] if s.get("note") and s["positions"] == [b["position"]]):
            at = next(i for i, e in enumerate(before["elements"]) if e["kind"] == "notice" and e["code"] == s["note"]["code"])
            stood = before["elements"][at]
            if (stood["text"], stood["sources"]) != (s["note"]["text"], s["note"]["sources"]):
                raise SystemExit(f"{b['position']}: another note than the approved one")
            elements.insert(at, stood)
        added = len(b["elements"]) + sum(bool(s.get("note")) for s in out["overview"]["statements"] if s["positions"] == [b["position"]]) - len(elements)
        counts, earlier = b["check"]["counts"], before["check"]["counts"]
        # each new sentence is one more found and shown; the one he was asked again was «not shown» before
        if (counts["found"] - earlier["found"], counts["shown"] - earlier["shown"]) != (added - (earlier["not_shown"] - counts["not_shown"]), added):
            raise SystemExit(f"{b['position']}: the counts of the sheet do not fit")
        b["elements"], b["check"] = elements, before["check"]
    if out["overview"]:
        kept = [s for s in out["overview"]["statements"] if not s.get("form_approval")]
        out["overview"]["statements"] = [s for s in old["overview"]["statements"] if s in kept or s["form"] == "text_changed"]
        if [s for s in kept if s not in out["overview"]["statements"]]:
            raise SystemExit("a statement that no sheet names")
    return out


def main(argv: list[str]) -> int:
    """Compare, print and write."""
    before, page_before, after, page_after = (json.loads(Path(name).read_text(encoding="utf-8")) for name in argv[:4])
    wanted = json.loads((FOLDER / "erwartet.json").read_text(encoding="utf-8"))
    old, new = before["answers"], after["answers"]
    if not set(old) == set(new) == set(page_before) == set(page_after):
        raise SystemExit("the recordings do not hold the same answers")
    answers, wrong, by = {}, [], collections.defaultdict(list)
    for q in sorted(new):
        why = reasons(new[q])
        same_json = json.dumps(plain(old[q])) == json.dumps(plain(new[q]))
        same_page = page_before[q] == page_after[q]
        if json.dumps(plain(taken_back(new[q], old[q]))) != json.dumps(plain(old[q])):
            wrong.append(f"{q}: something else has changed as well")
        if same_json != same_page or same_json != (not why) or (q in KEPT) != same_json:
            wrong.append(f"{q}: JSON {'equal' if same_json else 'differs'}, page {'equal' if same_page else 'differs'}, named {sorted(why)}")
        if "+" not in q and {r for r in why if r.startswith("P")} != set(wanted["positions"][q]["questions"]):
            wrong.append(f"{q}: {sorted(why)} and not {wanted['positions'][q]['questions']}")
        answers[q] = {"differs": not same_page, "by": sorted(why, key=lambda r: (r[0] == "r", int(r.split()[-1].lstrip("P"))))}
        for r in why:
            by[r].append(q)
    order = sorted(by, key=lambda r: (r[0] == "r", int(r.split()[-1].lstrip("P"))))
    note = [before["questions"]["note"]["text"], after["questions"]["note"]["text"]]
    body = {
        "answers": len(new), "differ": sum(a["differs"] for a in answers.values()), "equal": [q for q, a in answers.items() if not a["differs"]],
        "wrong": wrong, "answers_by": {r: len(by[r]) for r in order},
        "note_at_the_list": {"by": "P16", "before": note[0], "after": note[1]},
        "positions_by": {r: by[r] for r in order}, "each": answers,
    }
    print(json.dumps({k: v for k, v in body.items() if k not in ("each", "positions_by")}, ensure_ascii=False, indent=1))
    if "--write" in argv:
        rows = ",\n".join(f"  {json.dumps(q)}: {json.dumps(a, ensure_ascii=False)}" for q, a in answers.items())
        head = json.dumps({k: v for k, v in body.items() if k not in ("each", "positions_by")}, ensure_ascii=False, indent=1)[:-2]
        lists = ",\n".join(f"  {json.dumps(r)}: {json.dumps(by[r])}" for r in order)
        Path(argv[argv.index("--write") + 1]).write_text(f'{head},\n "positions_by": {{\n{lists}\n }},\n "each": {{\n{rows}\n }}\n}}\n', encoding="utf-8")
    return 1 if wrong else 0


if __name__ == "__main__":
    if len(sys.argv) < 5:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
