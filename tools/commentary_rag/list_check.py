"""Do the two official files of one edition say the same of a position, what is proven of a number between the two editions, and
what changed in the list outside its positions?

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

``status`` says of any position number what the four files of the two editions prove, by a stricter rule: «unverändert» needs every
filled cell of the row and every word of the whole printed entry to be the same, not only what the rule above counts. «Keine
Position» needs a number that is a row and an entry of no file and that both editions print at the same places, all of one kind:
the printed tax points of an entry, or a text column of the workbook. A file that is not there or cannot be read proves nothing.

``general_change`` is the one statement that changed between January and July 2026 and belongs to no position. It is given only
while the PDFs of both editions and the commentary print the quoted sentences at the named pages, under the named headings.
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
from change_brief import bag_code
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


# --------------------------------------------------------------------------- #
# The entry of a position in the PDF, read by its labels
# --------------------------------------------------------------------------- #

_HEAD = ("Pos.", "Nr.", "TP", "Bezeichnung", "FB", "AG")
_END = ("Zugelassene", "Laboratorien")
# the labels below the head in the order printed; two on one line stand over two columns
_LABELS = (
    ("Analysentechnik",),
    ("Probenmaterial", "Resultat"),
    ("Anwendungen pro Primärprobe", "Kumulierbarkeit"),
    ("Limitationen",),
    ("Bemerkungen",),
)
_CENTRED = 12.0  # points a centred cell may begin left of its label (TP, FB)
_EDGE = 3.0  # points a left-aligned cell may begin left of its label
_ONE_LINE = 4.0  # points between the middles of the words of one line; the lines stand 12 apart
_POSITION = re.compile(r"\d{4}\.\d{2}")
_NS = "{http://www.w3.org/1999/xhtml}"


class Unread(Exception):
    """An entry that is not printed as every other one: nothing is claimed of it."""


@dataclass(frozen=True)
class Printed:
    """One word of a column: where it stands on its page, and its span in the column's text."""

    word: Word
    page: int
    span: Span


@dataclass(frozen=True)
class Column:
    """What the entry prints under one label: the text line by line, its words, and the label itself with its page."""

    text: str
    words: tuple[Printed, ...]
    page: int
    label: tuple[Word, ...]

    def at(self, place: int) -> Printed | None:
        """The word that covers this place of the text."""
        return next((w for w in self.words if w.span[0] <= place < w.span[1]), None)


@dataclass(frozen=True)
class Entry:
    """One position of chapter 6 as the PDF prints it, whole also where it runs over a page break: its nine labelled columns, its
    number with the page it stands on, and every word up to the next entry, also those under no label of the nine."""

    position: str
    columns: Mapping[str, Column]
    number: tuple[int, Word]
    words: tuple[str, ...]


def page_words(data: bytes) -> list[list[Word]]:
    """The words of every page of the checked PDF bytes with their boxes, as poppler reads them."""
    result = subprocess.run(["pdftotext", "-bbox", "-", "-"], input=data, capture_output=True, check=False, timeout=180)
    if result.returncode != 0:
        raise RuntimeError("pdftotext could not read the list")
    return [
        [
            (w.text or "", float(w.get("xMin")), float(w.get("yMin")), float(w.get("xMax")), float(w.get("yMax")))
            for w in page.iter(f"{_NS}word")
        ]
        for page in ET.fromstring(result.stdout).iter(f"{_NS}page")
    ]


Line = tuple[int, list[Word]]  # its page and its words from left to right


def _lines(words: Sequence[Word], page: int) -> list[Line]:
    out: list[tuple[float, list[Word]]] = []
    for w in sorted(words, key=lambda w: w[2] + w[4]):
        middle = (w[2] + w[4]) / 2
        if out and middle - out[-1][0] <= _ONE_LINE:
            out[-1][1].append(w)
        else:
            out.append((middle, [w]))
    return [(page, sorted(line, key=lambda w: w[1])) for _, line in out]


def _says(line: Line, *words: str) -> bool:
    return [w[0] for w in line[1]] == list(words)


