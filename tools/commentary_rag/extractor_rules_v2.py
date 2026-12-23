"""Rules E and R of the Z3 training data, corrected after the hand check of 2026-12-20.

Written from the 28 rows Erhan judged that day (``docs/evidence/2026-12-20-z3-label-hand-check.md``)
and from no other row; frozen with their first commit, before his marks of 22 and 23 December 2026
were read. V1 keeps its own rules (:func:`extractor_dataset.evidence_span`, ``reason_span``).

Rule E, the evidence of a position, is the whole statement that names it, not one clause of it:

* **Sentence.** Enumerations, conditions, restrictions and relative clauses belong to the statement.
  A semicolon, a further main clause after ", und" and a remark with "wobei" end it. A reported
  decision starts at its "dass" clause. A reason clause before or after the statement is cut off,
  unless it alone names the position.
* **Heading** (a section number, or "Position(en) NNNN.NN" up to a colon). With a colon the evidence
  is the heading and its title; the title ends where a capitalised article or demonstrative opens the
  next sentence. Without a colon, or without such an end, it runs on through the first statement and
  leaves out the relative clause that follows. A heading that lists several changes gives the changes
  that name the position. A position only the text after the title names is read in that text.
* **List** ("...: - point, und - point"). The line above the list through the point that names the
  position; for a position of that line, through the first point.

Rule R, the reason, is the clause of the first reason cue as in V1. A clause opened by da, weil, denn,
zumal, damit or um ... zu now keeps the clauses that depend on it, up to the main clause or the end of
the statement. Whether the reason explains the change of this edition is not checked.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import extractor_dataset as ds

_AUXILIARY = (
    r"wird|werden|wurden?|ist|sind|war|waren|hat|haben|hatten?|kann|können|darf|dürfen|muss|müssen"
    r"|soll|sollen"
)
_FINITE = rf"(?:{_AUXILIARY}|gilt|gelten|bleibt|bleiben|entfällt|entfallen)\b"
_STARTS_FINITE = re.compile(rf"\s*{_FINITE}")
_ENDS_OPEN = re.compile(rf"\b(?:{_AUXILIARY})\s*$")
_HAS_FINITE = re.compile(rf"\b{_FINITE}")
_RELATIVE = re.compile(
    r"\s*(?:(?:an|auf|aus|bei|durch|für|gegen|in|mit|nach|über|um|unter|von|vor|zu)\s+)?"
    r"(?:der|die|das|den|dem|dessen|deren|denen|welche[mnrs]?)\s+(?!Position)"
)
_REMARK = re.compile(r"\s*wobei\b")
_DASS = re.compile(r"\s*dass\b")
_AND = re.compile(r"\s*und\s+")
_OPENS_REASON = re.compile(r"\s*(?:da|weil|denn|zumal|damit|um)\b", re.IGNORECASE)

_SECTION = re.compile(r"\d{1,2}(?:\.\d{1,2})+\.?\s+(?=[A-ZÄÖÜ«])")
_POSITION_LABEL = re.compile(r"Position(?:en)?\s+\d{4}\.\d{2}")
_NEW_SENTENCE = re.compile(
    r"(?<=[^\s.:;,])\s+(?=(?:Die|Der|Das|Den|Dem|Diese[mnrs]?|Eine?[mnrs]?)\s)"
)
_CHANGE_NOUN = (
    r"(?:Neua|A)ufnahmen?|(?:Ergänzung|Korrektur|Streichung|Anpassung|Änderung|Erweiterung"
    r"|Einschränkung|Verlängerung|Wiederherstellung|Aufhebung|Löschung|Verschiebung|Umbenennung"
    r"|Präzisierung|Aktualisierung|Erhöhung|Senkung|Befristung|Einführung)(?:en)?"
)
_LISTED_CHANGE = re.compile(
    rf"(?P<link>^|,\s+|\s+(?:und|sowie|oder)\s+)(?=(?:{_CHANGE_NOUN})"
    r"\s+(?:der|des|die|das|von|vom|zu|zur|zum|in|im|einer|eines|für)\b)"
)
_POINT = re.compile(r"(?<=\s)[-–•]\s+(?=[A-ZÄÖÜ])")
_TAIL = re.compile(r"(?:[\s,;]|\bund\b)+$")

Span = tuple[int, int]


def evidence_span(sentence: str, code: str) -> Span:
    """Rule E: the statement, heading or list point that names ``code``."""

    at = [start for c, start, _ in ce.mentions(sentence) if c == code]
    whole = ds._trim(sentence, 0, len(sentence))
    if not at:
        return whole
    return _heading(sentence, at) or _statement(sentence, 0, len(sentence), at)


def reason_span(sentence: str) -> Span | None:
    """Rule R: the clause of the first reason cue with the clauses that depend on it, or None."""

    cue = ds._REASON_CUE.search(sentence)
    if cue is None:
        return None
    return _reason(sentence, cue.start(), _unit_of(sentence, cue.start()))


def _heading(sentence: str, at: list[int]) -> Span | None:
    """The evidence in a heading sentence, or None when the sentence has no heading."""

    section = _SECTION.match(sentence)
    colon = _heading_colon(sentence)
    if colon is None and section is None:
        return None
    changes = (
        _listed_changes(sentence, section.end()) if section and colon is None else []
    )
    if changes:
        named = [c for c in changes if any(c[0] <= i < c[1] for i in at)]
        end = changes[-1][1]
        if named:
            return ds._trim(sentence, named[0][0], named[-1][1])
    elif colon is not None:
        end = _title_end(sentence, colon + 1) or _first_statement_end(
            sentence, colon + 1
        )
    else:
        end = _first_statement_end(sentence, 0)
    if not changes and at[0] < end:
        return ds._trim(sentence, 0, end)
    after = [i for i in at if i >= end]
    start = end + 1 if sentence[end : end + 1] in {",", ";"} else end
    return _statement(sentence, start, len(sentence), after)


def _heading_colon(sentence: str) -> int | None:
    """The colon that closes a heading's label: before it no finite verb, after it no list."""

    if not (_SECTION.match(sentence) or _POSITION_LABEL.match(sentence)):
        return None
    colon = next((b for b in ds._boundaries(sentence) if sentence[b] == ":"), None)
    if colon is None or _HAS_FINITE.search(sentence[:colon]):
        return None
    return None if _points(sentence, colon, len(sentence)) else colon


