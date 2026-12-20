"""Builds Erhan's judgement sheet from the twelve saved live answers, the route hidden.

    python3 docs/evidence/2026-12-20-agent-live/scripts/build_sheet.py

Reads ``answers/<cell>.json`` (what the console showed, saved by the run of each cell of
``manifest.json``) and writes ``sheet.md`` (one block per answer in a seeded random order, one row
per shown unit with three ticks, one tick "vollständig" per answer) and ``sheet-key.json`` (which
block is which cell, path and route). The sheet names no route and no model; the key does.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SEED = 20261220
UNIT_TICKS = "[ ] belegt · [ ] passt zur Frage · [ ] Hinweis unvollständig"
ANSWER_TICK = "[ ] vollständig"
QUESTION = {
    "A": "Was hat sich zum 1. Juli 2026 bei den Positionen 4700.00 und 1368.00 geändert?",
    "B": "Was hat sich zum 1. Juli 2026 bei den Positionen 1012.00 und 1745.00 geändert?",
}
PATHS = {"produkt": "Belegantwort (Produktseite)", "vergleich": "Modell schreibt (Vergleichsweg)"}


def units(saved: dict) -> list[dict]:
    """The units the console showed, in the order shown: cards and notices of the evidence answer
    on the product page; official lines, statements and notices on the comparison page."""
    if "served" in saved:
        return [{"kind": u["kind"], "text": u["text"]} for u in saved["state"]["units"]]
    return [{"kind": u["kind"], "text": u["text"]} for u in saved["units"]]


def block(number: str, cell: dict, saved: dict) -> list[str]:
    lines = [f"## {number}", "", f"Frage: {QUESTION[cell['pair']]}", "", f"Weg: {PATHS[cell['path']]}", ""]
    for n, unit in enumerate(units(saved), start=1):
        text = unit["text"].replace("\n", " / ")
        lines += [f"{number}.{n:02d} ({unit['kind']}): {text}", "", f"Urteil: {UNIT_TICKS}", ""]
    if not units(saved):
        lines += ["Keine Einheit gezeigt.", ""]
    lines += [f"Antwort {number} als Ganzes: {ANSWER_TICK}", ""]
    return lines


def main() -> None:
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    cells = [c for c in manifest["cells"] if (HERE / "answers" / f"{c['id']}.json").exists()]
    order = list(cells)
    random.Random(SEED).shuffle(order)
    out = [
        "# Bewertungsbogen Agent live (2026-12-20)",
        "",
        "Je Antwort ein Block, je gezeigte Einheit eine Zeile, so wie die Konsole sie zeigte. Die Reihenfolge ist",
        "zufällig; Route und Modell stehen nur in `sheet-key.json`. Bitte je Einheit ankreuzen, was zutrifft:",
        "belegt (die Quelle trägt die Einheit), passt zur Frage, Hinweis unvollständig (ein Hinweis der Antwort",
        "sagt zu wenig). Je Antwort einmal: vollständig (die Antwort deckt die Frage ab).",
        "",
    ]
    key = {"seed": SEED, "blocks": []}
    for n, cell in enumerate(order, start=1):
        number = f"A{n:02d}"
        saved = json.loads((HERE / "answers" / f"{cell['id']}.json").read_text(encoding="utf-8"))
        out += block(number, cell, saved)
        key["blocks"].append({"block": number, "cell": cell["id"], "path": cell["path"], "route": cell["route"],
                              "pair": cell["pair"], "search_way": cell["search_way"], "units": len(units(saved))})
    (HERE / "sheet.md").write_text("\n".join(out), encoding="utf-8")
    (HERE / "sheet-key.json").write_text(json.dumps(key, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(len(order), "answers,", sum(b["units"] for b in key["blocks"]), "units")


if __name__ == "__main__":
    main()