def entries(pages: Sequence[Sequence[Word]]) -> dict[str, Entry | None]:
    """Every entry by its position; None for one that is not read whole, or stands more than once."""
    lines = [line for n, words in enumerate(pages, start=1) for line in _lines(words, n)]
    heads = [i for i, line in enumerate(lines) if _says(line, *_HEAD)]
    out: dict[str, Entry | None] = {}
    for start, end in zip(heads, [*heads[1:], len(lines)], strict=False):  # without a head there is no entry
        number = _number(lines[start], lines[start + 1 : end])
        if number is None:
            continue  # its position is found in no entry, so it is not compared
        position = number[1][0]
        try:
            entry = _entry(number, lines[start:end])
        except Unread:
            entry = None
        out[position] = None if position in out else entry
    return out


def _left(line: Line, edge: float) -> list[Word]:
    return [w for w in line[1] if w[1] < edge]


def _between(line: Line, start: float, end: float) -> list[Word]:
    held = [w for w in line[1] if start <= w[1] < end]
    if any(w[3] > end + _CENTRED for w in held):
        raise Unread("a word stands across two columns")
    return held


def _number(head: Line, below: Sequence[Line]) -> tuple[int, Word] | None:
    """The one position number under «Pos. Nr.», before the first label, with its page."""
    edge = head[1][2][1] - _CENTRED
    found = []
    for line in below:
        if _says(line, _LABELS[0][0]):
            break
        found += [(line[0], w) for w in _left(line, edge)]
    return found[0] if len(found) == 1 and _POSITION.fullmatch(found[0][1][0]) else None


def _entry(number: tuple[int, Word], lines: Sequence[Line]) -> Entry:
    """The entry from its head to «Zugelassene Laboratorien», cut at its labels, and all of its words."""
    whole = tuple(w[0] for _, line in lines for w in line)
    ends = [i for i, line in enumerate(lines) if _says(line, *_END)]
    if not ends:
        raise Unread("the entry has no end")
    lines = lines[: ends[0]]
    at = [0]
    for labels in _LABELS:
        found = [i for i, line in enumerate(lines) if _says(line, *" ".join(labels).split())]
        if len(found) != 1 or found[0] <= at[-1]:
            raise Unread("a label is missing, stands twice or stands out of its order")
        at.append(found[0])
    first, head = lines[0]
    tariff, name, field = head[2][1] - _CENTRED, head[3][1] - _EDGE, head[4][1] - _CENTRED
    columns = {
        TARIFF: _column(head[2:3], first, [(p, _between((p, ws), tariff, name)) for p, ws in lines[1 : at[1]]]),
        NAME: _column(head[3:4], first, [(p, _between((p, ws), name, field)) for p, ws in lines[1 : at[1]]]),
    }
    if any(not w[0].isalpha() or not w[0].isupper() for _, ws in lines[1 : at[1]] for w in ws if w[1] >= field):
        raise Unread("something else than a field stands under «FB» or «AG»")
    for labels, start, end in zip(_LABELS, at[1:], [*at[2:], len(lines)], strict=True):
        page, printed = lines[start]
        body = lines[start + 1 : end]
        if len(labels) == 1:
            columns[labels[0]] = _column(printed, page, body)
            continue
        second = len(labels[0].split())
        edge = printed[second][1] - _EDGE  # where the second label begins
        columns[labels[0]] = _column(printed[:second], page, [(p, _between((p, ws), 0.0, edge)) for p, ws in body])
        columns[labels[1]] = _column(printed[second:], page, [(p, [w for w in ws if w[1] >= edge]) for p, ws in body])
    return Entry(number[1][0], columns, number, whole)


def _column(label: Sequence[Word], page: int, lines: Sequence[Line]) -> Column:
    text, words = "", []
    for number, line in lines:
        for i, w in enumerate(line):
            text += (" " if i else "\n") if text else ""
            words.append(Printed(w, number, (len(text), len(text) + len(w[0]))))
            text += w[0]
    return Column(text, tuple(words), page, tuple(label))


@dataclass(frozen=True)
class PrintedList:
    """What is read of one PDF of the list: the words of its pages and its entries."""

    pages: Sequence[Sequence[Word]]
    entries: Mapping[str, Entry | None]


def read(data: bytes) -> PrintedList:
    """The checked bytes of a PDF of the list, read once."""
    pages = page_words(data)
    return PrintedList(pages, entries(pages))


# --------------------------------------------------------------------------- #
# The position: its row against its entry
# --------------------------------------------------------------------------- #

Row = Mapping[str, tuple[str, str | None]]  # per column of the workbook the cell and its stored text (analyst_api._sheet_rows)


