"""Reads Erhan's exported text, checks it before any verdict is looked at, and writes the filled copy.

    python verdicts.py check <pasted file>     # which check fails, or nothing; no verdict is printed
    python verdicts.py fill                    # blind-sheet-erhan.md from verdicts-erhan.json
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from design import ENOUGH, FOLDER

VERDICTS = ("belegt", "teilweise", "unbelegt")
FIELDS = {"sheet", "sheet_sha256", "judge", "exported", "answers_sha256", "rows"}


def split(pasted: str) -> tuple[dict, str]:
    """The exported object and what stands below it, word for word."""
    start = pasted.index("{")
    given, end = json.JSONDecoder().raw_decode(pasted, start)
    return given, pasted[end:].strip()


def problems(given: Mapping, blank: bytes) -> list[str]:
    """The checks that fail, in the order they are made. A row is named by its number only."""
    if set(given) != FIELDS or given["sheet"] != "45" or not isinstance(given["rows"], list):
        return ["the text is not an export of sheet 45"]
    if given["sheet_sha256"] != hashlib.sha256(blank).hexdigest():
        return ["sheet_sha256 is not that of the committed blind-sheet.json"]
    compact = json.dumps(given["rows"], ensure_ascii=False, separators=(",", ":"))
    if given["answers_sha256"] != hashlib.sha256(compact.encode("utf-8")).hexdigest():
        return ["answers_sha256 is not that of the rows"]
    if any(not isinstance(r, list) or len(r) != 3 or not isinstance(r[2], str) for r in given["rows"]):
        return ["a row is not number, verdict and reason"]
    part = {r["row"]: r["part"] for r in json.loads(blank)["rows"]}
    counted = Counter(r[0] for r in given["rows"])
    first = {n for n, p in part.items() if p == 1}
    wanted = set(part) if any(part.get(n) == 2 for n in counted) else first
    found = []
    if twice := sorted(n for n, times in counted.items() if times > 1):
        found.append(f"rows twice: {', '.join(map(str, twice))}")
    if unknown := sorted(set(counted) - set(part)):
        found.append(f"rows the sheet does not have: {', '.join(map(str, unknown))}")
    without = {r[0] for r in given["rows"] if r[1] not in VERDICTS}
    if missing := sorted((wanted - set(counted)) | (without & set(part))):
        found.append(f"rows without a verdict: {', '.join(map(str, missing))}")
    return found


def read(given: Mapping) -> dict[int, dict]:
    """Row number to verdict and reason."""
    return {n: {"verdict": verdict, "reason": reason} for n, verdict, reason in given["rows"]}


def part_2(blank: Mapping, judged: Mapping[int, Mapping]) -> dict:
    """Whether part 2 was needed (fewer than 20 «belegt» in part 1, and rows in it) and whether it was judged."""
    part = {r["row"]: r["part"] for r in blank["rows"]}
    supported = sum(v["verdict"] == "belegt" for n, v in judged.items() if part[n] == 1)
    rows = sum(p == 2 for p in part.values())
    return {"supported_in_part_1": supported, "rows": rows, "needed": supported < ENOUGH and rows > 0,
            "judged": any(part[n] == 2 for n in judged)}  # fmt: skip


def filled(blank: Mapping, judged: Mapping[int, Mapping], exported: str) -> str:
    """The sheet with his verdict and reason after each row he judged, reasons character for character."""
    lines = [
        "# Blatt 45, von Erhan ausgefüllt",
        "",
        f"Dies ist der [leere Bogen](blind-sheet.md) mit Erhans Urteilen, exportiert {exported}. Aussagen und Passagen stehen dort "
        "vollständig; hier steht jede Aussage mit den IDs ihrer Passagen.",
    ]
    for r in blank["rows"]:
        given = judged.get(r["row"])
        ids = ", ".join(f"`{p['passage_id']}`" for p in r["passages"])
        lines += ["", f"## Zeile {r['row']}", "", f"Aussage: {r['statement']}", "", f"Passagen: {ids}", ""]
        if given is None:
            lines.append("Urteil: nicht beurteilt")
            continue
        lines += [f"Urteil: **{given['verdict']}**", "", "Grund:"]
        fence = "~~~~"  # a reason may hold any sign: kept as it was typed
        lines += ["", f"{fence}text", given["reason"], fence] if given["reason"] else [" keiner angegeben"]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str]) -> int:
    """See the module's head."""
    blank = (FOLDER / "blind-sheet.json").read_bytes()
    if argv[0] == "check":
        given, below = split(Path(argv[1]).read_text(encoding="utf-8"))
        if found := problems(given, blank):
            print("\n".join(found))
            return 1
        print(f"checks hold; {'a sentence stands below the text' if below else 'nothing stands below the text'}")
        return 0
    given, _ = split((FOLDER / "verdicts-erhan.json").read_text(encoding="utf-8"))
    if found := problems(given, blank):
        raise SystemExit("\n".join(found))
    text = filled(json.loads(blank), read(given), given["exported"])
    (FOLDER / "blind-sheet-erhan.md").write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
