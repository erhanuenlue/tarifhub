"""The cuts of the evidence answer: one sentence of the BAG commentary as data (Belegantwort, STEP 1.2).

A brief entry holds a window and a start, not a whole sentence. This module reads the sentences
from the product passages of one index revision (product_index.records) and keeps every part of a
sentence as data: the document's SHA-256, the edition, the section, the page, the occurrence of the
same words on that page, the passage, the span ``[start, end)`` in the passage text and the SHA-256
of the part's UTF-8 text.

The rules are about punctuation and the printed page, never about what a sentence means:

* a section's first passage starts with its numbered heading, ``<section> <title>``; the heading is
  its own unit (a bridge, never a candidate) and the body starts after it;
* a sentence ends at ``.``, ``?`` or ``!`` before a space and a capital, a bullet or the end of the
  passage, never inside «...», never after a one- or two-digit number before a month (a date), and
  not certainly after a word of a few abbreviations or a lone capital (the unit is then uncertain);
* a sentence that ends with ``:`` before a bullet opens a list: the list's items belong to it, and
  a sentence after an item belongs to that item unless the page sets it at the start of a line left
  of the items' text (a new paragraph, read from the PDF's lines: ``Layout``);
* a passage that ends open goes on in the next main passage of its document and section, joined
  with one space; footnote passages (``.../fnN``) are never cut or joined.

Whatever is not certain is kept with its reason (``Unit.problems``) and is never offered for
approval. ``checked`` then asks of each part that the words of its page spell it exactly, in
order, allowing line-break hyphens and verified footnote calls. It counts occurrences in reading
order and records whether a sentence needs a call omitted, for the stricter bridge check.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
import xml.etree.ElementTree as ET  # poppler's output on hash-checked bytes, as analyst_api reads it
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal, Protocol

import section_reader

MONTHS = (
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
)
# words before a full stop that may abbreviate (the stop then ends nothing certain)
ABBREVIATIONS = frozenset(
    {
        "abs",
        "art",
        "bst",
        "bzw",
        "ca",
        "dr",
        "evtl",
        "inkl",
        "lit",
        "mio",
        "mrd",
        "nr",
        "pos",
        "prof",
        "resp",
        "st",
        "usw",
        "vgl",
        "z.b",
        "ziff",
    }
)
_INDENT_SLACK = 2.0  # points: one line's x against another's
_NS = "{http://www.w3.org/1999/xhtml}"


@dataclass(frozen=True)
class Segment:
    """One part of a unit: a span of one passage's text."""

    document_sha256: str
    edition: str
    section: str
    page: int
    passage_id: str
    start: int
    end: int
    text: str
    occurrence: int | None = None  # set by ``checked``: equal words before it on its page

    @property
    def sha256(self) -> str:
        """SHA-256 of the segment's UTF-8 text."""
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Unit:
    """A heading, a sentence or a list with its items, as one or more segments in reading order."""

    kind: Literal["heading", "sentence", "list"]
    section: str
    segments: tuple[Segment, ...]
    problems: tuple[str, ...] = ()
    needs_marker_skip: bool = False

    @property
    def can_bridge(self) -> bool:
        """A neighbouring or same-section sentence must also pass the original strict check."""
        return not self.problems and not self.needs_marker_skip

    @property
    def text(self) -> str:
        """The unit's segments, joined in reading order with one space."""
        return " ".join(s.text for s in self.segments)

    @property
    def unit_id(self) -> str:
        """The first segment's passage and start: stable for one index revision."""
        first = self.segments[0]
        return f"{first.passage_id}@{first.start}"


class Layout(Protocol):
    """Where a text begins on its page of the checked PDF."""

    def start(self, document_sha256: str, page: int, text: str) -> tuple[bool, float] | None:
        """(the text begins a line, the x of that line's first word), or None when its first
        words are not found exactly once on the page."""


# --------------------------------------------------------------------------- #
# Pieces: one passage's text split at its certain ends
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class _Piece:
    start: int
    end: int
    end_kind: Literal["stop", "colon", "open"]
    bullet: bool
    problems: tuple[str, ...]


