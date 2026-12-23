"""Writes the filled copy, blind-sheet-erhan.md, beside each of the two sheets that stayed blank until 23 December 2026.

    python3 docs/evidence/human-ratings/fill_open_sheets.py

It reads the blank sheets and Erhan's verdicts in open-sheets-erhan.json and changes neither. Every
statement and every place stays as the blank sheet prints it. Added are his verdict, his reason and
whether the row was judged anew or keeps the verdict of 16 December. recount.py compares the copies
with both sources by a reading of its own.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ORIGIN = {"new": "neu", "carried": "übernommen vom 16. Dezember"}
HEAD = "| Nr. | Aussage | Quellenorte | Urteil | Woran es liegt | Herkunft |"
NOTE = (
    "**Ausgefüllt.** Dies ist der [leere Bogen](blind-sheet.md) mit Erhans Urteilen. Aussagen und Quellenorte sind unverändert. "
    "«neu» heisst: beurteilt am 23. Dezember 2026. «übernommen vom 16. Dezember» heisst: Aussage und Orte stehen Wort für Wort so im "
    "[Bogen S2]({s2}), Urteil und Grund gelten von dort weiter."
)
S2 = "2026-12-16-judge-v2/erhan/facts-guard-mixed-erhan-final.md"
UNJUDGED = " **Noch niemand hat dieses Blatt beurteilt.**"  # true of the blank sheet only


def escaped(reason: str) -> str:
    return " ".join(reason.replace("|", "\\|").splitlines())


def filled(blank: str, rows: list[dict], s2: str) -> str:
    given = {r["row"]: r for r in rows}
    title, rest = blank.replace(UNJUDGED, "").split("\n", 1)
    lines = [f"{title}, von Erhan ausgefüllt", "", NOTE.format(s2=s2)]
    for line in rest.splitlines():
        cells = [c.strip() for c in line.split("|")[1:-1]]
        if line.startswith("| Nr."):
            line = HEAD
        elif line.startswith("| ---"):
            line = "| --- " * HEAD.count(" | ") + "| --- |"
        elif cells and re.fullmatch(r"\d+(\.\d+)?", cells[0]):
            r = given.pop(cells[0])
            line = f"| {' | '.join([*cells[:3], r['verdict'], escaped(r['reason']), ORIGIN[r['origin']]])} |"
        lines.append(line)
    if given:
        raise ValueError(f"verdicts without a row: {sorted(given)}")
    return "\n".join(lines) + "\n"


def main() -> None:
    for sheet in json.loads((HERE / "open-sheets-erhan.json").read_text(encoding="utf-8"))["sheets"]:
        blank = REPO / sheet["sheet"]
        up = "../" * (len(blank.relative_to(HERE.parent).parts) - 1)
        copy = blank.with_name("blind-sheet-erhan.md")
        copy.write_text(filled(blank.read_text(encoding="utf-8"), sheet["rows"], up + S2), encoding="utf-8")


if __name__ == "__main__":
    main()
