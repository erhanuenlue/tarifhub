"""Do the two official files of one edition say the same of a position, and what changed in the list outside its positions?

The BAG publishes the Analysenliste as a workbook and as a PDF. In the PDF each position has its own entry in chapter 6, under
the labels that are the workbook's columns. This module reads the entry by those labels (``entries``), compares it with the
workbook's row (``compared``) and says where the wording differs, both texts verbatim, each with the place it opens at. It
does not say which file is right, and no model is asked. Nothing of it reaches an evidence answer.

The rule, fixed on 25 December 2026 before any result was looked at. It holds for every position alike:

* both texts are read after Unicode NFKC; case, whitespace, soft hyphens (any invisible format character), «http://» and
  «https://», quotation marks and punctuation do not count;
* a mark directly between two digits counts («1285.00», «1-10»), also where a line break follows the dash of a range. A dash
  is a dash, whatever its length;
* the signs ± < > ≥ ≤ % / + = * count, and so does any other symbol;
* the tax points are compared as decimals (ADR-016).

A position is «verglichen» only when the number, the tax points and every label of its entry were read exactly once and in their
order, and the workbook holds its row with every column. Anything else is «nicht verglichen»: a failed reading never looks like
two equal texts.

``general_change`` is the one statement that changed between January and July 2026 and belongs to no position. It is given only
while the PDFs of both editions and the commentary print the quoted sentences at the named pages.
"""

from __future__ import annotations

import collections
import re
import subprocess
import unicodedata
import xml.etree.ElementTree as ET  # poppler's output on hash-checked bytes, as analyst_api reads it
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from difflib import SequenceMatcher

import evidence_answer as ea
import evidence_cut
from tarifhub_ingest.ingestion.edition_comparison import _decimal_text
from tarifhub_ingest.mappers.tariff_mapper import _to_decimal

SCHEMA = "list-check/1"
COMPARED, NOT_COMPARED = "verglichen", "nicht verglichen"
TARIFF = "TP"
NAME = "Bezeichnung"
#: the eight text columns, named alike in the workbook's header and in the PDF's entry
COLUMNS = (
    NAME, "Analysentechnik", "Probenmaterial", "Resultat", "Anwendungen pro Primärprobe", "Kumulierbarkeit", "Limitationen", "Bemerkungen",
)
AROUND = 8  # the most words shown around a differing place

Word = tuple[str, float, float, float, float]  # text, xMin, yMin, xMax, yMax (PDF points), as analyst_api.page_words reads it
Span = tuple[int, int]
Mark = Callable[[list[Word], str, int], tuple[bool, list[tuple[float, float, float, float]]]]

# --------------------------------------------------------------------------- #
# The rule: which characters of a text count
# --------------------------------------------------------------------------- #

_SIGNS = frozenset("%/*")  # punctuation to Unicode, and signs that count; ± < > ≥ ≤ + = are symbols and count as such
_DASHES = "-\u2212"  # beside the category Pd: the minus sign
_ACCENTS = frozenset("´`")  # typed for a quotation mark; NFKC would make a letter's accent of the first
_WEB = re.compile(r"https?://")
_AFTER_A_RANGE = re.compile(r"[^\S\n]*\n\s*")


def _characters(text: str) -> Iterator[tuple[str, int]]:
    """The text after NFKC and without case, each character with the place in ``text`` it comes from."""
    start = 0
    while start < len(text):
        end = start + 1
        while end < len(text) and unicodedata.combining(text[end]):
            end += 1  # a letter and its accents are normalised together
        held = "'" if text[start] in _ACCENTS else unicodedata.normalize("NFKC", text[start:end]).casefold()
        yield from ((c, start) for c in held if unicodedata.category(c) != "Cf")
        start = end


def _dash(c: str) -> bool:
    return c in _DASHES or unicodedata.category(c) == "Pd"


def _counted(text: str) -> list[tuple[str, int]]:
    """The characters that count, each with its place in ``text``."""
    held = list(_characters(text))
    line = "".join(c for c, _ in held)
    web = {i for m in _WEB.finditer(line) for i in range(*m.span())}
    out = []
    for i, (c, at) in enumerate(held):
        if c.isspace() or i in web or unicodedata.category(c) == "Cc":
            continue
        if c not in _SIGNS and (unicodedata.category(c).startswith("P") or _dash(c)):
            broken = _AFTER_A_RANGE.match(line, i + 1) if _dash(c) else None
            after = broken.end() if broken else i + 1
            if not (i and line[i - 1].isdecimal() and line[after : after + 1].isdecimal()):
                continue
            c = "-" if _dash(c) else c
        out.append((c, at))
    return out