def _number(pid: str) -> tuple[int, int]:
    """A main passage's place in its section's reading order: page, then its number."""
    parts = pid.split("/")
    return int(parts[1][1:]), int(parts[-1])


def _footnote(pid: str) -> bool:
    return pid.rsplit("/", 1)[-1].startswith("fn")


def _word_before(text: str, i: int) -> str:
    j = i
    while j > 0 and not text[j - 1].isspace():
        j -= 1
    return text[j:i]


def _pieces(text: str, start: int) -> list[_Piece]:
    """The text from ``start`` cut at its certain ends."""
    pieces: list[_Piece] = []
    depth = 0
    begin = start
    while begin < len(text) and text[begin].isspace():
        begin += 1
    problems: list[str] = []
    i = begin
    while i < len(text):
        ch = text[i]
        if ch == "«":
            depth += 1
        elif ch == "»":
            depth = max(0, depth - 1)
        elif ch in ".?!:" and depth == 0:
            after = i + 1
            if after < len(text) and not text[after].isspace():
                i += 1
                continue
            k = after
            while k < len(text) and text[k].isspace():
                k += 1
            nxt = text[k] if k < len(text) else ""
            if ch == ":":
                if nxt in ("•", ""):  # a list follows, here or in the next passage
                    pieces.append(_Piece(begin, after, "colon", text[begin] == "•", tuple(problems)))
                    begin, problems = k, []
                    i = k
                    continue
                i += 1
                continue
            if nxt and not (nxt.isupper() or nxt == "•" or nxt == "«"):
                i += 1
                continue
            word = _word_before(text, i).lstrip("«(")
            nxt_word = text[k:].split(" ", 1)[0].rstrip(",.;:")
            if word.isdigit() and len(word) <= 2:
                if nxt_word in MONTHS:
                    i += 1
                    continue  # "1. Juli": a date
                problems.append(f"Ende nach «{word}.» nicht sicher (Zahl vor Grossbuchstaben)")
            elif word.casefold().rstrip(".") in ABBREVIATIONS:
                problems.append(f"Ende nach «{word}.» nicht sicher (Abkürzung)")
            elif len(word) == 1 and word.isupper():
                problems.append(f"Ende nach «{word}.» nicht sicher (einzelner Buchstabe)")
            pieces.append(_Piece(begin, after, "stop", text[begin] == "•", tuple(problems)))
            begin, problems = k, []
            i = k
            continue
        i += 1
    if begin < len(text):
        pieces.append(_Piece(begin, len(text.rstrip()), "open", text[begin] == "•", tuple(problems)))
    return pieces


# --------------------------------------------------------------------------- #
# Units: the pieces of one section joined in reading order
# --------------------------------------------------------------------------- #


def units(records: Mapping[str, dict], layout: Layout) -> list[Unit]:
    """Every heading, sentence and list of the main passages of ``records``, per document and
    section in reading order."""
    sections: dict[tuple[str, str], list[dict]] = {}
    for pid, rec in records.items():
        if _footnote(pid) or not rec.get("section"):
            continue
        sections.setdefault((rec["document_sha256"], rec["section"]), []).append(rec)
    out: list[Unit] = []
    for (_, section), recs in sorted(
        sections.items(), key=lambda kv: (kv[0][0], min(_number(r["passage_id"]) for r in kv[1]))
    ):
        out += _section_units(sorted(recs, key=lambda r: _number(r["passage_id"])), section, layout)
    return out


def _flow(recs: list[dict], section: str) -> tuple[list[Unit], list[tuple[dict, _Piece]]]:
    """The section's heading and the pieces of its passages, in reading order."""
    headings: list[Unit] = []
    flow: list[tuple[dict, _Piece]] = []
    for n, rec in enumerate(recs):
        text, body = rec["text"], 0
        if n == 0 and text.startswith(f"{section} "):
            heading = f"{section} {rec.get('section_title') or ''}".rstrip()
            if rec.get("section_title") and text.startswith(heading + " "):
                headings.append(Unit("heading", section, (_segment(rec, section, 0, len(heading)),)))
                body = len(heading) + 1
            else:
                headings.append(
                    Unit(
                        "heading",
                        section,
                        (_segment(rec, section, 0, len(section)),),
                        ("Titel des Abschnitts nicht sicher vom Text getrennt",),
                    )
                )
                body = len(section) + 1
        flow += [(rec, p) for p in _pieces(text, body)]
    return headings, flow