def _tariff(stored: str | None) -> Decimal | None:
    """The tax points as the ingestion mapper converts the number of the cell, or as the page prints them."""
    try:
        return _to_decimal(float(stored)) if stored else None
    except ValueError:
        return None


def compared(entry: Entry | None, row: Row | None) -> list[tuple[str, str, Difference]] | None:
    """The columns of which the two files do not say the same, each with the workbook's text and where the two differ; None
    where the position cannot be compared whole: the entry not read, the row or a column missing, tax points that are no number."""
    if entry is None or row is None or any(c not in row or c not in entry.columns for c in (TARIFF, *COLUMNS)):
        return None
    book, print_ = _tariff(row[TARIFF][1]), _to_decimal(entry.columns[TARIFF].text)
    if book is None or print_ is None:
        return None
    out = []
    if book != print_:
        text = _decimal_text(book) or ""
        out.append((TARIFF, text, Difference(([(0, len(text))], [(0, len(entry.columns[TARIFF].text))]), ([(0, 1)], [(0, 1)]))))
    for column in COLUMNS:
        text = row[column][1] or ""  # a cell the file does not hold is as empty as one it holds without a text
        found = differing(text, entry.columns[column].text)
        if found:
            out.append((column, text, found))
    return out


# --------------------------------------------------------------------------- #
# What the page is given: each text verbatim, its places that differ, and where each opens
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class File:
    """A served document of the BAG, with its address there."""

    kind: str
    edition: str
    sha256: str
    url: str | None


_MOST_MARKED = 1200  # characters one marked place may name (analyst_api._MAX_FIND_CHARS)
_SAME_WORDS = 100  # occurrences of equal words on one page that a place can be told from


def _on_page(file: File, page: int, find: str, occurrence: int | None) -> ea.SourceRef:
    return ea.SourceRef(
        kind=file.kind, label=ea.SOURCE_LABELS[file.kind], edition=file.edition, document_sha256=file.sha256, mode="text",
        page=page, find=[find] if find else [], occurrence=occurrence, bag_url=f"{file.url}#page={page}" if file.url else None,
    )


def _in_cells(file: File, position: str, *cells: str) -> ea.SourceRef:
    return ea.SourceRef(
        kind=file.kind, label=ea.SOURCE_LABELS[file.kind], edition=file.edition, document_sha256=file.sha256, mode="cells",
        position=position, cells=list(cells), bag_url=file.url,
    )


def marked(page: Sequence[Word], wanted: Sequence[Word], mark: Mark) -> tuple[str, int] | None:
    """The words to look for on the page and which of their occurrences to mark, so that the viewer's own marking
    (analyst_api.mark_text) marks the wanted words and nothing else; None where it cannot. A sign that stands alone is
    marked with the words beside it; where it is all that is wanted, it is marked itself."""
    find = " ".join(w[0] for w in wanted)
    boxes = {w[1:] for w in wanted}
    spelled = {w[1:] for w in wanted if re.search(r"\w", w[0])} or boxes
    if not boxes or len(find) > _MOST_MARKED:
        return None
    for occurrence in range(_SAME_WORDS):
        found, at = mark(list(page), find, occurrence)
        if not at:
            return None
        if found and spelled <= set(at) <= boxes:
            return find, occurrence
    return None


def _drawn(shown: Place, source: ea.SourceRef) -> dict:
    return {
        "source": source.model_dump(mode="json"),
        "cut_before": shown.cut_before,
        "windows": [_plain(window) for window in shown.windows],
        "cut_after": shown.cut_after,
    }


def _plain(held: Sequence[Part]) -> list[dict]:
    return [{"text": p.text, "differs": p.differs} for p in held]


