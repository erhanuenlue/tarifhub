"""The demo question (4700.00 and 1368.00) before switching on, checked as rule.md of this folder says.

    python demo_passages.py <store with today's reading> <store with the reviewed reading>
    python demo_passages.py --counter <the same two stores>      which readers the check lets pass; no model

It runs the check of 29 December (../2026-12-29-reviewed-reader/demo_passages.py), unchanged, and corrects one half of it.
That check also stopped the switch when a passage approved in another role than the reason was no longer among the five the
agent starts from. Five places cannot hold every passage that was approved in any role, so even a reader without an error
failed it (``--counter``). Here such a passage is named and stops nothing. What stops the switch is

- a sentence shown as a reason that the author filed as earlier history or as not to be shown;
- a passage with an approved reason that the agent starts from today and would not start from any more.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
_SPEC = importlib.util.spec_from_file_location(
    "demo_passages_of_29_december", Path(__file__).resolve().parent.parent / "2026-12-29-reviewed-reader/demo_passages.py"
)
before = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(before)
REPO, SHEET, FIRST, read, _load, _first_score = before.REPO, before.SHEET, before.FIRST, before.read, before._load, before._first_score
OTHER_ROLE = ", approved in another role"


def corrected(found: dict) -> dict:
    """The stops of 29 December without the half that was built wrongly; that half stays readable as ``named_only``."""
    named = [s for s in found["stops"] if s.endswith(OTHER_ROLE)]
    return found | {"stops": [s for s in found["stops"] if s not in named], "named_only": named}


def filed_away() -> dict[str, list[str]]:
    """Every sentence this check stops at when it stands as a reason, per position: the check itself, asked about all sentences."""
    reading = copy.deepcopy(_load(FIRST / "reading.json"))
    for group in reading["groups"].values():
        group["roles"]["reasons"] = [[section, s["sid"]] for section, listed in reading["sentences"].items() for s in listed]
    filed = _first_score().part_b(reading, _load(SHEET / "approvals.json"), _load(SHEET / "sheet-state.json"))
    return {code: [r["sentence"] for r in filed[code]["shown_reasons"] if r["filed_as"] in before.STOPS] for code in ("4700.00", "1368.00")}


def compare(today: Path, reviewed: Path) -> dict:
    return corrected(before.compare(today, reviewed))


def without_error(held: tuple) -> tuple:
    """The reading as it would be if exactly the sentences the author filed as the reason stood there as the reason."""
    head, briefs, records, reading = copy.deepcopy(held)
    filed = _first_score().part_b(reading, _load(SHEET / "approvals.json"), _load(SHEET / "sheet-state.json"))
    for code in ("4700.00", "1368.00"):
        changes = briefs[code]["reason"]["changes"]
        quotes = {(q["section"], q["sid"]): q for change in changes for role in before.ROLES for q in change[role]}
        listed = []
        for row in filed[code]["filed_reasons"]:
            section, sid = row["sentence"].split("/")
            if (quote := quotes.get((section, sid))) is None:
                given = next(s for s in reading["sentences"][section] if s["sid"] == sid)
                some = next(iter(quotes.values()))
                quote = some | {k: given[k] for k in some if k in given} | {"section": section, "sid": sid}
            listed.append(quote)
        for change in changes:
            change["reasons"] = listed if change is changes[0] else []
        reading["groups"][changes[0]["gid"]]["roles"]["reasons"] = [[q["section"], q["sid"]] for q in listed]
    return {**head, "reader": "without an error"}, briefs, records, reading


def counter(today: Path, reviewed: Path) -> dict:
    """What the check says of three readers whose quality is known: it must let only the one without an error pass."""
    key = _load(SHEET / "approvals.json")["comparison_key"]
    now, new = read(today, key), read(reviewed, key)
    readers = {"without an error": without_error(new), "small local model": ({**now[0], "reader": "local"}, *now[1:]), "the given reading": new}
    out, real = {}, before.read
    try:
        for name, held in readers.items():
            before.read = lambda which, _key, held=held: now if which == "now" else held
            found = before.compare("now", "then")
            out[name] = {"stops_of_29_december": len(found["stops"]), **{k: corrected(found)[k] for k in ("stops", "named_only")}}
    finally:
        before.read = real
    return out


def main(args: list[str]) -> None:
    """Print the comparison; end with 1 where the switch must stay off."""
    if len(args) == 3 and args[0] == "--counter":
        print(json.dumps(counter(*map(Path, args[1:])), ensure_ascii=False, indent=1))
        return
    if len(args) != 2:
        raise SystemExit(__doc__)
    found = compare(*map(Path, args))
    print(json.dumps(found, ensure_ascii=False, indent=1))
    if found["stops"]:
        raise SystemExit(f"STOPS THE SWITCH: {len(found['stops'])} findings")
    print("NOTHING STOPS THE SWITCH in the demo question")


if __name__ == "__main__":
    main(sys.argv[1:])
