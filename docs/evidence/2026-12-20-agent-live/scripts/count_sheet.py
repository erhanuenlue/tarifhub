"""Counts Erhan's ticks on the judgement sheet, per path and route, with their denominators.

    python3 docs/evidence/2026-12-20-agent-live/scripts/count_sheet.py [filled sheet]

Reads the filled sheet (default ``sheet-erhan.md``: a copy of ``sheet.md`` with ``[x]`` where Erhan
ticked) and ``sheet-key.json``, and prints per path and route: the units shown and how many he
ticked "belegt", "passt zur Frage" and "Hinweis unvollständig", the answers and how many he ticked
"vollständig". Only his ticks are read; a row he left without a tick counts in the denominator only.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
UNIT = re.compile(r"^(A\d{2})\.\d{2} \(")
TICK = re.compile(r"\[([ xX])\] (belegt|passt zur Frage|Hinweis unvollständig|vollständig)")
ANSWER = re.compile(r"^Antwort (A\d{2}) als Ganzes:")


def count(sheet: str, key: dict) -> dict[tuple[str, str], Counter]:
    where = {b["block"]: (b["path"], b["route"]) for b in key["blocks"]}
    counts: dict[tuple[str, str], Counter] = {}
    block = None
    for line in sheet.splitlines():
        if m := UNIT.match(line):
            block = m.group(1)
            counts.setdefault(where[block], Counter())["units"] += 1
        elif line.startswith("Urteil:") and block:
            for mark, label in TICK.findall(line):
                if mark.lower() == "x":
                    counts[where[block]][label] += 1
        elif m := ANSWER.match(line):
            cell = counts.setdefault(where[m.group(1)], Counter())
            cell["answers"] += 1
            if any(mark.lower() == "x" for mark, label in TICK.findall(line) if label == "vollständig"):
                cell["vollständig"] += 1
    return counts


def main() -> None:
    sheet = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "sheet-erhan.md"
    key = json.loads((HERE / "sheet-key.json").read_text(encoding="utf-8"))
    counts = count(sheet.read_text(encoding="utf-8"), key)
    print("| Weg | Route | belegt | passt zur Frage | Hinweis unvollständig | vollständig |")
    print("|---|---|---|---|---|---|")
    for (path, route), c in sorted(counts.items()):
        units, answers = c["units"], c["answers"]
        print(f"| {path} | {route} | {c['belegt']} von {units} | {c['passt zur Frage']} von {units} "
              f"| {c['Hinweis unvollständig']} von {units} | {c['vollständig']} von {answers} |")


if __name__ == "__main__":
    main()