def _title_end(sentence: str, start: int) -> int | None:
    """Where a new sentence opens after a title, outside quotes and parentheses."""

    outside = _outside(sentence)
    return next(
        (
            m.start()
            for m in _NEW_SENTENCE.finditer(sentence, start)
            if outside[m.start()]
        ),
        None,
    )


def _first_statement_end(sentence: str, start: int) -> int:
    """The end of the first statement after ``start``: the comma before a relative clause, a
    remark, a reason or a further statement, unless the main clause goes on after that clause."""

    for b, following, rest in _commas(sentence, start, len(sentence)):
        if sentence[b] == ";" or _REMARK.match(following) or _further(following):
            return b
        if _OPENS_REASON.match(following):
            return b
        if _RELATIVE.match(following) and not _STARTS_FINITE.match(rest):
            return b
    return len(sentence)


def _listed_changes(sentence: str, start: int) -> list[Span]:
    """The changes a heading lists ("Ergänzung der ..., Korrektur der ... und Streichung der ...");
    empty unless it opens with one and names at least two."""

    outside = _outside(sentence)
    found = [
        m
        for m in _LISTED_CHANGE.finditer(sentence[start:])
        if outside[start + m.start()]
    ]
    if len(found) < 2 or found[0].start() != 0:
        return []
    starts = [start + m.end() for m in found]
    last = starts[-1]
    end = min(
        _title_end(sentence, last) or len(sentence),
        _first_statement_end(sentence, last),
    )
    ends = [start + m.start() for m in found[1:]] + [end]
    return list(zip(starts, ends, strict=True))


def _statement(sentence: str, lo: int, hi: int, at: list[int]) -> Span:
    """The statement in ``[lo, hi)`` that names the position: a list point with its line, or the
    first unit with a change word, without a reporting clause and without a reason clause."""

    listed = _list_span(sentence, lo, hi, at)
    if listed:
        return listed
    units = [
        u for u in _units(sentence, lo, hi) if any(u[0] <= i < u[1] for i in at)
    ] or [(lo, hi)]
    start, end = next(
        (u for u in units if ds._CHANGE_WORD.search(sentence[u[0] : u[1]])), units[0]
    )
    named = [i for i in at if start <= i < end]
    for b, following, _ in _commas(sentence, start, end):
        if _DASS.match(following) and named and named[0] > b:
            start = b + 1
            break
    return _without_reason(sentence, *ds._trim(sentence, start, end), named)