def _section_units(recs: list[dict], section: str, layout: Layout) -> list[Unit]:
    out, flow = _flow(recs, section)
    last_on_page = {}
    for rec in recs:
        last_on_page[rec["page"]] = rec["passage_id"]
    i = 0
    while i < len(flow):
        rec, piece = flow[i]
        parts, problems = [(rec, piece)], list(piece.problems)
        i += 1
        # a sentence its page ends open goes on on the next page, in the section's next passage
        while parts[-1][1].end_kind == "open":
            here, _ = parts[-1]
            nxt = flow[i] if i < len(flow) else None
            if (
                nxt is not None
                and nxt[0] is not here
                and nxt[0]["page"] > here["page"]
                and last_on_page[here["page"]] == here["passage_id"]
            ):
                parts.append(nxt)
                problems += nxt[1].problems
                i += 1
            else:
                problems.append("Satz endet ohne Satzzeichen und geht auf keiner Folgeseite weiter")
                break
        kind: Literal["sentence", "list"] = "sentence"
        if parts[-1][1].end_kind == "colon":
            kind = "list"
            bullet_x: float | None = None
            while i < len(flow):
                r, p = flow[i]
                if not p.bullet and len(parts) == 1:
                    break  # no list after the colon
                if p.bullet:
                    if bullet_x is None:
                        at = layout.start(
                            r["document_sha256"], r["page"], r["text"][p.start + 1 :].lstrip()
                        )
                        bullet_x = at[1] if at and at[0] else None
                    parts.append(flow[i])
                    problems += p.problems
                    i += 1
                    continue
                # a sentence after an item is the item's unless the page starts a paragraph left
                # of the items' text
                at = layout.start(r["document_sha256"], r["page"], r["text"][p.start :])
                if at is None or bullet_x is None:
                    problems.append(
                        f"Ende der Aufzählung auf S. {r['page']} nicht sicher: der Satz danach ist "
                        "auf der Seite nicht eindeutig zu finden"
                    )
                    break
                if at[0] and at[1] < bullet_x - _INDENT_SLACK:
                    break
                parts.append(flow[i])
                problems += p.problems
                i += 1
            if len(parts) == 1:
                problems.append("Doppelpunkt ohne folgende Aufzählung")
        out.append(Unit(kind, section, _merged(parts, section), tuple(dict.fromkeys(problems))))
    return sorted(out, key=lambda u: (_number(u.segments[0].passage_id), u.segments[0].start))


def _segment(rec: dict, section: str, start: int, end: int) -> Segment:
    return Segment(
        document_sha256=rec["document_sha256"],
        edition=rec["edition"],
        section=section,
        page=rec["page"],
        passage_id=rec["passage_id"],
        start=start,
        end=end,
        text=rec["text"][start:end],
    )


def _merged(parts: list[tuple[dict, _Piece]], section: str) -> tuple[Segment, ...]:
    """Consecutive pieces of one passage as one segment (one span of that passage)."""
    spans: list[tuple[dict, int, int]] = []
    for rec, piece in parts:
        if spans and spans[-1][0] is rec:
            spans[-1] = (rec, spans[-1][1], piece.end)
        else:
            spans.append((rec, piece.start, piece.end))
    return tuple(_segment(rec, section, start, end) for rec, start, end in spans)


# --------------------------------------------------------------------------- #
# The page check: the page's words spell each segment exactly
# --------------------------------------------------------------------------- #


class FootnoteMark(str):
    """A page token identified by section_reader, retained at its original word index."""


class RaisedSuffix(str):
    """The raised Latin suffix of a letter reference ("b" + "quater"), retained at its word index."""