def _pdf_places(printed: PrintedList, column: Column, found: Difference, file: File, mark: Mark) -> list[dict]:
    """The places of the PDF. One per page they stand on, since an entry can run over a page break, and one per window where
    the viewer could not mark all windows of a page at once: each place opens with exactly its own words marked."""
    words, held = found.words[1], _words(column.text)

    def stands(run: Span) -> int:
        """Where the run stands in the text; one that holds no word stands at the word before it."""
        first, last = run
        return held[first if first < last else max(first - 1, 0)][1] if held else 0

    def source(shown: Place, page: int, wanted: Sequence[Sequence[Word]]) -> ea.SourceRef | None:
        hit = next((m for one in wanted if (m := marked(printed.pages[page - 1], one, mark))), None)
        return _on_page(file, page, *hit) if hit else None

    def on(page: int, spans: Sequence[Span]) -> list[Word]:
        return [w.word for w in column.words if w.page == page and any(s < w.span[1] and w.span[0] < e for s, e in spans)]

    by_page: dict[int, list[Span]] = {}
    for run in found.places[1]:
        at = column.at(stands(run))
        by_page.setdefault(at.page if at else column.page, []).append(run)
    out = []
    for page, runs in by_page.items():
        whole = place(column.text, words, runs)
        ref = source(whole, page, [on(page, whole.spans)])
        if ref:
            out.append(_drawn(whole, ref))
            continue
        for start, end in whole.spans or [(0, 0)]:
            shown = place(column.text, words, [r for r in runs if start <= stands(r) < end or not whole.spans])
            # its window, else the words that differ, else the label over a column that prints nothing
            wanted = [on(page, shown.spans), on(page, [w for w in words if start <= w[0] < end]), [] if held else column.label]
            out.append(_drawn(shown, source(shown, page, wanted) or _on_page(file, page, "", None)))
    return out


def check(position: str, printed: PrintedList | None, row: Row | None, files: tuple[File, File] | None, mark: Mark) -> dict:
    """One position of the edition's workbook and PDF (``files``): whether it was compared, and every column of which the two
    do not say the same. Without one of the files, its row or its entry nothing is claimed but that."""
    found = compared(printed.entries.get(position), row) if printed and files else None
    if found is None:
        return {"position": position, "state": NOT_COMPARED, "columns": []}
    workbook, pdf = files
    columns = []
    for name, text, difference in found:
        column, (words, _) = printed.entries[position].columns[name], difference.words
        columns.append({
            "column": name,
            "workbook": {
                "text": text,
                "whole": _plain(parts(text, words)),
                "places": [_drawn(place(text, words, difference.places[0]), _in_cells(workbook, position, row[name][0]))],
            },
            "pdf": {
                "text": column.text,
                "pages": sorted({w.page for w in column.words}) or [column.page],  # the whole text can run over a page break
                "whole": _plain(parts(column.text, difference.words[1])),
                "places": _pdf_places(printed, column, difference, pdf, mark),
            },
        })
    return {"position": position, "state": COMPARED, "columns": columns}


# --------------------------------------------------------------------------- #
# The status of a number: what the four files of the two editions prove of it
# --------------------------------------------------------------------------- #

UNCHANGED, PDF_ALONE, ABSENT = "unverändert", "nur im PDF geändert", "nicht in der Liste"
UNREADABLE = "nicht prüfbar"  # one of the four files is not there or cannot be read
NO_POSITION = "keine Position"  # all four were read, and what prints the number is no position, in both editions alike (_no_position)
OPEN = "offen"  # all four were read, and none of the other states is proven
#: what the stored comparison holds of a position; it calls «unchanged» one whose text alone changed, so every other word is a change
STORED = {"added": "neu", "removed": "gestrichen"}
CHANGED = "geändert"
LAST_CHANGE = "letzte Änderung (Datum)"  # the workbook dates a correction of the PDF as well: at 6299.50 nothing else of the row moved


@dataclass(frozen=True)
class Edition:
    """The two files of one edition, read whole: every row of the workbook by its position, and the printed list."""

    files: tuple[File, File]
    rows: Mapping[str, Row]
    printed: PrintedList

    def cells(self, number: str) -> Iterator[tuple[str, str, str]]:
        """Every cell of the workbook that holds the number: the position of its row, its column, and the cell. A row kept under two
        spellings of its position (6225.60 and 6225.6) is one row."""
        whole = _whole(number)
        for code, row in self.rows.items():
            for column, (cell, text) in row.items():
                if whole.search(text or "") and (code == bag_code(code) or self.rows.get(bag_code(code)) != row):
                    yield code, column, cell

    def words(self, number: str) -> Iterator[tuple[int, Word]]:
        """Every word of the PDF that holds the number, with its page."""
        whole = _whole(number)
        return ((n, w) for n, page in enumerate(self.printed.pages, start=1) for w in page if whole.search(w[0]))

    def names(self, position: str) -> bool:
        """One of the two files holds the number anywhere, be it in the text of another position."""
        return position in self.rows or any(True for _ in self.cells(position)) or any(True for _ in self.words(position))

    def lists(self, position: str) -> bool:
        """One of the two files holds the number as a position: a row, or an entry, also one that is not read whole."""
        return position in self.rows or position in self.printed.entries or any(bag_code(code) == position for code in self.rows)