def _words(text: str) -> list[tuple[str, int, int]]:
    """The words of the text, each as what counts of it and its span; one of which nothing counts is no word."""
    held = collections.deque(_counted(text))
    out = []
    for m in re.finditer(r"\S+", text):
        counts = ""
        while held and held[0][1] < m.end():
            counts += held.popleft()[0]
        if counts:
            out.append((counts, *m.span()))
    return out


# --------------------------------------------------------------------------- #
# The comparison of two texts
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Difference:
    """Where two texts differ, for each of them: the spans of the words that differ, and the places as runs of its words
    (an empty run where only the other text holds words)."""

    words: tuple[list[Span], list[Span]]
    places: tuple[list[Span], list[Span]]


def _split(one: list[str], other: list[str]) -> tuple[int, int]:
    """How many words from the start say the same in both, however they are split."""
    i = j = same = 0
    a = b = ""
    best = (0, 0)
    while True:
        if a == b:
            best = (i, j)
        if len(a) <= len(b) and i < len(one):
            a, i = a + one[i], i + 1
        elif j < len(other):
            b, j = b + other[j], j + 1
        else:
            return best
        same = min(len(a), len(b))
        if a[:same] != b[:same]:
            return best


def differing(one: str, other: str) -> Difference | None:
    """Where the two texts differ after the rule, or None where they say the same."""
    if [c for c, _ in _counted(one)] == [c for c, _ in _counted(other)]:
        return None
    mine, others = _words(one), _words(other)
    a, b = [w for w, _, _ in mine], [w for w, _, _ in others]
    runs = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal" or "".join(a[i1:i2]) == "".join(b[j1:j2]):
            continue  # the same characters, split into words otherwise
        i, j = _split(a[i1:i2], b[j1:j2])
        i1, j1 = i1 + i, j1 + j
        i, j = _split([w[::-1] for w in reversed(a[i1:i2])], [w[::-1] for w in reversed(b[j1:j2])])
        runs.append((i1, i2 - i, j1, j2 - j))
    return Difference(
        words=([mine[k][1:] for i1, i2, _, _ in runs for k in range(i1, i2)], [others[k][1:] for _, _, j1, j2 in runs for k in range(j1, j2)]),
        places=([(i1, i2) for i1, i2, _, _ in runs], [(j1, j2) for _, _, j1, j2 in runs]),
    )


@dataclass(frozen=True)
class Part:
    """A stretch of a text, verbatim, and whether it is a word that differs."""

    text: str
    differs: bool


@dataclass(frozen=True)
class Place:
    """The places of one text that differ, each with a few words around it, and whether the text goes on beyond them."""

    windows: list[list[Part]]
    spans: list[Span]
    cut_before: bool
    cut_after: bool


def parts(text: str, words: Sequence[Span], within: Span | None = None) -> list[Part]:
    """The text (or the span of it) in stretches that differ and stretches that do not; joined they are the text again."""
    at, end = within or (0, len(text))
    out = []
    for s, e in words:
        if at <= s and e <= end:
            out += [Part(text[at:s], False), Part(text[s:e], True)]
            at = e
    return [p for p in [*out, Part(text[at:end], False)] if p.text]


def place(text: str, words: Sequence[Span], places: Sequence[Span]) -> Place:
    """Each place with up to AROUND words around it, half before and half after, or more on one side where the other has
    fewer; places that touch are one."""
    held = _words(text)
    windows: list[list[int]] = []
    for first, last in places:
        before = min(first, max(AROUND // 2, AROUND - (len(held) - last)))
        after = min(len(held) - last, AROUND - before)
        if windows and first - before <= windows[-1][1]:
            windows[-1][1] = max(windows[-1][1], last + after)
        else:
            windows.append([first - before, last + after])
    windows = [w for w in windows if w[0] < w[1]]
    spans = [(held[a][1], held[b - 1][2]) for a, b in windows]
    return Place(
        windows=[parts(text, words, span) for span in spans],
        spans=spans,
        cut_before=bool(windows) and windows[0][0] > 0,
        cut_after=bool(windows) and windows[-1][1] < len(held),
    )
