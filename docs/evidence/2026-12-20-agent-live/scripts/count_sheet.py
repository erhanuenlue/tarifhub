"""Counts Erhan's ticks on the judgement sheet, per path and route, with their denominators.

    python3 docs/evidence/2026-12-20-agent-live/scripts/count_sheet.py [filled sheet]

Reads the filled sheet (default ``sheet-erhan.md``: a copy of ``sheet.md`` with ``[x]`` where Erhan
ticked) and ``sheet-key.json``, and prints per path and route, once over rows and once over
distinct units (check_sheet.py: kind and text as shown; a unit shown again is the same judgement):

- «belegt» over the rows that name a source; a notice names none and cannot be «belegt»;
- «passt zur Frage» over all rows;
- «Hinweis unvollständig» over the notices;
- «vollständig» over the answers.

Only his ticks are read; a row he left without a tick counts in the denominator only. A tick
outside its denominator («belegt» on a notice, «Hinweis unvollständig» on a row with a source) is
printed below the tables. Distinct units are counted only when every repeated unit carries the
same ticks; otherwise the script says so and exits 1.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from check_sheet import answers, names_source, rows, unit

HERE = Path(__file__).resolve().parent.parent
HEAD = (
    "| Weg | Route | {what} | belegt (mit Quelle) | passt zur Frage | Hinweis unvollständig (Hinweise) | vollständig |\n"
    "|---|---|---|---|---|---|---|"
)


def tally(shown: list[dict]) -> Counter:
    """The ticks of ``shown`` and their denominators."""
    c = Counter(shown=len(shown))
    for r in shown:
        source = names_source(r)
        c["with source" if source else "notices"] += 1
        c["belegt"] += source and "belegt" in r["ticks"]
        c["passt zur Frage"] += "passt zur Frage" in r["ticks"]
        c["Hinweis unvollständig"] += not source and "Hinweis unvollständig" in r["ticks"]
        c["belegt on a notice"] += not source and "belegt" in r["ticks"]
        c["Hinweis on a source row"] += source and "Hinweis unvollständig" in r["ticks"]
    return c


def line(path: str, route: str, c: Counter, done: tuple[int, int] | str) -> str:
    whole = done if isinstance(done, str) else f"{done[0]} von {done[1]}"
    return (
        f"| {path} | {route} | {c['shown']} | {c['belegt']} von {c['with source']} "
        f"| {c['passt zur Frage']} von {c['shown']} | {c['Hinweis unvollständig']} von {c['notices']} | {whole} |"
    )


def main() -> int:
    sheet = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "sheet-erhan.md"
    key = json.loads((HERE / "sheet-key.json").read_text(encoding="utf-8"))
    where = {b["block"]: (b["path"], b["route"]) for b in key["blocks"]}
    text = sheet.read_text(encoding="utf-8")
    shown, whole = rows(text), answers(text)

    cells: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in shown:
        cells[where[r["block"]]].append(r)
    done = Counter()
    for block, ticked in whole.items():
        done[(where[block], "answers")] += 1
        done[(where[block], "vollständig")] += ticked

    print(HEAD.format(what="Zeilen"))
    for cell in sorted(cells):
        print(line(*cell, tally(cells[cell]), (done[(cell, "vollständig")], done[(cell, "answers")])))
    total = tally(shown)
    print(line("alle", "beide", total, (sum(whole.values()), len(whole))))

    ticks: dict[tuple[str, str], set] = defaultdict(set)
    for r in shown:
        ticks[unit(r)].add(r["ticks"])
    if any(len(t) > 1 for t in ticks.values()):
        print("\nEine mehrfach gezeigte Einheit trägt verschiedene Kreuze: keine Zählung je Einheit (check_sheet.py).")
        return 1

    def distinct(of: list[dict]) -> list[dict]:
        return list({unit(r): r for r in of}.values())

    print()
    print(HEAD.format(what="Einheiten"))
    for cell in sorted(cells):
        print(line(*cell, tally(distinct(cells[cell])), "-"))
    print(line("alle", "beide", tally(distinct(shown)), "-"))

    outside = total["belegt on a notice"] + total["Hinweis on a source row"]
    print(
        f"\nKreuze ausserhalb ihres Nenners: {outside} "
        f"(«belegt» auf Hinweisen {total['belegt on a notice']}, "
        f"«Hinweis unvollständig» auf Zeilen mit Quelle {total['Hinweis on a source row']})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