def _whole(number: str) -> re.Pattern[str]:
    """The number where it stands whole. A cell can store a number with a rounding remainder (1024.0999999999999 for 1024.10): its
    first digits are not another number."""
    return re.compile(rf"(?<![0-9]){re.escape(number)}(?![0-9])")


def _filled(row: Row) -> dict[str, str]:
    return {column: text for column, (_, text) in row.items() if text}


def _prints(entry: Entry) -> tuple:
    """Every word of the entry in its order, and which of them stand under which label: whitespace and line breaks do not count."""
    return entry.words, {name: column.text.split() for name, column in entry.columns.items()}


def _state(position: str, editions: tuple[Edition | None, Edition | None]) -> str:
    if None in editions:
        return UNREADABLE
    if not any(e.names(position) for e in editions):
        return ABSENT
    rows, entries_ = [e.rows.get(position) for e in editions], [e.printed.entries.get(position) for e in editions]
    if None in rows or None in entries_:
        return OPEN
    before, after = (_filled(row) for row in rows)
    moved = {column for column in before.keys() | after.keys() if before.get(column) != after.get(column)}
    if _prints(entries_[0]) != _prints(entries_[1]):
        return PDF_ALONE if moved <= {LAST_CHANGE} else OPEN
    if moved:
        return OPEN
    tariffs = {_tariff(row[TARIFF][1]) for row in rows} | {_to_decimal(e.columns[TARIFF].text) for e in entries_}
    return UNCHANGED if len(tariffs) == 1 and None not in tariffs else OPEN


def _places(position: str, editions: Sequence[Edition | None], mark: Mark) -> list[ea.SourceRef]:
    """The row and the entry of the position in each edition that holds both: the cells of its tax points and its name, and its
    number on the page."""
    out = []
    for edition in editions:
        row, entry = (edition.rows.get(position), edition.printed.entries.get(position)) if edition else (None, None)
        hit = marked(edition.printed.pages[entry.number[0] - 1], [entry.number[1]], mark) if row and entry else None
        if hit:
            book, pdf = edition.files
            out += [_in_cells(book, position, row[TARIFF][0], row[NAME][0]), _on_page(pdf, entry.number[0], *hit)]
    return out


MOST_POSITIONS = 2  # the confirmed sentences name one position or two

Standing = tuple[str, str, ea.SourceRef]  # a place that prints a number: at which position, in which column, and its link


def _tax_points(number: str, edition: Edition, mark: Mark) -> list[Standing] | None:
    """The entries whose printed tax points are the number, or None where the PDF prints it anywhere else as well."""
    at = {
        (w.page, w.word): entry.position
        for entry in edition.printed.entries.values() if entry and entry.columns[TARIFF].text == number
        for w in entry.columns[TARIFF].words
    }
    out = []
    for page, word in edition.words(number):
        hit = marked(edition.printed.pages[page - 1], [word], mark) if (page, word) in at else None
        if hit is None:
            return None
        out.append((at[page, word], TARIFF, _on_page(edition.files[1], page, *hit)))
    return out


def _in_texts(number: str, edition: Edition) -> list[Standing] | None:
    """The text columns of the workbook that hold the number, or None where another column holds it as well."""
    held = list(edition.cells(number))
    if any(column not in COLUMNS or code != bag_code(code) for code, column, _ in held):
        return None
    return [(code, column, _in_cells(edition.files[0], code, cell)) for code, column, cell in held]


