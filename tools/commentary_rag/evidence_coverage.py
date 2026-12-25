"""Is a place of the BAG commentary left out that names a changed position?

This check shares no list with the answers: it walks through every passage of the July commentary itself, footnotes, rows of
the table and section titles included, cuts it into units by its own rules and finds each number of a changed position. Which
positions changed the caller says from the two lists, never from the answers: an answer that is missing altogether is left out
at each of its places. Each place and position must then be exactly one of

* ``shown``: a quote of the answer to that position holds the number at that place;
* ``link``: a section's title or a footnote that a link in that answer opens there;
* ``decided``: a sheet put the sentence before Erhan for that position, and he does not want it shown. A «nein» that he was
  asked about again (``superseded_by``) decides nothing any more: only the later answer counts.

Anything else is a finding (``report``), and the test that runs this fails (test_short_answers.py). A quote that has gone
since its approval no longer holds is a finding too: only a «nein» decides against a place.

It sees places that name a number. A sentence that names none can still be missing: ``unasked`` lists those that no sheet
asked about, by section. That list is a stated limit, not a failure.

    python tools/commentary_rag/evidence_coverage.py <answers.json> <passages.json> <approvals.json> [<approvals.json> ...]

The answers are those of ask_all.py, the positions the ones of the comparison's own list in that file; the passages a file
with ``records``. Standard library only.
"""

from __future__ import annotations

import collections
import json
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

NUMBER = re.compile(r"(?<!\d)(?<!\d\.)\d{4}\.\d{2}(?!\d|\.\d)")
TABLE = "Bezeichnung Pos.-Nr. Kürzung um (in %) "
# what ends no sentence although a full stop stands there: a day before its month, an amount, an abbreviation
_NO_END = re.compile(r"(?:\b\d{1,2}|\bCHF \d+|\b(?:bzw|inkl|Pos|Nr|Abs|Art|ca|z\.B|resp|vgl|Anh))$")


class Unit(NamedTuple):
    """One place of the commentary: a sentence, a row of the table, a section's title or a footnote."""

    kind: str
    passage: str
    page: int
    section: str
    start: int
    end: int
    text: str


class Place(NamedTuple):
    """One changed position named at one place."""

    unit: Unit
    position: str
    at: int  # where in the passage the number stands


def _sentences(text: str, start: int) -> list[tuple[int, int]]:
    """The spans of the sentences from ``start`` on; a bullet begins a new one."""
    spans, begin = [], start
    for m in re.finditer(r"[.?!](?=\s+[A-ZÄÖÜ«•]|\s*$)|(?=•)", text[start:]):
        end = start + m.end()
        if m.group() == "." and end < len(text) and _NO_END.search(text[begin : end - 1]):
            continue
        if text[begin:end].strip(" •"):
            spans.append((begin, end))
        begin = end
    if text[begin:].strip():
        spans.append((begin, len(text)))
    return [(a + len(text[a:b]) - len(text[a:b].lstrip()), b) for a, b in spans]


def units(records: Mapping[str, Mapping]) -> list[Unit]:
    """Every passage cut into its units. Nothing of a passage is left out."""
    out = []
    for pid, r in records.items():
        text, section, start = r["text"], r["section"], 0

        def add(kind: str, a: int, b: int, pid: str = pid, r: Mapping = r) -> None:
            out.append(Unit(kind, pid, r["page"], r["section"], a, b, r["text"][a:b]))

        if "/fn" in pid:
            add("footnote", 0, len(text))
            continue
        title = f"{section} {r.get('section_title') or ''}".strip()
        at = text.find(title) if section else -1
        if at == 0 or (at > 0 and re.fullmatch(r"\d+\. [^.]+ ", text[:at])):  # behind its chapter's title
            add("title", 0, at + len(title))
            start = at + len(title)
        table = text.find(TABLE)
        if table >= 0:
            for a, b in _sentences(text[:table], start):
                add("sentence", a, b)
            row = table + len(TABLE)
            for m in re.finditer(r"\S.*? \d{4}\.\d{2} \d+(?:\.\d+)?(?= |$)", text[row:]):
                add("row", row + m.start(), row + m.end())
                start = row + m.end()
        for a, b in _sentences(text, start) if table < 0 or start > table else []:
            add("sentence", a, b)
    return out