# the suffixes a letter reference of a Swiss act carries, and how the page sets one: right behind its one
# letter, smaller and higher than it. The passages hold both as one word ("bquater")
RAISED_SUFFIXES = frozenset({"bis", "ter", "quater", "quinquies"})
_RAISED_GAP, _RAISED_HEIGHT = 1.0, 0.8  # points between the two boxes; the suffix's height against the letter's


def _raised(letter: section_reader.Word, word: section_reader.Word) -> bool:
    """The word is such a suffix, printed raised behind a single lower-case letter; nothing wider."""
    return (
        word[0] in RAISED_SUFFIXES
        and re.fullmatch(r"[a-z]", letter[0]) is not None
        and abs(word[1] - letter[3]) <= _RAISED_GAP
        and word[4] - word[2] <= _RAISED_HEIGHT * (letter[4] - letter[2])
        and word[4] < letter[4] - 1
    )


def marker_boxes(data: bytes) -> dict[int, set[section_reader.Word]]:
    """Locate the reader's calls without changing the layout code hashed by the passage index.

    The reader returns each call's page, number and complete line context. Recover its box
    from the same bbox words and line grouping. An ambiguous location authorises no skip.
    """
    marks = section_reader.markers(data)
    if not marks:
        return {}
    pages = section_reader._pages_of_words(data, "pdftotext")
    boxes: dict[int, set[section_reader.Word]] = {}
    for mark in marks:
        matches = []
        for line in section_reader._lines(pages[mark.page - 1]):
            for i, word in enumerate(line):
                if not word[0].isdecimal() or int(word[0]) != mark.number:
                    continue
                before = " ".join(w[0] for w in line[:i])
                after = " ".join(w[0] for w in line[i + 1 :])
                if (before, after) == (mark.before, mark.after):
                    matches.append(word)
        if len(matches) == 1 and matches[0][0] == str(mark.number):
            boxes.setdefault(mark.page, set()).add(matches[0])
    return boxes


def page_tokens(
    words: Sequence[section_reader.Word], page: int, marks: Mapping[int, set[section_reader.Word]]
) -> list[str]:
    """Match the exact PDF word box across poppler's bbox and bbox-layout reading orders."""
    calls = marks.get(page, set())
    return [
        FootnoteMark(w[0]) if w in calls else RaisedSuffix(w[0]) if i and _raised(words[i - 1], w) else w[0]
        for i, w in enumerate(words)
    ]


def marked_lines(lines: Sequence[Sequence[str]], markers: Sequence[tuple[int, str]]) -> list[list[str]]:
    """Restore the verified calls and raised suffixes recorded with a fixture page, checking each token again."""
    calls = {i: digit for i, digit in markers if digit.isdigit()}
    raised = {i: word for i, word in markers if word in RAISED_SUFFIXES}
    result = []
    offset = 0
    for line in lines:
        result.append(
            [
                FootnoteMark(w) if calls.get(offset + i) == w else RaisedSuffix(w) if raised.get(offset + i) == w else w
                for i, w in enumerate(line)
            ]
        )
        offset += len(line)
    return result


def calls_in(page_words: Sequence[str], text: str) -> list[str]:
    """The footnote calls that stand inside the text where the page spells it, in order; none where the page
    spells it nowhere or more than once."""
    words, wanted = list(page_words), text.split()
    starts = spelled(words, text)
    if len(starts) != 1:
        return []
    for end in range(starts[0] + 1, len(words) + 1):
        if _path(words[starts[0] : end], 0, wanted, 0, set()) is not None:
            return [str(w) for w in words[starts[0] : end] if isinstance(w, FootnoteMark)]
    return []


def spelled(page_words: list[str], text: str) -> list[int]:
    """The indices of the page's words from which they spell the text word by word, exactly and
    with only verified footnote calls omitted. A word ending in a hyphen may join the next word
    without it ("Emp-" + "fehlungen" is "Empfehlungen", "Neugeborenen-" + "Screening" also
    "NeugeborenenScreening") or with it ("Neugeborenen-Screening"). A single letter joins the raised
    suffix of its reference ("b" + "quater" is "bquater"), and no other raised text."""
    wanted = text.split()
    if not wanted:
        return []
    return [i for i in range(len(page_words)) if _match(page_words, i, wanted, 0)]


