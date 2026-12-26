"""Counts of the position link over stored statements, beside a second reading of the BAG's PDF. No model call.

    python scripts/recount.py sections --pdf <commentary of 1 July 2026>   # writes sections.json, once
    python scripts/recount.py                                              # writes results.json
    python scripts/recount.py --check                                      # exit 1 when results.json differs

The second reading knows neither the stored passages nor position_link.py: it takes the words pdftotext prints, cuts them
at the section headings, gives each footnote to the section whose text calls it (read by eye, FOOTNOTES) and notes every
number of a position's form. Both readings must agree wherever a number decides. Where position_link.py says more than a
number does, a name or the correction of a reference, the counts say so in a column of their own.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
EVIDENCE = FOLDER.parent
sys.path[:0] = [str(EVIDENCE.parents[1] / "tools" / "commentary_rag")]

import attribution  # noqa: E402 - after the path
import passage_links  # noqa: E402
import position_link  # noqa: E402
import test_all_changed_positions as stored  # noqa: E402 - the recorded inputs of the 174 answers

COMMENTARY = "fe1856df9f7d0023aac52e13dc61a0055a7105b4810f18cc8822366625af5105"
FOOTNOTES = {"1": "2.3", "2": "2.4", "3": "2.4", "4": "2.5"}
CODE = re.compile(r"(?<![\d.'])\d{4}\.\d{2}(?!\d)")
HEADING = re.compile(r"\s{0,6}(\d\.\d\s|\d\.\s{3})\s*[A-ZÄÖÜ]")
RECORDS = stored.INPUTS["records"]
POSITIONS = {p: passage_links.resolved([b["item"]], RECORDS)[0] for p, b in stored.INPUTS["briefs"].items()}
KNOWN = attribution.names(RECORDS)
SWITCH = "2026-12-24-local-model-switch"
# stored runs of the days before, over the same commentary: evidence folders by the day they start with
EARLIER = ("2026-12-15", "2026-12-16", "2026-12-18", "2026-12-20")


def sections(pdf: Path) -> dict[str, list[str]]:
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != COMMENTARY:
        raise SystemExit("not the commentary of 1 July 2026")
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    found: dict[str, list[str]] = {}
    current = None
    for page in text.split("\f")[2:]:  # behind the title and the contents
        note = None
        for line in page.split("\n"):
            if re.fullmatch(r"\s*\d\s*", line):
                note = FOOTNOTES[line.strip()]
            elif not note and (heading := HEADING.match(line)):
                current = heading[1].strip().rstrip(".")
            if at := note or current:
                found.setdefault(at, []).append(line)
    return {k: sorted(set(CODE.findall(re.sub(r"\s+", " ", " ".join(v))))) for k, v in found.items()}


def tally(statements: list[tuple[list[str], list[str]]], numbers: dict[str, list[str]]) -> dict:
    """What the lines of these statements say, by position and kind, and where the second reading says something else."""
    kinds, differs, silent = Counter(), Counter(), 0
    for positions, citations in statements:
        lines = position_link.links(citations, [POSITIONS[p] for p in positions], RECORDS)
        silent += bool(lines) and all(line["kind"] == "none" for line in lines)
        for line in lines:
            for position in line["positions"]:
                kinds[line["kind"]] += 1
                printed = any(position in numbers.get(RECORDS[c]["section"], []) for c in citations)
                if printed != (line["kind"] != "none"):
                    by_name = position in KNOWN.values() and "mit dem Namen" in line["text"]
                    differs["name" if by_name else line["kind"] if line["kind"] == "correction" else "UNEXPLAINED"] += 1
    return {"statements": len(statements), "lines": dict(sorted(kinds.items())), "no_link_at_all": silent, "differs": dict(differs)}


def claims(value: object, positions: list[str] | None = None) -> Iterator[tuple[list[str], list[str], str]]:
    """Every stored statement below a value with the positions of its question, where all its passages are known."""
    if isinstance(value, dict):
        own = value.get("positions")
        if isinstance(own, list) and own and all(isinstance(p, str) and p in POSITIONS for p in own):
            positions = own
        checks = (value.get("verification") or {}).get("checks") if isinstance(value.get("verification"), dict) else None
        if checks and all(isinstance(c, dict) and c.get("position") in POSITIONS for c in checks):
            positions = [c["position"] for c in checks]
        if positions and isinstance(value.get("claims"), list):
            for claim in value["claims"]:
                cited = claim.get("citations") if isinstance(claim, dict) else None
                if cited and isinstance(claim.get("text"), str) and all(c in RECORDS for c in cited):
                    yield positions, cited, claim["text"]
        for below in value.values():
            yield from claims(below, positions)
    elif isinstance(value, list):
        for below in value:
            yield from claims(below, positions)


def judged() -> list[tuple[str, list[str], list[str]]]:
    """The 71 shown statements of entry 14 with the author's verdict, from his sheet and its key."""
    folder = EVIDENCE / "2026-12-18-pair-b"
    keys = {r["row"]: r for r in json.loads((folder / "label-key.json").read_text(encoding="utf-8"))["rows"]}
    out = []
    for block in re.split(r"\n## (?=Z\d+)", (folder / "label-sheet-erhan.md").read_text(encoding="utf-8"))[1:]:
        verdict = re.search(r"\[x\] (nicht belegt|belegt|teilweise)", re.search(r"Urteil: (.*)", block)[1])[1]
        positions = re.search(r"Positionen: (.+)", block)[1].split(", ")
        out.append((verdict, positions, keys[block[:3]]["citations"]))
    return out