def places(records: Mapping[str, Mapping], positions: Iterable[str]) -> list[Place]:
    """Each changed position at each unit that names it, once per unit."""
    wanted, out = set(positions), []
    for unit in units(records):
        first: dict[str, int] = {}
        for m in NUMBER.finditer(records[unit.passage]["text"], unit.start, unit.end):
            if m.group() in wanted:
                first.setdefault(m.group(), m.start())
        out += [Place(unit, position, at) for position, at in first.items()]
    return out


def _plain(text: str) -> str:
    return re.sub(r"[\s-]", "", text)


def _shown(answer: Mapping | None, place: Place) -> str | None:
    """How the answer to a position shows this place, or None, also where there is no answer."""
    if answer is None:
        return None
    (block,) = answer["positions"]
    holds = lambda s: s["passage_id"] == place.unit.passage and s["start"] <= place.at < s["end"]  # noqa: E731
    if any(holds(s) for e in block["elements"] if e["kind"] == "commentary" for s in e["segments"]):
        return "shown"
    if place.unit.kind not in ("title", "footnote"):
        return None  # a sentence that only a link quotes is shown nowhere as one
    opened = [s for e in block["elements"] for s in [*(e.get("sources") or []), *(s for b in e.get("bridges") or [] for s in b["sources"])]]
    for s in opened:
        found = _plain(" ".join(s["find"]))
        if s["kind"] == "commentary_pdf" and s["page"] == place.unit.page and place.position in found and found in _plain(place.unit.text):
            return "link"
    return None


def _refused(rows: Sequence[Mapping], place: Place) -> bool:
    """A sheet asked about this place for this position alone, he said that it is not to be shown, and that is his last word."""
    return any(
        r["status"] == "nicht zeigen" and not r.get("superseded_by") and r["target"] == [place.position]
        and any(s["passage_id"] == place.unit.passage and s["start"] <= place.at < s["end"] for s in r.get("segments") or [])
        for r in rows
    )


def report(records: Mapping[str, Mapping], positions: Iterable[str], answers: Mapping[str, Mapping], approvals: Sequence[Mapping]) -> dict:
    """Every place that names one of the changed ``positions`` with what became of it, and the findings by page, section and
    position."""
    rows = [r for a in approvals for r in a["rows"]]
    counted, findings = collections.Counter(), []
    found = places(records, positions)
    for place in found:
        state = _shown(answers.get(place.position), place) or ("decided" if _refused(rows, place) else None)
        counted[state or "left out"] += 1
        if state is None:
            u = place.unit
            findings.append({"position": place.position, "page": u.page, "section": u.section, "kind": u.kind, "text": u.text})
    return {"places": len(found), "by_kind": dict(collections.Counter(p.unit.kind for p in found)), "states": dict(counted), "left_out": findings}


def unasked(records: Mapping[str, Mapping], approvals: Sequence[Mapping]) -> dict[str, list[str]]:
    """The sentences that name no position of the list at all and that no sheet asked about, by section."""
    asked = [s for a in approvals for r in a["rows"] for s in r.get("segments") or []]
    out: dict[str, list[str]] = {}
    for u in units(records):
        if u.kind != "sentence" or NUMBER.search(u.text) or any(s["passage_id"] == u.passage and s["start"] < u.end and u.start < s["end"] for s in asked):
            continue
        out.setdefault(u.section, []).append(u.text)
    return out


def main(argv: list[str]) -> int:
    """Print the report; fail where a place is left out."""
    read = [json.loads(Path(name).read_text(encoding="utf-8")) for name in argv]
    answers = {p: a for p, a in read[0]["answers"].items() if "+" not in p}
    listed = [p["code"] for g in read[0]["questions"]["groups"] for p in g["positions"]]
    body = report(read[1]["records"], listed, answers, read[2:])
    rest = unasked(read[1]["records"], read[2:])
    print(json.dumps(body | {"sentences_without_a_number_no_sheet_asked_about": rest}, ensure_ascii=False, indent=1))
    return 1 if body["left_out"] else 0


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
