"""Where the commentary ties the passages of a statement to the asked position: what fixed code can know.

The judges read a statement beside the passages it cites and are never told which position the question was about. Often
the tie stands elsewhere in the cited section: in its heading, in a footnote, in a list on the next page. ``tie`` looks
for it and names the passages that complete the evidence. It never reads the statement. Per asked position the class is

* ``cited``        a cited passage prints the position's number;
* ``completed``    the cited section prints it elsewhere, or prints the short name the commentary itself ties to the
                   number («4700.00 «Auftragstaxe»»);
* ``designation``  only the leading words of the official designation stand in the cited section: a hint, no tie;
* ``none``         nothing of all that.

Only ``none`` may withhold without a model. ``cited`` is no release: the passage on 1779.00 prints 1777.00 as well.
``evidence`` holds the rest of the cited sections and every passage of the edition that prints the position, in the
commentary's order, whatever the order of the records.

A record needs ``edition``, ``section`` and ``text``. ``section_title`` is read where it is there, and only for the
class: a heading whose text begins on the next page stands in no passage. The evidence follows the texts alone, so it is
the same for records with the whole heading (the product's) and with its first line (texts.json).
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import attribution
import passage_links
import position_link

CLASSES = ("cited", "completed", "designation", "none")  # the nearest first
_RANGE = re.compile(r"(?<!\d)(\d{4}\.\d{2})\s*[-–]\s*(\d{4}\.\d{2})(?!\d)")
_PLACE = re.compile(r"/p(\d+)/s([^/]*)/(fn)?(\d+)$")
_SHORTEST_NAME = 6  # letters: «Ferritin» is a name, «Stern» may be any word


@dataclass(frozen=True)
class Tie:
    """The class of one asked position, what it was read from, and the passages that complete the evidence."""

    kind: str
    how: str | None
    evidence: tuple[str, ...]


def prints(text: str, code: str) -> bool:
    """Whether a text prints the position: its number (never an amount, «1368.00 TP»), a range that holds it («1901.00 -
    1901.40») or, as older commentaries write it, its four digits before a word («1776 Hyperphosphoryliertes ...»)."""
    if position_link._number(text, code):
        return True
    if any(a[:4] == b[:4] and float(a) <= float(code) <= float(b) for a, b in _RANGE.findall(text)):
        return True
    head, tail = code.split(".")
    short = rf"(?<![\d.'’]){head}\s+(?=[A-ZÄÖÜ][a-zäöü]{{3}})(?!Taxpunkt|Franken|Rappen)"
    return tail == "00" and re.search(short, text) is not None


def _lead(designation: str) -> str | None:
    """The leading words of a designation, up to its first comma or bracket: «Ferritin», «Vitamin D»."""
    lead = re.split(r"\s*[,(;:\n]", designation.strip(), maxsplit=1)[0].strip()
    return lead if len(lead) >= _SHORTEST_NAME else None


def place(passage_id: str, record: Mapping) -> tuple:
    """Where a passage stands in the commentary: by edition and page, footnotes below the text of their page."""
    found = _PLACE.search(passage_id)
    if not found:
        return record["edition"], record.get("page") or 0, 0, (), 0, passage_id
    page, section, note, number = found.groups()
    numbers = tuple(int(n) for n in re.findall(r"\d+", section))
    return record["edition"], int(page), int(note is not None), numbers, int(number), passage_id


def tie(citations: Sequence[str], position: Mapping[str, str], records: Mapping[str, Mapping]) -> Tie:
    """The tie between the cited passages and one asked position (``bag_code``, ``designation``)."""
    code = position["bag_code"]
    cited = [p for p in dict.fromkeys(citations) if p in records]
    editions = {records[p]["edition"] for p in cited}
    own = {p: r for p, r in records.items() if r["edition"] in editions}
    sections = {passage_links._section(records[p]) for p in cited if records[p]["section"] is not None}
    beside = [p for p, r in own.items() if p in cited or passage_links._section(r) in sections]
    printing = {p for p, r in own.items() if prints(r["text"], code)}
    evidence = tuple(
        sorted((p for p in own if p not in cited and (p in beside or p in printing)), key=lambda p: place(p, own[p]))
    )
    if at := next((p for p in cited if p in printing), None):
        return Tie("cited", f"number:{at}", evidence)
    if at := next((p for p in sorted(beside, key=lambda p: place(p, own[p])) if p in printing), None):
        return Tie("completed", f"section:{at}", evidence)
    if any(prints(own[p].get("section_title") or "", code) for p in beside):
        return Tie("completed", "heading", evidence)
    for edition in sorted(editions):
        known = attribution.names({p: r for p, r in own.items() if r["edition"] == edition})
        for p in beside:
            if own[p]["edition"] == edition and (name := position_link._name(own[p]["text"], code, known)):
                return Tie("completed", f"name:{name}", evidence)
    lead = _lead(position.get("designation") or "")
    if lead and any(re.search(rf"\b{re.escape(lead)}", own[p]["text"], re.IGNORECASE) for p in beside):
        return Tie("designation", lead, evidence)
    return Tie("none", None, evidence)


def together(citations: Sequence[str], positions: Sequence[Mapping[str, str]], records: Mapping[str, Mapping]) -> Tie:
    """The tie of a statement asked about several positions: the nearest one gives the class, and the evidence of all
    of them completes the cited passages."""
    ties = [tie(citations, p, records) for p in positions]
    if not ties:
        return Tie("none", None, ())
    nearest = min(ties, key=lambda t: CLASSES.index(t.kind))
    every = {p for t in ties for p in t.evidence}
    return Tie(nearest.kind, nearest.how, tuple(sorted(every, key=lambda p: place(p, records[p]))))
