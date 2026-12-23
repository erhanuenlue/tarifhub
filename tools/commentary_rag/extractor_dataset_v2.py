"""Dataset V2 of the Z3 change extractor: V1 with Erhan's judgements."""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce

HERE = Path(__file__).resolve().parent
HAND_CHECK_PAGE = (
    HERE.parents[1] / "docs" / "evidence" / "2026-12-20-z3-label-hand-check.md"
)

_ROW = re.compile(
    r"^### \d+\. Sheet row (\d+): position (\d{4}\.\d{2}), edition ([\d-]+)$", re.M
)
_SENTENCE_ID = re.compile(r"^\| Role, family, sentence \| .*`([^`]+/p\d+/n\d+)`", re.M)
_PAGE_SPAN = {
    "beleg": re.compile(r"^\| Evidence span \(rule E\), characters (\d+)-(\d+) \|", re.M),
    "begruendung": re.compile(
        r"^\| Reason span \(rule R\), characters (\d+)-(\d+) \|", re.M
    ),
}
_NOTE_SPAN = {
    "beleg": re.compile(r"Evidence span `\[(\d+), (\d+)\)`"),
    "begruendung": re.compile(r"Reason span `\[(\d+), (\d+)\)`"),
}

Span = tuple[int, int]


@dataclass(frozen=True)
class Judged:
    """One row Erhan judged on 2026-12-20, as the hand-check page records it."""

    zeile: int
    sentence_id: str
    position: str
    sentence: str
    changed: bool
    verdict: str
    beleg: Span | None
    begruendung: Span | None


def read_hand_check(page: Path = HAND_CHECK_PAGE) -> list[Judged]:
    """The 28 rows of the hand-check page with the span of the rule or, in a correction, his."""

    text = Path(page).read_text(encoding="utf-8").split("\n## Result\n", maxsplit=1)[0]
    heads = list(_ROW.finditer(text))
    ends = [h.start() for h in heads[1:]] + [len(text)]
    return [
        _judged(h, text[h.end() : end]) for h, end in zip(heads, ends, strict=True)
    ]


def _judged(head: re.Match, block: str) -> Judged:
    changed = "| Label | `Aenderung` |" in block
    note = block.split("\nNote:", maxsplit=1)[1]
    spans = {}
    for field in ("beleg", "begruendung"):
        match = _NOTE_SPAN[field].search(note) or _PAGE_SPAN[field].search(block)
        spans[field] = (int(match[1]), int(match[2])) if match else None
    return Judged(
        zeile=int(head[1]),
        sentence_id=_SENTENCE_ID.search(block)[1],
        position=head[2],
        sentence=ce.normalize(re.search(r"^> (.*)$", block, re.M)[1]),
        changed=changed,
        verdict=re.search(r"^Verdict .*: (\w+)$", block, re.M)[1],
        **spans,
    )