def switched() -> Iterator[tuple[str, bool, list[str], list[str]]]:
    """Every statement of the runs of 24 December: arm, whether the product would have shown it, positions, citations."""
    for name in ("runs-comparison.json", "runs-rule.json"):
        for run in json.loads((EVIDENCE / SWITCH / name).read_text(encoding="utf-8"))["runs"]:
            for record in (t["record"] for t in run["tries"] if t.get("record")):
                gate = (record.get("gate") or {}).get("statements", [])
                shown = {s["index"] for s in gate if s.get("mark") == "confirmed" and s.get("where", "claims") == "claims"}
                for i, claim in enumerate((record.get("answer") or {}).get("claims", [])):
                    yield run["arm"], i in shown, record["positions"], claim["citations"]


def approved() -> dict:
    """Every approved commentary sentence on the product page: its bridges there and the kind here."""
    found: dict[str, Counter] = {}

    def walk(value: object, position: str) -> None:
        if isinstance(value, dict):
            if {"bridges", "segments", "role"} <= value.keys():
                cited = list(dict.fromkeys(s["passage_id"] for s in value["segments"]))
                (line,) = position_link.links(cited, [POSITIONS[position]], RECORDS)
                found.setdefault("+".join(sorted({b["kind"] for b in value["bridges"]})), Counter())[line["kind"]] += 1
                return
            for below in value.values():
                walk(below, position)
        elif isinstance(value, list):
            for below in value:
                walk(below, position)

    for position in POSITIONS:
        walk(stored.answer(position).model_dump(mode="json"), position)
    return {k: dict(sorted(v.items())) for k, v in sorted(found.items())}


def pairs(numbers: dict[str, list[str]]) -> dict:
    """Each of the 174 positions beside each stored passage of July 2026."""
    alone = [([p], [c]) for p in POSITIONS for c in RECORDS]
    return tally(alone, numbers)


def reversed_meaning() -> dict | None:
    """The false statements of the measurement of reversed meanings, beside the true ones they were made from."""
    folder = next(iter(sorted(EVIDENCE.glob("*-reversed-meaning"))), None)
    if folder is None:
        return None
    sys.path.insert(0, str(folder / "scripts"))
    import reversed_meaning as measured  # noqa: PLC0415 - only where that page is in the repository

    out = {}
    for name, false in (("false", True), ("true", False)):
        rows = [r for r in measured.rows() if (r["group"] != "control") == false]
        out[name] = {"statements": len(rows), "with_a_link": sum(
            any(line["kind"] != "none" for line in position_link.links(r["citations"], [POSITIONS[p] for p in r["positions"]], RECORDS))
            for r in rows)}  # fmt: skip
    return out


def results() -> dict:
    numbers = json.loads((FOLDER / "sections.json").read_text(encoding="utf-8"))["numbers"]
    entry = judged()
    runs = list(switched())
    earlier = {}
    for file in sorted(EVIDENCE.rglob("*.json")):
        if file.relative_to(EVIDENCE).parts[0].startswith(EARLIER):
            for positions, cited, text in claims(json.loads(file.read_text(encoding="utf-8"))):
                earlier.setdefault((tuple(positions), text, tuple(cited)), (positions, cited))
    return {
        "every_position_beside_every_passage": pairs(numbers),
        "approved_sentences": approved(),
        "entry_14": {v: tally([r[1:] for r in entry if r[0] == v], numbers) for v in ("belegt", "teilweise", "nicht belegt")},
        "runs_of_24_december": {
            f"{arm}, {'shown' if shown else 'withheld'}": tally([r[2:] for r in runs if r[:2] == (arm, shown)], numbers)
            for arm in ("new", "old") for shown in (True, False)
        },
        "earlier_runs": tally(list(earlier.values()), numbers),
        "reversed_meaning": reversed_meaning(),
    }  # fmt: skip


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", nargs="?", choices=("sections",))
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.command == "sections":
        made = {"document_sha256": COMMENTARY, "numbers": sections(args.pdf)}
        (FOLDER / "sections.json").write_text(json.dumps(made, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return 0
    text = json.dumps(results(), ensure_ascii=False, indent=1) + "\n"
    if args.check:
        return int(text != (FOLDER / "results.json").read_text(encoding="utf-8"))
    (FOLDER / "results.json").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
