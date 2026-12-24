"""Every statement Erhan has judged on a sheet of human-ratings.md that the repository holds with its words
and citations: entries 9 to 14, 16, 24 and 25, and the statements of the comparison path in entry 15. The
single statements of entries 1 to 8 do not lie in the repository.

A statement counts as judged before when the same words cite the same passages. Words are compared with
spaces made single and the sign a table replaces («|») read as the sheet prints it; citations as a set.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator

from design import EVIDENCE

PID = r"\d{4}-\d\d-\d\d/p\d+/s[\d.]+/(?:fn)?\d+"
JUDGE = EVIDENCE / "2026-12-16-judge-v2"


def same_words(text: str) -> str:
    """A text as a sheet's table prints it."""
    return " ".join(text.replace("|", "/").split())


def _lines(path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _entry_9() -> Iterator[tuple[str, list[str]]]:
    sheet = (EVIDENCE / "2026-12-14-local-answer-input/sample-sheet-reviewed.md").read_text(encoding="utf-8")
    for block in re.split(r"^## (?=`[0-9a-f]{6}`)", sheet, flags=re.MULTILINE)[1:]:
        text = re.search(r"^> (.+)$", block, flags=re.MULTILINE)[1]
        yield text, re.findall(rf"^- `({PID})`:", block, flags=re.MULTILINE)


def _entry_10() -> Iterator[tuple[str, list[str]]]:
    sheet = (EVIDENCE / "2026-12-15-verify-display/s4-pruefblatt-bewertet.md").read_text(encoding="utf-8")
    for line in sheet.splitlines():
        cells = [c.strip() for c in line.split("|")[1:-1]]
        if cells and re.fullmatch(r"Aussage \d+", cells[0]):
            yield cells[1], re.findall(rf"`({PID})`", cells[2])


def _entry_11() -> Iterator[tuple[str, list[str]]]:
    labels = _json(JUDGE / "bundle/devset/labels.json")
    for r in [*_lines(JUDGE / "bundle/devset/statements.jsonl"), *_lines(JUDGE / "bundle/devset/pair_texts.jsonl")]:
        if "erhan" in str((labels.get(r["id"]) or {}).get("label_source", "")).lower():
            yield r["text"], r["citations"]


def _entry_12() -> Iterator[tuple[str, list[str]]]:
    for r in _lines(JUDGE / "bundle/sheets/facts-guard-mixed-statements.jsonl"):
        yield r["text"], r["citations"]


def _entry_13() -> Iterator[tuple[str, list[str]]]:
    for r in _lines(JUDGE / "new-questions-statements.jsonl"):
        yield r["text"], r["citations"]


def _entry_14() -> Iterator[tuple[str, list[str]]]:
    folder = EVIDENCE / "2026-12-18-pair-b"
    sheet = (folder / "label-sheet-erhan.md").read_text(encoding="utf-8")
    texts = dict(re.findall(r"^## (Z\d\d)$.*?^Aussage: «(.+?)»$", sheet, flags=re.MULTILINE | re.DOTALL))
    for r in _json(folder / "label-key.json")["rows"]:
        yield texts[r["row"]], r["citations"]


def _entry_15() -> Iterator[tuple[str, list[str]]]:
    # the sheet shows what the comparison page released; the stored runs hold the same with the passages
    for file in sorted((EVIDENCE / "2026-12-20-agent-live/stored/runs").glob("V0?.json")):
        for claim in _json(file)["answer"]["claims"]:
            yield claim["text"], claim["citations"]


def _entry_16() -> Iterator[tuple[str, list[str]]]:
    sheet = (EVIDENCE / "human-ratings/causal-support-sheet-erhan.md").read_text(encoding="utf-8")
    for block in re.split(r"^## b\d\d$", sheet, flags=re.MULTILINE)[1:]:
        text = re.search(r"^\*\*Aussage:\*\* (.+)$", block, flags=re.MULTILINE)[1]
        yield text, re.findall(rf"^> \*\*({PID})\*\*", block, flags=re.MULTILINE)


def _entry_24() -> Iterator[tuple[str, list[str]]]:
    sheet = (EVIDENCE / "2026-12-16-source-place/blind-sheet-erhan.md").read_text(encoding="utf-8")
    for line in sheet.splitlines():
        cells = [c.strip() for c in line.split("|")[1:-1]]
        if cells and re.fullmatch(r"\d+\.\d+", cells[0]):
            yield cells[1], re.findall(rf"`({PID})`", cells[2])


def _entry_25() -> Iterator[tuple[str, list[str]]]:
    for r in _json(EVIDENCE / "2026-12-17-judge-v2-evaluation/live/blind-sheet-key.json")["rows"]:
        yield r["text"], re.findall(rf"`({PID})`", " ".join(r["places"]))


ENTRIES = {9: _entry_9, 10: _entry_10, 11: _entry_11, 12: _entry_12, 13: _entry_13, 14: _entry_14,
           15: _entry_15, 16: _entry_16, 24: _entry_24, 25: _entry_25}  # fmt: skip


def judged() -> dict[tuple[str, frozenset[str]], list[int]]:
    """Words and passages of every statement judged before, with the entries that hold it."""
    out: dict[tuple[str, frozenset[str]], list[int]] = {}
    for number, entry in ENTRIES.items():
        for text, cited in entry():
            held = out.setdefault((same_words(text), frozenset(cited)), [])
            if number not in held:
                held.append(number)
    return out
