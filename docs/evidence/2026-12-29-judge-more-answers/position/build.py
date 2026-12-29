"""saetze.json and urteile.json, the input of the frozen position check, from the committed files. Offline, no model.

    python3 docs/evidence/2026-12-29-judge-more-answers/position/build.py          # writes both
    python3 docs/evidence/2026-12-29-judge-more-answers/position/build.py --check  # exit 1 when a byte differs

The measurement ran on files with these bytes. ``statements.json`` is the closed list: every distinct statement to a question
about a position, with the product's check results and its place on a sheet. ``equal.json`` holds the statements of the same
route with the same text, citations and positions that its ``also`` names, each with the check results it got under its own
question. Rules, fixed before any count: of equal statements the one the check would count is listed (shown today first, then
the smallest id), with its own check results; his verdict is the one given on the sheet. A statement on a struck question or
without a usable reply of a check would be left out and counted; there was none. The supplement counts per route whole or not
at all: every number finished and last changed before its end. Kinds of the constructed statements: ``other_section`` and
``same_section`` become ``control``, ``applies`` becomes ``control_right``.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = ("id", "answer", "group", "route", "positions", "designation", "edition", "text", "citations", "first_check",
          "second_check", "code_confirmed", "shown_today")  # fmt: skip
KINDS = {"other_section": "control", "same_section": "control", "applies": "control_right"}
STRUCK, END = "steht drin", "2027-01-02T21:00:00"


def load(name: str):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def controls() -> list[dict]:
    return [{"id": k["id"], "group": KINDS[k["group"]], "route": None, "positions": [k["position"]],
             "designation": [k["designation"]], "edition": k["edition"], "text": k["claim"], "citations": k["citations"],
             "first_check": None, "second_check": None, "code_confirmed": False, "shown_today": True, "no_reply": None,
             "sheet": {"answer": k["id"], "claim": 0}, "also": []} for k in load("../kontrollen.json")]  # fmt: skip


def said_of(place: dict | None, rows: dict) -> tuple[str, dict | None]:
    """His two answers on a statement by its place on a sheet, or why there are none."""
    if place is None:
        return "stands on no sheet itself", None
    row = rows.get(place["answer"])
    if row is None:
        return "not on the export", None
    if row["frage"] == STRUCK:
        return "question struck", None
    said = row["aussagen"][place["claim"]]
    if not (said["beleg"] and said["bezug"]):
        return "open", None
    return "answered", {"supported": said["beleg"], "applies": said["bezug"]}


def finished(row: dict | None) -> bool:
    return bool(row and row["zuletzt"] and row["zuletzt"] < END and all(a["beleg"] and a["bezug"] for a in row["aussagen"]))


def built() -> tuple[list[dict], list[dict], Counter]:
    listed, equal = load("statements.json"), {s["id"]: s for s in load("equal.json")}
    rows = {}
    for ratings, key in (("../ratings-1.json", "../bogen.key.json"), ("ratings-supplement.json", "supplement.key.json")):
        name = {i["id"]: i["answer"] for i in load(key)["items"]}
        rows |= {name[r["id"]]: r for r in load(ratings)["antworten"]}
    extra = {i["answer"] for i in load("supplement.key.json")["items"]}
    route_of = {s["sheet"]["answer"]: s["route"] for s in listed if s["sheet"]["answer"] in extra}
    late = {route for answer, route in route_of.items() if not finished(rows.get(answer))}
    out = {answer for answer, route in route_of.items() if route in late}

    statements, verdicts, left = [], [], Counter()
    for first in [*(s for s in listed if s["sheet"]["answer"] not in out), *controls()]:
        members = [first, *(equal[i] for i in first["also"] if i.rpartition("-")[0] not in out)]
        said = {m["id"]: said_of(m["sheet"], rows) for m in members}
        answered = [v for _, v in said.values() if v]
        if not answered:
            left[said[first["id"]][0]] += 1
            continue
        usable = [m for m in members if not m["no_reply"] and (said[m["id"]][1] or not m["sheet"])]
        if not usable:
            left["no usable reply of a check"] += 1
            continue
        one = min(usable, key=lambda m: (not m["shown_today"], m["id"]))
        of = one["sheet"]["answer"] if one["sheet"] else one["of"]
        statements.append({k: of if k == "answer" else one[k] for k in FIELDS})
        verdicts.append({"id": one["id"], **(said[one["id"]][1] or answered[0])})
    return statements, verdicts, left


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="write nothing, compare")
    check, wrong = parser.parse_args().check, 0
    statements, verdicts, left = built()
    for name, data in (("saetze.json", statements), ("urteile.json", verdicts)):
        text, path = json.dumps(data, ensure_ascii=False, indent=1) + "\n", HERE / name
        if check:
            same = path.is_file() and path.read_text(encoding="utf-8") == text
            wrong += not same
            print(f"{name}: {'the same' if same else 'DIFFERENT'}")
        else:
            path.write_text(text, encoding="utf-8")
    print(f"{len(statements)} statements, {len(verdicts)} verdicts, left out: {dict(left) or 'none'}")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