def _without_reason(sentence: str, start: int, end: int, named: list[int]) -> Span:
    while True:
        cue = ds._REASON_CUE.search(sentence, start, end)
        if cue is None:
            return start, end
        reason = _reason(sentence, cue.start(), (start, end))
        if reason[0] <= start and _STARTS_FINITE.match(sentence[reason[1] + 1 : end]):
            cut = ds._trim(sentence, reason[1] + 1, end)
        elif reason[0] > start and reason[1] >= end:
            cut = ds._trim(sentence, start, reason[0] - 1)
            cut = (cut[0], cut[1] - 1) if sentence[cut[1] - 1] in ",;:" else cut
        else:
            return start, end
        if not any(cut[0] <= i < cut[1] for i in named):
            return start, end
        start, end = cut


def _reason(sentence: str, cue: int, unit: Span) -> Span:
    bounds = [b for b in ds._boundaries(sentence) if unit[0] <= b < unit[1]]
    start = max((b + 1 for b in bounds if b < cue), default=unit[0])
    end = min((b for b in bounds if b >= cue), default=unit[1])
    if _OPENS_REASON.match(sentence[start:end]):
        end = _reason_end(sentence, start, end, unit)
    return ds._trim(sentence, start, end)


def _reason_end(sentence: str, start: int, end: int, unit: Span) -> int:
    """The end of a reason clause: before the main clause that follows it, else the statement's end
    when a complete main clause stands before it, else after its relative clauses."""

    following = [(b, text) for b, text, _ in _commas(sentence, start, unit[1])]
    for b, text in following:
        if _STARTS_FINITE.match(text):
            return b
    before = sentence[unit[0] : start].rstrip(" ,;:")
    if before and not _ENDS_OPEN.search(before):
        return unit[1]
    for b, text in following:
        if not _RELATIVE.match(text):
            return b
    return unit[1] if following else end


def _list_span(sentence: str, lo: int, hi: int, at: list[int]) -> Span | None:
    colon = next(
        (
            b
            for b in ds._boundaries(sentence)
            if lo <= b < hi and sentence[b] == ":" and _points(sentence, b, hi)
        ),
        None,
    )
    if colon is None:
        return None
    points = _points(sentence, colon, hi)
    ends = [*points[1:], hi]
    end = next(e for e in ends if at[0] < e)
    tail = _TAIL.search(sentence, lo, end)
    return ds._trim(sentence, lo, tail.start() if tail and end < hi else end)


def _points(sentence: str, colon: int, hi: int) -> list[int]:
    """The starts of the list points after ``colon``; empty unless one follows it directly."""

    outside = _outside(sentence)
    points = [m.start() for m in _POINT.finditer(sentence, colon, hi)]
    points = [p for p in points if outside[p]]
    return points if points and not sentence[colon + 1 : points[0]].strip() else []


def _unit_of(sentence: str, index: int) -> Span:
    units = _units(sentence, 0, len(sentence))
    return next((u for u in units if u[0] <= index < u[1]), (0, len(sentence)))


def _units(sentence: str, lo: int, hi: int) -> list[Span]:
    """The statements of ``[lo, hi)``: cut at semicolons, remarks and further main clauses."""

    units, start = [], lo
    for b, following, _ in _commas(sentence, lo, hi):
        further = _further(following)
        if sentence[b] == ";" or _REMARK.match(following) or further:
            units.append((start, b))
            start = b + 1 + (further or 0)
    units.append((start, hi))
    return [ds._trim(sentence, *u) for u in units]


def _further(following: str) -> int | None:
    """The length of "und " when a main clause with its own subject follows it, else None."""

    link = _AND.match(following)
    if link is None or _STARTS_FINITE.match(following[link.end() :]):
        return None
    verb = _HAS_FINITE.search(following, link.end())
    if verb is None or not following[verb.end() :].strip(" ."):
        return None
    return link.end()


def _commas(sentence: str, lo: int, hi: int) -> list[tuple[int, str, str]]:
    """Each comma or semicolon of ``[lo, hi)`` outside quotes and parentheses, with the segment
    that follows it and the segment after that."""

    marks = [
        b for b in ds._boundaries(sentence) if lo <= b < hi and sentence[b] in ",;"
    ]
    edges = [*marks, hi, hi]
    return [
        (b, sentence[b + 1 : edges[k + 1]], sentence[edges[k + 1] + 1 : edges[k + 2]])
        for k, b in enumerate(marks)
    ]


def _outside(sentence: str) -> list[bool]:
    """Per character, whether it stands outside quotes and parentheses."""

    out, stack = [], []
    for ch in sentence:
        if stack and ch == stack[-1]:
            stack.pop()
            out.append(False)
            continue
        if ch in ds._QUOTES:
            stack.append(ds._QUOTES[ch])
        out.append(not stack)
    return out