def _match(page: list[str], i: int, wanted: list[str], j: int) -> bool:
    return _path(page, i, wanted, j, set()) is not None


def printed(lines: Sequence[Sequence[str]], text: str, occurrence: int = 0) -> str:
    """The text as the page prints it, where the stored text lost a hyphen at a line break.

    The passages joined a word that ends a line with a hyphen to the next line's first word and
    dropped the hyphen ("Neugeborenen-" + "Screening" stored as "NeugeborenenScreening"). Where
    the page spells the text (``spelled``, its ``occurrence``-th place, else its first) and such a
    join continues with a capital letter, the hyphen is the page's own: a syllable break never
    continues a word with a capital, so it stands again ("Neugeborenen-Screening"). A join that
    continues in lower case was a syllable break and stays joined ("Empfehlungen"). Nothing else of
    the text changes: no letter, no space, no other word. Where the page does not spell the text,
    the stored text is returned as it is."""
    words = [w for line in lines for w in line]
    ends = set()
    at = -1
    for line in lines:
        at += len(line)
        if line:
            ends.add(at)
    starts = spelled(words, text)
    if not starts:
        return text
    start = starts[occurrence] if 0 <= occurrence < len(starts) else starts[0]
    path = _path(words, start, text.split(), 0, ends)
    if path is None:
        return text
    tokens = iter(path)
    return re.sub(r"\S+", lambda m: next(tokens), text)


def _path(page: list[str], i: int, wanted: list[str], j: int, ends: set[int]) -> list[str] | None:
    """One walk for page validation and display. A call never starts an occurrence."""
    out: list[str] = []
    while j < len(wanted):
        if i >= len(page):
            return None
        word = page[i]
        if isinstance(word, FootnoteMark):
            if j == 0:
                return None
            i += 1
            continue
        # The passage can have one word across the call (e.g. "2025" + ").").
        if i + 2 < len(page) and isinstance(page[i + 1], FootnoteMark):
            following = page[i + 2]
            if not isinstance(following, FootnoteMark) and word + following == wanted[j]:
                out.append(wanted[j])
                i, j = i + 3, j + 1
                continue
        if i + 1 < len(page) and isinstance(page[i + 1], RaisedSuffix) and word + page[i + 1] == wanted[j]:
            out.append(wanted[j])
            i, j = i + 2, j + 1
            continue
        if (
            word.endswith("-") and len(word) > 1 and i + 1 < len(page)
            and not isinstance(page[i + 1], FootnoteMark)
        ):
            following = page[i + 1]
            for joined, shown in (
                (word[:-1] + following, word + following if i in ends and following[:1].isupper() else wanted[j]),
                (word + following, word + following),
            ):
                if joined == wanted[j]:
                    rest = _path(page, i + 2, wanted, j + 1, ends)
                    if rest is not None:
                        return [*out, shown, *rest]
        if word != wanted[j]:
            return None
        out.append(wanted[j])
        i, j = i + 1, j + 1
    return out


