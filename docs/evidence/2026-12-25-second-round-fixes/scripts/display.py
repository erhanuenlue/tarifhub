"""Which answers read differently than on 594ae168, and by which of Erhan's answers on sheet 48b each does.

    python3 <this file> <answers before> <page text before> <answers after> <page text after> [--write <display.json>]

The recordings are those of session 47's ask_all.py and page_text.mjs, and the file has the form of session 47's display.json: ``each``
says for all 174 answers and both pairs whether its display differs. What a new answer has from sheet 48b is told by the
approval its cards name. Then exactly that is taken out again, the quote that Q16 replaced is put back in its place, and the
count of the sheet is set back by as many cards: what is left must be the old answer, byte for byte. On the page every quote
that came must stand once more than before, every quote that went once less, and the block «Auf einen Blick» must be equal.
What came and went is held against erwartet-48b.json, which was made outside this repository. Standard library only.
"""

from __future__ import annotations

import collections
import copy
import importlib.util
import json
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("display_session_47", FOLDER.parent / "2026-12-25-short-answers" / "scripts" / "display.py")
earlier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(earlier)
WANTED = json.loads((FOLDER / "erwartet-48b.json").read_text(encoding="utf-8"))
SHEET = f"{WANTED['sheet']}:"
TOP, BELOW = "Auf einen Blick", "Nach festen Regeln zusammengestellt"


def added(answer: dict) -> list[dict]:
    """The cards of an answer that sheet 48b approved."""
    return [e for b in answer["positions"] for e in b["elements"] if e["kind"] == "commentary" and e["approval"].startswith(SHEET)]


def question(card: dict) -> str:
    return card["approval"].removeprefix(SHEET).split("-")[0]


def taken_back(new: dict, old: dict) -> dict:
    """The new answer without the cards of the sheet, with the quote that one of them replaced, and with the old count."""
    out, was = copy.deepcopy(new), {b["position"]: b for b in old["positions"]}
    for b in out["positions"]:
        before, elements = was[b["position"]], []
        for e in b["elements"]:
            if e not in added(new):
                elements.append(e)
            elif question(e) == "Q16":
                elements += [x for x in before["elements"] if x["kind"] == "commentary" and x["approval"].split(":")[1].startswith("F09-")]
        more = len(b["elements"]) - len(elements)
        for count in ("found", "shown") if b["check"] and more else ():
            b["check"]["counts"][count] -= more
        b["elements"] = elements
    return out


def problems(q: str, old: dict, new: dict, page: tuple[str, str]) -> list[str]:
    """What of one answer is not as expected."""
    out, cards = [], added(new)
    wanted = WANTED["positions"].get(q, {"added": [], "removed": []})
    mine = sorted([c["role"], c["role_heading"], c["text"], question(c)] for c in cards)
    if mine != sorted([c["role"], c["heading"], " ".join(c["sentences"]), *c["questions"]] for c in wanted["added"]):
        out.append(f"{q}: other cards than expected")
    if json.dumps(earlier.plain(taken_back(new, old))) != json.dumps(earlier.plain(old)):
        out.append(f"{q}: something else has changed as well")
    before, after = page
    if (before == after) != (not cards):
        out.append(f"{q}: JSON and page do not agree on whether it changed")
    top = [t[t.index(TOP) : t.index(BELOW)] for t in page]
    if top[0] != top[1]:
        out.append(f"{q}: the block «{TOP}» differs")
    lines = [collections.Counter(t.split("\n")) for t in page]
    for text, more in [*((" ".join(c["sentences"]), 1) for c in wanted["added"]), *((t, -1) for t in wanted["removed"])]:
        if lines[1][text] - lines[0][text] != more:
            out.append(f"{q}: «{text[:50]}» stands {lines[1][text]} times on the page, before {lines[0][text]}")
    return out


def main(argv: list[str]) -> int:
    """Compare, print and write."""
    before, page_before, after, page_after = (json.loads(Path(name).read_text(encoding="utf-8")) for name in argv[:4])
    old, new = before["answers"], after["answers"]
    if not set(old) == set(new) == set(page_before) == set(page_after) or len(new) != 176:
        raise SystemExit("the recordings do not hold the same 176 answers")
    each, wrong, by = {}, [], collections.defaultdict(list)
    for q in sorted(new):
        wrong += problems(q, old[q], new[q], (page_before[q], page_after[q]))
        named = sorted({question(c) for c in added(new[q])}, key=lambda n: int(n[1:]))
        each[q] = {"differs": page_before[q] != page_after[q], "by": named}
        for n in named:
            by[n].append(q)
    if {q for q, a in each.items() if a["differs"]} != set(WANTED["changed"]):
        wrong.append("the answers that differ are not the ones of erwartet-48b.json")
    if before["questions"] != after["questions"]:
        wrong.append("the list of questions differs")
    order = sorted(by, key=lambda n: int(n[1:]))
    head = {"compared_with": "594ae168", "answers": len(new), "differ": sum(a["differs"] for a in each.values()), "wrong": wrong,
            "equal": [q for q, a in each.items() if not a["differs"]], "answers_by": {n: len(by[n]) for n in order}}
    print(json.dumps(head, ensure_ascii=False, indent=1))
    if "--write" in argv:
        rows = ",\n".join(f"  {json.dumps(q)}: {json.dumps(a)}" for q, a in each.items())
        lists = ",\n".join(f"  {json.dumps(n)}: {json.dumps(by[n])}" for n in order)
        text = f'{json.dumps(head, ensure_ascii=False, indent=1)[:-2]},\n "positions_by": {{\n{lists}\n }},\n "each": {{\n{rows}\n }}\n}}\n'
        Path(argv[argv.index("--write") + 1]).write_text(text, encoding="utf-8")
    return 1 if wrong else 0


if __name__ == "__main__":
    if len(sys.argv) < 5:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
