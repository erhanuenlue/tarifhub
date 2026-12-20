"""Checks Erhan's filled judgement sheet against the sheet he was given.

    python3 docs/evidence/2026-12-20-agent-live/scripts/check_sheet.py [filled sheet]

Reads ``sheet.md`` and the filled sheet (default ``sheet-erhan.md``) and prints:

1. whether the filled sheet differs from ``sheet.md`` only in ticks (``[ ]`` to ``[x]`` on an
   ``Urteil:`` or ``Antwort ... als Ganzes:`` line), and every line that differs otherwise;
2. every row without a tick and every answer without «vollständig»;
3. the rows and the distinct units, and every unit shown more than once whose rows carry
   different ticks. A unit is what its row shows after the row number: kind and text as the
   console showed them, so the same text shown again is the same unit;
4. the rows that name a source (a document page or cell) and the notices, which name none.

Exits 1 if the filled sheet differs in more than ticks, if a repeated unit is judged differently,
or if a notice names a source or another row names none.
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROW = re.compile(r"^(A\d{2})\.(\d{2}) \(([a-z]+)\): (.*)$")
TICK = re.compile(r"\[([ xX])\] (belegt|passt zur Frage|Hinweis unvollständig|vollständig)")
ANSWER = re.compile(r"^Antwort (A\d{2}) als Ganzes:")
SOURCE = re.compile(r"\bS\. \d+|\bZellen? [A-Z]+\d+")
NOTICE = "notice"


def rows(sheet: str) -> list[dict]:
    """Every shown unit in sheet order: row number, block, kind, text and the labels ticked on
    its ``Urteil:`` line."""
    out: list[dict] = []
    current = None
    for line in sheet.splitlines():
        if m := ROW.match(line):
            current = {"row": f"{m[1]}.{m[2]}", "block": m[1], "kind": m[3], "text": m[4], "ticks": ()}
            out.append(current)
        elif line.startswith("Urteil:") and current is not None:
            current["ticks"] = tuple(label for mark, label in TICK.findall(line) if mark in "xX")
            current = None
    return out


def answers(sheet: str) -> dict[str, bool]:
    """Every answer block and whether «vollständig» is ticked."""
    out = {}
    for line in sheet.splitlines():
        if m := ANSWER.match(line):
            out[m[1]] = any(mark in "xX" for mark, label in TICK.findall(line) if label == "vollständig")
    return out


def unit(row: dict) -> tuple[str, str]:
    """The unit a row shows: its kind and its text."""
    return row["kind"], row["text"]


def names_source(row: dict) -> bool:
    """Whether the row names a source: every row but a notice."""
    return row["kind"] != NOTICE


def main() -> int:
    given = (HERE / "sheet.md").read_text(encoding="utf-8")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "sheet-erhan.md"
    filled = path.read_text(encoding="utf-8")
    failed = False

    old, new = given.splitlines(), filled.splitlines()
    ticked = [n for n, (a, b) in enumerate(zip(old, new, strict=False), start=1) if a != b]
    other = [
        n
        for n in ticked
        if re.sub(r"\[[xX]\]", "[ ]", new[n - 1]) != old[n - 1]
        or not new[n - 1].startswith(("Urteil:", "Antwort "))
    ]
    same_end = given.endswith("\n") == filled.endswith("\n")
    print("1. Nur Kreuze geändert:", "ja" if not other and len(old) == len(new) and same_end else "nein")
    print(f"   {len(old)} und {len(new)} Zeilen, {len(ticked)} Zeilen mit Kreuzen, {len(other)} andere Abweichungen")
    for n in other:
        print(f"   Zeile {n}: {new[n - 1][:120]}")
    failed |= bool(other) or len(old) != len(new) or not same_end

    shown, whole = rows(filled), answers(filled)
    bare = [r["row"] for r in shown if not r["ticks"]]
    open_answers = [a for a, done in whole.items() if not done]
    print(f"2. Zeilen ohne Kreuz: {len(bare)} von {len(shown)}", *(f"   {r}" for r in bare), sep="\n")
    print(f"   Antworten ohne «vollständig»: {len(open_answers)} von {len(whole)}: {', '.join(open_answers) or '-'}")

    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in shown:
        groups[unit(r)].append(r)
    repeated = [g for g in groups.values() if len(g) > 1]
    differ = [g for g in repeated if len({r["ticks"] for r in g}) > 1]
    print(
        f"3. {len(shown)} Zeilen, {len(groups)} verschiedene Einheiten: {len(repeated)} mehrfach gezeigt "
        f"(in {sum(len(g) for g in repeated)} Zeilen), {len(groups) - len(repeated)} einmal"
    )
    print(f"   Mehrfach gezeigte Einheiten mit verschiedenen Kreuzen: {len(differ)}")
    for g in differ:
        print("   " + "; ".join(f"{r['row']}: {', '.join(r['ticks']) or 'kein Kreuz'}" for r in g))
    failed |= bool(differ)

    sources = [r for r in shown if names_source(r)]
    wrong = [r["row"] for r in shown if names_source(r) != bool(SOURCE.search(r["text"]))]
    print(f"4. Zeilen mit Quelle: {len(sources)}, Hinweise ohne Quelle: {len(shown) - len(sources)}")
    print(f"   Art und Quelle passen nicht zusammen: {', '.join(wrong) or '-'}")
    failed |= bool(wrong)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