def checked(cut: Iterable[Unit], pages: Mapping[tuple[str, int], list[str]]) -> list[Unit]:
    """The units with each segment's occurrence on its page, and a problem for each segment the
    page does not spell, or spells another number of times than the passages hold its words."""
    cut = list(cut)
    # Keep the digit as a plain string to replay the strict check at the same indices.
    strict_pages = {
        key: [str(w) if isinstance(w, FootnoteMark) else w for w in words]
        for key, words in pages.items()
        if any(isinstance(w, FootnoteMark) for w in words)
    }
    order: dict[tuple[str, int, tuple[str, ...]], list[tuple[int, int]]] = {}
    for u, unit in enumerate(cut):
        for s, seg in enumerate(unit.segments):
            key = (seg.document_sha256, seg.page, tuple(seg.text.split()))
            order.setdefault(key, []).append((u, s))
    out = []
    for u, unit in enumerate(cut):
        problems = list(unit.problems)
        needs_marker_skip = False
        segments = []
        for s, seg in enumerate(unit.segments):
            page = pages.get((seg.document_sha256, seg.page))
            key = (seg.document_sha256, seg.page, tuple(seg.text.split()))
            if page is None:
                problems.append(f"S. {seg.page} des geprüften PDFs nicht lesbar")
                segments.append(seg)
                continue
            found = spelled(page, seg.text)
            same = order[key]
            if not found:
                problems.append(
                    f"Seitenprüfung: die Wörter von S. {seg.page} ergeben den Text nicht genau "
                    "(ein Zeichen dazwischen, etwa ein Fussnotenzeichen, oder ein anderes Wort)"
                )
                segments.append(seg)
            elif len(found) != len(same):
                problems.append(
                    f"Seitenprüfung: S. {seg.page} zeigt den Text {len(found)}-mal, die Passagen "
                    f"{len(same)}-mal"
                )
                segments.append(seg)
            else:
                segments.append(replace(seg, occurrence=same.index((u, s))))
                strict = strict_pages.get((seg.document_sha256, seg.page))
                if strict is not None and spelled(strict, seg.text) != found:
                    needs_marker_skip = True
        out.append(
            replace(
                unit,
                segments=tuple(segments),
                problems=tuple(dict.fromkeys(problems)),
                needs_marker_skip=needs_marker_skip,
            )
        )
    return out


# --------------------------------------------------------------------------- #
# The checked PDF's pages, as poppler reads them from the verified bytes
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class _Line:
    x0: float
    words: tuple[str, ...]


class PdfLayout:
    """The words and lines of a checked PDF's pages (pdftotext -bbox-layout on the verified
    bytes), by document SHA-256."""

    def __init__(self, documents: Mapping[str, bytes]) -> None:
        self._documents = dict(documents)
        self._marks: dict[str, dict[int, set[section_reader.Word]]] = {}
        self._lines: dict[tuple[str, int], list[_Line]] = {}

    def lines(self, document_sha256: str, page: int) -> list[_Line]:
        """The page's lines in poppler's reading order, each with its left edge."""
        key = (document_sha256, page)
        if key not in self._lines:
            data = self._documents[document_sha256]
            result = subprocess.run(
                ["pdftotext", "-f", str(page), "-l", str(page), "-bbox-layout", "-", "-"],
                input=data,
                capture_output=True,
                check=False,
                timeout=60,
            )
            if result.returncode != 0:
                raise RuntimeError(f"pdftotext could not read page {page}")
            root = ET.fromstring(result.stdout)
            if document_sha256 not in self._marks:
                self._marks[document_sha256] = marker_boxes(data)
            lines = []
            for line in root.iter(f"{_NS}line"):
                words = [
                    (w.text or "", float(w.get("xMin")), float(w.get("yMin")), float(w.get("xMax")), float(w.get("yMax")))
                    for w in line.iter(f"{_NS}word")
                ]
                tokens = page_tokens(words, page, self._marks[document_sha256])
                lines.append(_Line(float(line.get("xMin")), tuple(tokens)))
            self._lines[key] = lines  # in poppler's reading order
        return self._lines[key]

    def words(self, document_sha256: str, page: int) -> list[str]:
        """The page's words in reading order."""
        return [w for line in self.lines(document_sha256, page) for w in line.words]

    def start(self, document_sha256: str, page: int, text: str) -> tuple[bool, float] | None:
        """Whether the text begins a line, and that line's left edge; None unless it starts once."""
        lines = self.lines(document_sha256, page)
        first = text.split()[:4]
        if not first:
            return None
        flat = [(word, n, w) for n, line in enumerate(lines) for w, word in enumerate(line.words)]
        # Paragraph boundaries use the original layout, independent of page verification.
        words = [str(word) for word, _, _ in flat]
        hits = [i for i in range(len(words)) if _match(words, i, first, 0)]
        if len(hits) != 1:
            return None
        _, n, w = flat[hits[0]]
        return w == 0, lines[n].x0