def _no_position(number: str, editions: tuple[Edition, Edition], mark: Mark) -> tuple[dict, list[ea.SourceRef]] | None:
    """Of a number that is a position in none of the four files, where both editions print it: at which positions and in which
    column, with a link per place, the earlier edition first. One kind of place alone: the printed tax points of the PDF, or one
    text column of the workbook. None for everything else, and where a place cannot be opened."""
    if any(e.lists(number) for e in editions):
        return None
    found = []
    for edition in editions:
        points, texts = _tax_points(number, edition, mark), _in_texts(number, edition)
        if points is None or texts is None or bool(points) == bool(texts):
            return None
        found.append(sorted(points or texts, key=lambda place: place[0]))
    before, after = ([(position, column) for position, column, _ in places] for places in found)
    positions, columns = [p for p, _ in before], {c for _, c in before}
    if before != after or len(columns) != 1 or len(positions) > MOST_POSITIONS:
        return None
    return {"positions": positions, "column": columns.pop()}, [source for places in found for _, _, source in places]


def status(position: str, stored: str | None, editions: tuple[Edition | None, Edition | None], mark: Mark) -> dict:
    """What is proven of the number between the earlier and the later edition. ``stored`` is what the stored comparison holds of
    it: then that is its status, and its answer speaks. Otherwise the four files decide, and what they do not prove is «offen»
    or «nicht prüfbar». With it the name and the tax points as the later workbook has them, and its places, four where both
    editions hold it. ``stands_at`` says of a number that is no position where both editions print it, and is null otherwise."""
    later = editions[1]
    row = later.rows.get(position) if later else None
    state = STORED.get(stored, CHANGED) if stored else _state(position, editions)
    sources = _places(position, editions, mark) if stored or state in (UNCHANGED, PDF_ALONE) else []
    if state in (UNCHANGED, PDF_ALONE) and len(sources) < 4:
        state, sources = OPEN, []  # what is called unchanged opens with its mark in all four files
    stands_at = None
    if state == OPEN and (found := _no_position(position, editions, mark)):
        state, (stands_at, sources) = NO_POSITION, found
    return {
        "position": position,
        "state": state,
        "designation": " ".join((row[NAME][1] or "").split()) if row else None,
        "tax_points": _decimal_text(_tariff(row[TARIFF][1])) if row else None,
        "sources": [s.model_dump(mode="json") for s in sources],
        "stands_at": stands_at,
    }


# --------------------------------------------------------------------------- #
# The one general change of July 2026
# --------------------------------------------------------------------------- #

_REFERENCE = "Einzig für das ärztliche Praxislaboratorium kann für gewisse, in der Analysenliste bezeichnete Analysen, ein Tarif nach {} festgesetzt werden (Art. 52 Abs. 3 KVG)."
_CHAPTER = "1. Einleitende Bemerkungen"
#: what stands where: the document, its edition, its page, the heading the page has to print above the sentence, the sentence, and
#: one it may not print
GENERAL = (
    ("full_list_pdf", "2026-01-01", 4, _CHAPTER, _REFERENCE.format("den Artikeln 46 und 48 KVG"), _REFERENCE.format("Artikel 46 KVG")),
    ("full_list_pdf", "2026-07-01", 4, _CHAPTER, _REFERENCE.format("Artikel 46 KVG"), _REFERENCE.format("den Artikeln 46 und 48 KVG")),
    (
        "commentary_pdf", "2026-07-01", 8, "4.2 Artikel 28 Absatz 3 KLV",
        "In diesem Rahmen wurde Artikel 48 KVG aufgehoben. Der entsprechende Verweis in Artikel 28 Absatz 3 KLV und in der AL muss demzufolge angepasst werden.",
        None,
    ),
)


def general_change(files: ea.Originals, start: str, end: str, changed: int) -> dict | None:
    """The reference that changed in chapter 1 of the list and belongs to no position, with its three places, or None: each
    page has to print the heading the console names, once and above its sentence, that sentence once, and the other edition's
    not at all. The route checks the three files against their SHA-256 on every request; what was read of those bytes is kept."""
    if (start, end) != (GENERAL[0][1], GENERAL[1][1]):
        return None
    places = []
    for kind, edition, page, heading, sentence, other in GENERAL:
        served = files.document(kind, edition)
        words = files.words(served[0], page) if served else None
        above, at = (evidence_cut.spelled(words or [], text) for text in (heading, sentence))
        if len(above) != 1 or len(at) != 1 or above[0] > at[0] or (other and evidence_cut.spelled(words, other)):
            return None
        places.append({"text": sentence, "source": _on_page(File(kind, edition, *served), page, sentence, 0).model_dump(mode="json")})
    before, after, commentary = places
    return {"changed": changed, "before": before, "after": after, "commentary": commentary}
