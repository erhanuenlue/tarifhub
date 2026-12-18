"""Change Brief: one readable brief for selected AL positions between two editions (ADR-029).

A tariff catalogue user names positions, in the BAG's notation (``4700.00``) or as the frozen
records store them (``4700``), and two editions of the manifest. Without any model call the brief
reports, per position: the values the deterministic edition comparison (ADR-023, ADR-024) finds
in the frozen records of ``TARIFHUB_DB_URL``, read only; the position's sheet in the official
amendment and in both full-list PDFs, its tax points compared with the frozen values; the headings
and sentences of the BAG commentaries of the later edition(s) that name the position by number or
by its German designation, verbatim and checked to stand on their page of the hash-verified PDF;
the dates by role; what stays unresolved. Once per brief: the sources by role, a fresh offline
ranking of the question built from the selection (as ``run_question.py prepare`` ranks it under
its default) and an earlier one-question run of exactly that question, shown as recorded.

It writes nothing to the repository, the database or the books (Python's bytecode caches
included), calls no generative model or provider and builds no model client; the e5 model ranks
locally. It reads the database named by ``TARIFHUB_DB_URL`` (a SQLite file in the documented
use; a Postgres URL connects to that server) and needs the cached e5 model, whose loader uses the
temporary folder.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import itertools
import json
import re
import shutil
import sys
import unicodedata
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True  # imports below leave no __pycache__ in the repository

import change_evidence  # noqa: E402 - after the bytecode switch
import corpus  # noqa: E402 - after the bytecode switch
import holdout  # noqa: E402 - after the bytecode switch
import product_index  # noqa: E402 - after the bytecode switch
import run_question  # noqa: E402 - after the bytecode switch
from tarifhub_ingest.cli import _missing_table_error  # noqa: E402 - after the bytecode switch
from tarifhub_ingest.config import get_settings  # noqa: E402 - after the bytecode switch
from tarifhub_ingest.ingestion import manifest as manifest_io  # noqa: E402 - after the bytecode switch
from tarifhub_ingest.ingestion.edition_comparison import (  # noqa: E402 - after the bytecode switch
    EditionComparison,
    EditionComparisonError,
    _decimal_text,
    compare_editions,
)
from tarifhub_ingest.models.tariff_model import TariffRecord  # noqa: E402 - after the bytecode switch
from tarifhub_ingest.storage.db import Database  # noqa: E402 - after the bytecode switch
from tarifhub_ingest.storage.tariff_repository import TariffRepository  # noqa: E402 - after the bytecode switch

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXIT_OK, EXIT_INPUT, EXIT_REFUSED = 0, 2, 3

_NOTATION = re.compile(r"(\d{4})(?:\.(\d{1,2}))?")
_MIN_DESIGNATION = 6  # shorter designations are too generic to match as words
_LONG_SENTENCE = 600  # longer sentences are cut to a window around the match
_FOOTNOTE = "footnote"  # product_passages.cut: a footnote's own passage
_EXCERPT = re.compile(r"\[…\]|…")  # the marks of a window of a long sentence (_window)
_CLOSED = (".", "?", "!", "»", ")", '"', "“", "”", "’", "'")  # a sentence that ends here
_WINDOW = 240
_MONTHS = (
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
_DAY = r"(\d{1,2})\. (" + "|".join(_MONTHS) + r") (\d{4})"
# "Kommentar ... vom 9. Juni 2026 per 1. Juli 2026 (AS 2026 336 vom 24. Juni 2026)"
_TITLE_DATES = re.compile(rf"vom {_DAY} per {_DAY}(?: \(AS (\d{{4}} \d+)(?: vom {_DAY})?\))?")
_IN_FORCE = re.compile(rf"\b(?:tritt|treten)\b.*?\b(?:per|am|ab) {_DAY}.*?\bin Kraft\b")
_TIME_LIMIT = re.compile(rf"\b(?:Evaluation|befristet)\b|\bbis (?:am |zum )?{_DAY}")
_NUMBER = r"\d+(?:[.,]\d+)?"
_PAIR = re.compile(rf"\bvon ({_NUMBER}) (?:TP |Taxpunkten? )?auf ({_NUMBER}) (?:TP|Taxpunkte)\b")
_AMOUNT_AFTER = re.compile(r"\s*(?:TP|Taxpunkt)")  # a number followed by TP is an amount
_RANGE = re.compile(
    rf"\bvon ({_NUMBER}) (?:TP |Taxpunkten? )?auf ({_NUMBER})\b"
)  # with or without units
# a position sheet: "Pos. Nr. 4700.00 TP 21.6 ..." or, as some pages extract, "Pos. Nr. TP 4700.00 21.6"
_SHEET = re.compile(r"Pos\. ?Nr\. (?:(\d{4}\.\d{2}) TP|TP (\d{4}\.\d{2})) ")
_SHEET_MARK = "Limitationen"  # every position sheet has the field; the overview tables do not
_NUMERIC = re.compile(r"[-+−]?\d[\d.,']*")  # a signed number counts too, and is no TP
_TP_VALUE = re.compile(r"\d+(?:\.\d{1,2})?")  # 16.6, 1620.0 and 2610.00 are all printed
_ROLES = {
    "full_list_xlsx": "official_list",
    "full_list_pdf": "official_list",
    "amendment_pdf": "official_amendment",
    "commentary_pdf": "commentary",
}


class BriefInputError(ValueError):
    """The selection cannot be briefed as given (exit 2)."""


class BriefRefused(RuntimeError):
    """A source the brief needs cannot be used as it is (exit 3)."""


class BriefStale(BriefRefused):
    """A passage of the brief's cut names a document the manifest does not list for its edition
    (an earlier file): no citation could open its page (F17). Refused before the passages are
    embedded or ranked (exit 3)."""


class BriefLocked(BriefRefused):
    """The selection reaches an edition the frozen holdout locks (holdout.py): refused before any
    document is read (exit 3)."""


def stored_code(position: str) -> str:
    """The code a frozen AL record stores for a position in either notation, as the import
    writes it from a numeric cell: the BAG's four digits, a point and two digits (``4700.00``,
    ``1446.10``) or the stored form (``4700``, ``1446.1``). Trailing zeros of the decimal part are
    not part of it."""

    match = _NOTATION.fullmatch(position.strip())
    if match is None:
        raise BriefInputError(f"{position!r} is not an AL position number (NNNN or NNNN.NN)")
    decimals = (match[2] or "").rstrip("0")
    return match[1] + (f".{decimals}" if decimals else "")


def resolve(positions: list[str], known: set[str]) -> list[str]:
    """The stored code of each requested position among the codes the two editions hold: the
    one stored code written the same way as the request, else the one with the same number in
    either notation. A position named twice, or in neither edition, is refused."""

    by_number: dict[str, set[str]] = {}
    for code in known:
        try:
            by_number.setdefault(stored_code(code), set()).add(code)
        except BriefInputError:
            continue  # a stored code outside the AL notation is reachable by its exact spelling
    found, unknown = [], []
    for position in positions:
        exact = position.strip()
        candidates = {exact} if exact in known else by_number.get(stored_code(exact), set())
        if len(candidates) != 1:
            unknown.append(position)
            continue
        found.append(next(iter(candidates)))
    if unknown:
        raise BriefInputError(f"position(s) in neither edition: {', '.join(unknown)}")
    twice = sorted({p for p, c in zip(positions, found, strict=True) if found.count(c) > 1})
    if twice:
        raise BriefInputError(f"position named twice: {', '.join(twice)}")
    return found


def bag_code(code: str) -> str:
    """The BAG's printed notation of a stored code: ``4700`` to ``4700.00``, ``1446.1`` to
    ``1446.10``; a code already in that notation stays as it is."""

    whole, _, decimals = code.partition(".")
    return f"{whole}.{decimals.ljust(2, '0')}"


def page_key(text: str) -> str:
    """The form in which a quote is looked up on its page: NFC, without whitespace and soft
    hyphens. Every other character, a hyphen or a minus sign included, has to match."""

    return "".join(ch for ch in unicodedata.normalize("NFC", text) if not ch.isspace() and ch != "­")


def on_page(text: str, page: str) -> bool:
    """Whether a quote stands on a page as pdftotext gives it, line breaks ignored; a hyphen
    that ends a line inside a word may be dropped, as the text extraction does."""

    joined = re.sub(r"(?<=\w)-[ \t]*\n[ \t]*(?=\w)", "", page)
    return page_key(text) in page_key(page) or page_key(text) in page_key(joined)


@dataclass(frozen=True)
class Change:
    field: str
    from_value: str | None
    to_value: str | None


@dataclass(frozen=True)
class EditionStep:
    """A position's tax-point step into one edition of the span, from the frozen records of the
    edition before it: the edition applies the step, however its amendment prints the values."""

    edition: str
    from_value: str
    to_value: str


@dataclass(frozen=True)
class TextChangeView:
    """One published text of the full-list workbook that differs between the editions."""

    column: str
    from_cell: str
    to_cell: str
    from_text: str | None
    to_text: str | None


@dataclass(frozen=True)
class Continuation:
    """What the next page prints of a sentence that ends its page open (F08 of the review of
    352d7ce): the items of the list its colon opens ("... nicht zutreffen:" on page 6 of July 2026,
    two items on page 7), or else the rest of the sentence. Verbatim, verified on its own page."""

    passage_id: str  # the product passage that holds its start
    page: int
    page_label: str | None
    text: str
    page_verified: bool
    url: str | None
    occurrence: int = 0  # how often the text stands on its page before here (F05)


@dataclass(frozen=True)
class Evidence:
    """One verbatim commentary text (a heading, a sentence or a window of a long sentence) and
    where it stands."""

    edition: str
    passage_id: str
    page: int
    page_label: str | None
    section: str | None
    section_title: str | None
    match: str  # number or designation: how the text names the position; section: in-force
    part: str  # heading (the section's numbered title line) or sentence
    text: str
    page_verified: bool  # found on its page of the hash-verified PDF
    url: str | None
    own_section: bool  # the section's heading names the position by number
    shortened: bool = False  # a window of a long sentence, not the whole sentence
    pairs: tuple[tuple[str, str], ...] = ()  # every "von X TP auf Y TP" of the whole sentence
    matched: tuple[str, ...] = ()  # content: the words of the text edit the sentence carries
    continued: Continuation | None = None  # the sentence ends its page open and goes on here
    # how often the quote stands on its page before here, in reading order: the viewer marks that
    # occurrence of an equal text (F05 of the review of 352d7ce; 0 for a text printed once)
    occurrence: int = 0


@dataclass(frozen=True)
class Check:
    """A value a document states for the position, against the frozen values."""

    source: str  # commentary, official_amendment, list_pdf_from or list_pdf_to
    edition: str  # the edition whose document states it
    status: str  # confirmed, conflict, ambiguous, unreadable or not_checked
    stated: str
    expected: str
    page: int
    url: str | None
    text: str | None  # the commentary sentence that states it
    detail: str | None = None


@dataclass(frozen=True)
class Coverage:
    part: str
    status: str  # supported, conflict, to_check, open or not_applicable
    detail: str


@dataclass(frozen=True)
class Source:
    """One manifest document the brief draws on, with its role and the dates it states."""

    role: str  # official_list, official_amendment or commentary
    kind: str
    edition: str
    path: str
    sha256: str
    url: str | None
    title: str | None
    dates: dict[str, str]
    effective_matches_edition: bool | None = None


@dataclass
class PositionBrief:
    requested: str
    code: str
    bag_code: str
    status: str  # changed, added, removed or unchanged
    designation: str | None = None
    valid_from: str | None = None  # the later edition's effective date, if it lists the position
    changes: list[Change] = field(default_factory=list)
    # each edition's own tax-point step within the span (an edition in between included)
    tax_point_steps: list[EditionStep] = field(default_factory=list)
    text_changes: list[TextChangeView] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    commentary: list[Evidence] = field(default_factory=list)
    content: list[Evidence] = field(default_factory=list)  # carries a text change, names it not
    in_force: list[Evidence] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    coverage: list[Coverage] = field(default_factory=list)
    open_points: list[str] = field(default_factory=list)


@dataclass
class Brief:
    from_edition: dict
    to_edition: dict
    commentary_editions: list[str]
    sources: list[Source]
    positions: list[PositionBrief]
    retrieval: dict | None
    recorded_answers: list[dict]
    scope: dict


@dataclass(frozen=True)
class _Stored:
    comparison: EditionComparison
    members: dict[str, dict[date, TariffRecord]]  # code -> edition date -> member record
    steps: dict[date, EditionComparison]  # each later edition of the span -> the step into it


def _members(history: list[TariffRecord], days: set[date]) -> dict[date, TariffRecord]:
    """A position's member of each edition: its earliest stored version of that date (the
    comparison's own rule)."""

    found: dict[date, TariffRecord] = {}
    for record in history:  # lowest version first
        if record.valid_from in days and record.valid_from not in found:
            found[record.valid_from] = record
    return found


def _stored(manifest: holdout.Approved, start: date, end: date, days: set[date]) -> _Stored:
    """The deterministic comparison of the two editions and every position's member record of
    each edition date in the span, from one read-only connection. Each consecutive pair of
    editions in the span is compared too, so every edition whose values the brief uses equals
    its own verified full list. The comparison takes the brief's approved parse (``manifest``):
    the manifest is not read again, and its documents are verified by their SHA-256."""

    db = Database.from_url(get_settings().db_url)
    try:
        conn = db.connect(read_only=True)  # never creates, initialises or writes a database
    except Exception as exc:  # noqa: BLE001 - missing or unreachable: a refusal, no URL echoed
        raise BriefRefused(
            f"the database cannot be opened read-only ({type(exc).__name__})"
        ) from None
    approved = {"loaded": (manifest.manifest, manifest.root)}  # the parse the brief approved
    try:
        comparison = compare_editions(
            manifest.path, conn, db, from_date=start, to_date=end, **approved
        )
        span = sorted(days)
        steps = {  # an edition in between is checked too, and its changes count
            later: comparison
            if (earlier, later) == (start, end)
            else compare_editions(
                manifest.path, conn, db, from_date=earlier, to_date=later, **approved
            )
            for earlier, later in zip(span, span[1:])
        }
        history = manifest_io._eal_history(TariffRepository(conn, db))
    except EditionComparisonError as exc:
        raise BriefRefused("the edition comparison refused: " + "; ".join(exc.problems)) from None
    except _missing_table_error(db) as exc:  # the driver's error, never its message
        if db.dialect == "sqlite" and not str(exc).startswith("no such table:"):
            raise  # a locked or unreadable file is not a missing schema
        raise BriefRefused(
            "the database lacks the required schema (a table the comparison reads is missing)"
        ) from None
    finally:
        conn.close()
    return _Stored(comparison, {c: _members(h, days) for c, h in history.items()}, steps)


def _moved(code: str, comparison: EditionComparison) -> bool:
    """Whether one comparison finds the position changed in a compared field, added, removed or
    with a changed published text."""

    listed = (*comparison.changed, *comparison.added, *comparison.removed)
    texts = comparison.workbook_text.positions or ()
    return any(p.tariff_code == code for p in listed) or any(
        t.tariff_code == code and t.changes for t in texts
    )


def _verified_pages(root: Path, document: manifest_io.ManifestDocument) -> list[str]:
    """The text of each page of a manifest PDF whose bytes carry the manifest's SHA-256."""

    located, problem = manifest_io._locate(root, document.path)
    if located is None:
        raise BriefRefused(f"{document.path}: {problem}")
    data = located.read_bytes()
    if hashlib.sha256(data).hexdigest() != document.sha256:
        raise BriefRefused(f"{document.path}: does not match its manifest SHA-256")
    executable = shutil.which("pdftotext")
    if executable is None:
        raise BriefRefused("pdftotext not found: install poppler")
    pages, problem = corpus._extract_pages(executable, data)
    if problem:
        raise BriefRefused(f"{document.path}: {problem}")
    return pages


def _day(match: re.Match[str] | None, first: int) -> str | None:
    """The ISO date of three groups (day, German month, year) starting at group first; None
    when absent or not a calendar date."""

    if match is None or match[first] is None:
        return None
    day, month, year = match[first], match[first + 1], match[first + 2]
    try:
        return date(int(year), _MONTHS.index(month) + 1, int(day)).isoformat()
    except ValueError:  # "31. Juni 2026"
        return None


def title_dates(title: str | None) -> dict[str, str]:
    """The dates a commentary title states: when the amendment was decided, when it was
    published in the official compilation (AS) and from when it applies. A date that is not a
    calendar date is left out."""

    match = _TITLE_DATES.search(corpus.normalize(title or ""))
    if match is None:
        return {}
    dates = {
        "decided": _day(match, 1),
        "published": _day(match, 8),
        "published_in": f"AS {match[7]}" if match[7] else None,
        "effective": _day(match, 4),
    }
    return {key: value for key, value in dates.items() if value is not None}


@functools.lru_cache(maxsize=None)
def _word(term: str) -> re.Pattern[str]:
    """A term standing on its own: no letter, digit or decimal point joined to either end."""

    return re.compile(r"(?<![\w.])" + re.escape(term) + r"(?![\w]|\.\d)")


def _amounts(text: str) -> list[tuple[int, int]]:
    """The spans of the "von X auf Y" ranges a text states, with or without units: their numbers
    are amounts, never position numbers."""

    return [match.span() for match in _RANGE.finditer(text)]


def _code_matches(pattern: re.Pattern[str], text: str) -> list[re.Match[str]]:
    """The matches of a position number in a text that are not amounts: neither followed by TP
    nor inside a "von X auf Y" range."""

    pairs = _amounts(text)
    return [
        match
        for match in pattern.finditer(text)
        if not _AMOUNT_AFTER.match(text, match.end())
        and not any(a <= match.start() < b for a, b in pairs)
    ]


def _window(sentence: str, spans: list[tuple[int, int]]) -> tuple[str, bool]:
    """A long sentence cut to whole words around the given spans (its match and the TP pairs it
    states), and whether it was cut."""

    if len(sentence) <= _LONG_SENTENCE:
        return sentence, False
    start = max(0, min(a for a, _ in spans) - _WINDOW)
    end = min(len(sentence), max(b for _, b in spans) + _WINDOW)
    start = sentence.rfind(" ", 0, start) + 1 if start else 0
    stop = sentence.find(" ", end)
    cut = sentence[start : stop if stop != -1 else len(sentence)]
    return cut, cut != sentence


def _groups(passages: list[corpus.Passage]) -> list[list[corpus.Passage]]:
    """The passages of each section on each page, in order. Joined with single spaces they give
    that text back, so a sentence the corpus divided between passages is whole again. A footnote
    (product_passages.cut) is printed below the text and stays a group of its own."""

    groups: list[list[corpus.Passage]] = []
    for passage in passages:
        last = groups[-1][0] if groups else None
        if last and (last.edition, last.page, last.section, last.split == _FOOTNOTE) == (
            passage.edition,
            passage.page,
            passage.section,
            passage.split == _FOOTNOTE,
        ):
            groups[-1].append(passage)
        else:
            groups.append([passage])
    return groups


def _units(group: list[corpus.Passage]) -> list[tuple[str, str, corpus.Passage]]:
    """One section's text on one page as its heading (where the section starts) and its
    sentences, each with the passage that holds its start."""

    starts, joined = [], ""
    for passage in group:
        joined += " " if joined else ""
        starts.append((len(joined), passage))
        joined += passage.text

    def holding(offset: int) -> corpus.Passage:
        return [p for start, p in starts if start <= offset][-1]

    first, cursor = group[0], 0
    units: list[tuple[str, str, corpus.Passage]] = []
    heading = f"{first.section} {first.section_title}"
    if first.section and joined.startswith(heading):
        units.append(("heading", heading, first))
        cursor = len(heading)
    for sentence in corpus._sentences(joined[cursor:].strip()):
        at = joined.find(sentence, cursor)
        units.append(("sentence", sentence, holding(max(at, cursor))))
        cursor = at + len(sentence) if at != -1 else cursor
    return units


def _spelled(text: str) -> str:
    """A quote as the run of its words, without the excerpt marks of a window."""
    return " ".join(_EXCERPT.sub(" ", corpus.normalize(text)).split())


def _open(sentence: str) -> bool:
    """Whether a sentence that ends its page goes on: a colon, or no closing mark (as
    passage_links.continuations reads a passage's end)."""
    return not sentence.rstrip().endswith(_CLOSED)


@dataclass(frozen=True)
class _Commentaries:
    built: corpus.Corpus
    editions: list[str]  # the commentaries of the editions after FROM up to TO
    pages: dict[str, list[str]]
    urls: dict[str, str | None]

    @functools.cached_property
    def continued(self) -> dict[tuple, Continuation]:
        """Per sentence that ends its page open, keyed by (edition, page, section, text), what the
        same section's text on the next page continues it with: after a colon the list items it
        opens (each "• ..."), else the first sentence there."""

        groups = [g for g in _groups(self.passages()) if g[0].split != _FOOTNOTE]
        first = {}
        for group in groups:
            first.setdefault((group[0].edition, group[0].section, group[0].page), group)
        out = {}
        for group in groups:
            last = _units(group)[-1]
            head = group[0]
            following = first.get((head.edition, head.section, head.page + 1))
            if last[0] != "sentence" or not _open(last[1]) or following is None:
                continue
            units = [u for u in _units(following) if u[0] == "sentence"]
            items = [u for u in itertools.takewhile(lambda u: u[1].startswith("•"), units)]
            taken = items if last[1].rstrip().endswith(":") and items else units[:1]
            if not taken:
                continue
            text = " ".join(u[1].strip() for u in taken)
            at = taken[0][2]
            url = self.urls[at.edition]
            out[(head.edition, head.page, head.section, last[1].strip())] = Continuation(
                passage_id=at.passage_id,
                page=at.page,
                page_label=at.page_label,
                text=text,
                page_verified=on_page(text, self.pages[at.edition][at.page - 1]),
                url=f"{url}#page={at.page}" if url else None,
                occurrence=self.occurrence(at, taken[0][1], text),
            )
        return out

    @functools.cached_property
    def read_order(self) -> dict[tuple[str, int], list[tuple[str, str]]]:
        """Each page's headings and sentences as a reader meets them, (passage ID, text): the
        text of each section in order, then the footnotes printed at the foot of the page."""
        body, notes = {}, {}
        for group in _groups(self.passages()):
            into = notes if group[0].split == _FOOTNOTE else body
            for _, text, passage in _units(group):
                key = (passage.edition, passage.page)
                into.setdefault(key, []).append((passage.passage_id, text.strip()))
        return {k: body.get(k, []) + notes.get(k, []) for k in {*body, *notes}}

    def occurrence(self, passage: corpus.Passage, whole: str, text: str) -> int:
        """How often ``text`` (a quote of the sentence ``whole``) stands on its page before the
        place of ``whole``, in reading order (F05 of the review of 352d7ce): page 4 of July 2026
        prints «Diese Änderungen treten per 1. Juli 2026 in Kraft.» in 2.2 and again in 2.3."""
        wanted = _spelled(text)
        before = 0
        for passage_id, unit in self.read_order.get((passage.edition, passage.page), []):
            if (passage_id, unit) == (passage.passage_id, whole.strip()):
                return before
            before += _spelled(unit).count(wanted) if wanted else 0
        return before

    def evidence(  # noqa: PLR0913 - one quote, its place and its section
        self,
        passage: corpus.Passage,
        match: str,
        part: str,
        whole: str,
        hit: re.Match[str],
        own: bool,
    ) -> Evidence:
        url = self.urls[passage.edition]
        text, shortened = _window(whole, [hit.span(), *_amounts(whole)])
        return Evidence(
            edition=passage.edition,
            passage_id=passage.passage_id,
            page=passage.page,
            page_label=passage.page_label,
            section=passage.section,
            section_title=passage.section_title,
            match=match,
            part=part,
            text=text,
            page_verified=on_page(text, self.pages[passage.edition][passage.page - 1]),
            url=f"{url}#page={passage.page}" if url else None,
            own_section=own,
            shortened=shortened,
            pairs=tuple((match[1], match[2]) for match in _PAIR.finditer(whole)),
            continued=self.continued.get(
                (passage.edition, passage.page, passage.section, whole.strip())
            ),
            occurrence=self.occurrence(passage, whole, text),
        )

    def passages(self) -> list[corpus.Passage]:
        return [p for p in self.built.passages if p.edition in self.editions]

    def units(self) -> list[tuple[str, str, corpus.Passage]]:
        """Every heading and sentence of the selected commentaries, each from its section's
        whole text on its page, with the passage that holds its start."""

        return [unit for group in _groups(self.passages()) for unit in _units(group)]

    def own_sections(self, bag: str) -> set[tuple[str, str | None]]:
        """The sections whose numbered heading names the position by number, from the title
        every passage of the section carries (so also when the heading ends a page)."""

        number = _word(bag)
        return {
            (p.edition, p.section)
            for p in self.passages()
            if p.section and _code_matches(number, f"{p.section} {p.section_title or ''}")
        }

    def naming(self, bag: str, designation: str | None) -> list[Evidence]:
        """Every heading and sentence that names the position by number or designation."""

        number = _word(bag)
        named = (
            _word(corpus.normalize(designation))
            if designation and len(designation) >= _MIN_DESIGNATION
            else None
        )
        own = self.own_sections(bag)
        found = []
        for part, text, passage in self.units():
            hit, how = next(iter(_code_matches(number, text)), None), "number"
            if hit is None and named is not None:
                hit, how = named.search(text), "designation"
            if hit is not None:
                whole = text.strip()
                found.append(
                    self.evidence(
                        passage,
                        how,
                        part,
                        whole,
                        next(iter(_code_matches(number, whole)), None) or named.search(whole),
                        (passage.edition, passage.section) in own,
                    )
                )
        return found

    def carrying(
        self, bag: str, text_changes: list[TextChangeView], named: list[Evidence]
    ) -> list[Evidence]:
        """Every sentence that carries one of the position's text changes by content without
        naming the position: the words of the edit (change_evidence.content_hits), two of them or
        one inserted word with a digit, such as "SR 811.11" for the MedBG correction that section
        4.1 of July 2026 describes for positions it does not list (Erhan's decision of
        2026-12-03). Words in at least half of the sections cannot tell one change from another."""

        self_codes = {bag}
        units = [u for u in self.units() if u[0] == "sentence"]
        words: dict[tuple[str, str | None], set[str]] = {}
        for _, text, passage in units:
            words.setdefault((passage.edition, passage.section), set()).update(
                change_evidence.words_of(text)
            )
        common = change_evidence.common(words.values())
        seen = {(e.passage_id, e.text) for e in named}
        found = []
        for change in text_changes:
            removed, inserted, _, _ = change_evidence.edit(change.from_text, change.to_text)
            for part, text, passage in units:
                # one item of a bulleted list at a time, as the section reading numbers them
                for piece in text.split(" • "):
                    whole = piece.removeprefix("• ").strip()
                    hits = change_evidence.content_hits(whole, removed, inserted, common)
                    named = change_evidence.codes(whole)
                    if not hits or (named and not named & self_codes):
                        continue  # too few words, or a sentence on other positions only
                    hit = re.search(re.escape(hits[0]), whole, re.IGNORECASE)
                    quoted = replace(
                        self.evidence(passage, "content", part, whole, hit, False),
                        matched=tuple(hits),
                    )
                    if (quoted.passage_id, quoted.text) not in seen:
                        seen.add((quoted.passage_id, quoted.text))
                        found.append(quoted)
        return found

    def in_force(
        self, sections: set[tuple[str, str | None]], own: set[tuple[str, str | None]]
    ) -> list[Evidence]:
        """The sentences of the given sections that say from when a change applies."""

        found, seen = [], set()
        for part, text, passage in self.units():
            key = (passage.edition, passage.section)
            if key not in sections:
                continue
            hit = _IN_FORCE.search(text)
            if hit is not None and (*key, text.strip()) not in seen:
                seen.add((*key, text.strip()))
                whole = text.strip()
                found.append(
                    self.evidence(
                        passage,
                        "section",
                        part,
                        whole,
                        _IN_FORCE.search(whole),
                        key in own,
                    )
                )
        return found


def _sheet(pages: list[str], bag: str) -> tuple[int, list[str], bool] | None:
    """The page of a position's sheet in a full list or amendment, the numbers printed after
    its TP and whether they read as one or two tax points (more than two numbers, or a number
    in another form, do not)."""

    for number, text in enumerate(pages, start=1):
        flat = corpus.normalize(text)
        if _SHEET_MARK not in flat:
            continue
        match = _SHEET.search(flat)
        if match is None or (match[1] or match[2]) != bag:
            continue
        values = []
        for token in flat[match.end() :].split(" "):
            if not _NUMERIC.fullmatch(token):
                break
            values.append(token)
        readable = 1 <= len(values) <= 2 and all(_TP_VALUE.fullmatch(v) for v in values)
        return number, values, readable
    return None


def _value(value: str | None) -> Decimal | None:
    try:
        return None if value is None else Decimal(value.replace(",", "."))
    except InvalidOperation:
        return None


def _shown(values: list[str | None]) -> str:
    return " -> ".join(v if v is not None else "keiner" for v in values)


def _sheet_check(
    source: str,
    edition: str,
    sheet: tuple[int, list[str], bool],
    expected: list[str | None],
    url: str | None,
) -> Check:
    page, stated, readable = sheet
    link = f"{url}#page={page}" if url else None
    if not readable:
        return Check(
            source,
            edition,
            "unreadable",
            " ".join(stated),
            _shown(expected),
            page,
            link,
            None,
            "die Zahlen nach TP lesen sich nicht als Taxpunkte",
        )
    if any(v is None for v in expected):
        return Check(
            source,
            edition,
            "not_checked",
            _shown(stated),
            _shown(expected),
            page,
            link,
            None,
            "kein eingefrorener Wert für den Vergleich",
        )
    same = [_value(v) for v in stated] == [_value(v) for v in expected]
    return Check(
        source,
        edition,
        "confirmed" if same else "conflict",
        _shown(stated),
        _shown(expected),
        page,
        link,
        None,
    )


def _commentary_checks(evidence: list[Evidence], steps: dict[str, tuple], bag: str) -> list[Check]:
    """The commentary's own "von X TP auf Y TP" for each step of the span, quoted beside the
    frozen step and always left to the reader (one check per step): every pair of every sentence,
    never a heading, that names the position by number and stands on its checked page, the pair
    closest to the step shown first and every pair named. Which position a pair in prose belongs
    to is the reader's judgement, so a commentary figure never confirms or contradicts a value;
    only the official amendment and lists do (ADR-029). The frozen step is shown whether it
    changed, stayed or holds no numeric tax points."""

    checks = []
    for edition, step in steps.items():
        values = (_value(step[0]), _value(step[1]))
        found = [
            (item, a, b)
            for item in evidence
            if item.edition == edition
            and item.match == "number"
            and item.part == "sentence"
            and item.page_verified
            for a, b in item.pairs
        ]
        if not found:
            continue
        found.sort(
            key=lambda f: (
                (_value(f[1]), _value(f[2])) != values,
                _value(f[1]) != values[0] and _value(f[2]) != values[1],
            )
        )
        item, a, b = found[0]
        checks.append(
            Check(
                "commentary",
                edition,
                "to_check",
                f"{a} -> {b}",
                _shown(list(step)),
                item.page,
                item.url,
                item.text,
                "; ".join(f"«von {x} auf {y}» S. {i.page}" for i, x, y in found),
            )
        )
    return checks


_LABEL = {
    "commentary": "Kommentar",
    "official_amendment": "amtliche Änderung",
    "list_pdf_from": "amtliche Liste (PDF, frühere Fassung)",
    "list_pdf_mid": "amtliche Liste (PDF, Zwischenfassung)",
    "list_pdf_to": "amtliche Liste (PDF, spätere Fassung)",
}


def _aggregate(
    checks: list[Check], expected: list[tuple[str, str]], bag: str, absent: set[tuple[str, str]]
) -> tuple[str, str]:
    """One coverage status for a kind of official document from its checks and the sheets the
    frozen values lead to expect: a conflict first, then a sheet that could not be read or
    compared, or an expected sheet or document that is missing, then a confirmation. Every
    problem is named, also beside a conflict."""

    conflicts = [c for c in checks if c.status == "conflict"]
    unclear = [c for c in checks if c.status in ("unreadable", "not_checked")]
    found = {(c.source, c.edition) for c in checks}
    missing = [key for key in expected if key not in found]
    problems = [
        *(
            f"Widerspruch: {_LABEL[c.source]} ({c.edition}) S. {c.page} zeigt {c.stated} TP, "
            f"die eingefrorenen Werte {c.expected} TP"
            for c in conflicts
        ),
        *(f"{_LABEL[c.source]} ({c.edition}) S. {c.page}: {c.detail}" for c in unclear),
        *(
            f"Die {_LABEL[s]} ({e}) fehlt im Manifest."
            if (s, e) in absent
            else f"Die {_LABEL[s]} ({e}) enthält kein Blatt für {bag}."
            for s, e in missing
        ),
    ]
    if conflicts:
        return "conflict", "; ".join(problems)
    if unclear or missing:
        return "open", "; ".join(problems)
    if checks:
        return "supported", "zeigt dieselben Taxpunkte"
    return "not_applicable", "nennt die Position nicht; dort keine Taxpunkt-Änderung erwartet"


def _cover(  # noqa: PLR0913 - keyword-only parts of one position
    item: PositionBrief,
    *,
    expected_sheets: dict[str, list[tuple[str, str]]],
    present: dict[str, bool],
    editions_label: str,
    tp_steps: list[str],
    change_editions: list[str],
    absent: set[tuple[str, str]],
    title_effective: dict[str, str | None],
) -> None:
    """Coverage of each part of the brief and the parts that stay unresolved, named.

    ``tp_steps`` are the commentary editions into which the tax points changed and
    ``change_editions`` those into which the position changed at all (each step from the edition
    before it), so every step within the span is accounted for, a change that returns to its
    start value included. Every unresolved edition is named, also beside a conflict. ``absent``
    holds the expected (source, edition) whose document the manifest does not list, and
    ``title_effective`` the effective date each commentary's title states."""

    bag = item.bag_code
    moved = (
        item.status != "unchanged"
        or bool(item.text_changes)
        or bool(tp_steps)
        or bool(change_editions)
    )
    columns = ", ".join(t.column for t in item.text_changes)
    parts: list[Coverage] = [
        Coverage(
            "values",
            "supported",
            (
                "keine Änderung in den verglichenen Feldern"
                if item.status == "unchanged"
                else "aus den eingefrorenen Records beider Fassungen berechnet"
            )
            + (f"; Text geändert in: {columns}" if columns else ""),
        )
    ]
    open_points: list[str] = []

    def add(part: str, status: str, detail: str) -> None:
        parts.append(Coverage(part, status, detail))
        if status in ("conflict", "open", "to_check"):
            open_points.append(detail)

    def concerning(days: list[str]) -> str:
        if not days:
            return ""
        return f" Betrifft die Fassung{'en' if len(days) > 1 else ''} {', '.join(days)}."

    commentary = {c.edition: c for c in item.checks if c.source == "commentary"}
    missing = [e for e in tp_steps if e not in commentary]
    problems = [
        *(
            f"Zahl aus dem Kommentar zur Fassung {c.edition}, nicht gewertet: {c.detail}; der "
            f"eingefrorene Schritt von {bag} ist {c.expected.replace(' -> ', ' → ')} TP. Ob der "
            "Satz diese Position meint, prüft der Leser."
            for c in commentary.values()
        ),
        *(
            [
                f"Der Kommentar {editions_label} nennt für {bag} in der Fassung "
                f"{', '.join(missing)} keine Taxpunkte «von … auf …»; sie stammen allein aus den "
                "amtlichen Dokumenten."
            ]
            if missing
            else []
        ),
    ]
    if commentary or missing:
        add("commentary_values", "to_check" if commentary else "open", " ".join(problems))
    else:
        add(
            "commentary_values",
            "not_applicable",
            "keine Taxpunkte im Kommentar und keine Taxpunkt-Änderung in den Fassungen mit Kommentar",
        )
    for part, sources in (
        ("official_amendment", ("official_amendment",)),
        ("list_pdf", ("list_pdf_from", "list_pdf_mid", "list_pdf_to")),
    ):
        checks = [c for c in item.checks if c.source in sources]
        status, detail = _aggregate(checks, expected_sheets[part], bag, absent)
        if status in ("conflict", "open"):
            add(part, status, detail)  # a contradiction, an unreadable or a missing sheet is shown
        elif not present[part]:
            add(part, "not_applicable", "kein solches Dokument im Manifest")
        elif part == "official_amendment" and not moved and not checks:
            add(part, "not_applicable", "nennt die Position nicht; keine Änderung erwartet")
        else:
            add(part, status, detail)
    own_verified = {
        e.edition
        for e in item.commentary
        if e.own_section and e.part == "sentence" and e.page_verified
    }
    own_any = {e.edition for e in item.commentary if e.own_section}
    lacking = [e for e in change_editions if e not in own_verified]
    if not moved:
        add("reason", "not_applicable", "keine Änderung")
    elif change_editions and not lacking:
        add(
            "reason",
            "found",
            "wörtlich aus dem eigenen Abschnitt der Position in "
            f"{', '.join(change_editions)} (der Titel nennt die Nummer); ob die Sätze die Änderung "
            "begründen, beurteilt der Leser",
        )
    elif own_verified:
        add(
            "reason",
            "to_check",
            f"Begründung zu prüfen: Ein eigener Abschnitt von {bag} steht nur "
            f"im Kommentar zur Fassung {', '.join(sorted(own_verified))}; für "
            f"{', '.join(lacking)} fehlt er.",
        )
    elif own_any:
        add(
            "reason",
            "to_check",
            f"Begründung zu prüfen: Der eigene Abschnitt von {bag} liefert "
            "keinen auf seiner Seite bestätigten Satz." + concerning(lacking),
        )
    elif item.commentary:
        sections = ", ".join(sorted({str(e.section) for e in item.commentary}))
        plural = "," in sections
        add(
            "reason",
            "to_check",
            f"Begründung zu prüfen: Sätze in Abschnitt{'en' if plural else ''} "
            f"{sections} nennen {bag} (Nummer oder Bezeichnung), aber kein Abschnitt ist der "
            "Position gewidmet; ob sie die Änderung begründen, prüft der Brief nicht."
            + concerning(lacking),
        )
    elif item.content:
        sections = ", ".join(sorted({str(e.section) for e in item.content}))
        words = ", ".join(sorted({w for e in item.content for w in e.matched}))
        plural = "," in sections
        add(
            "reason",
            "to_check",
            f"Begründung zu prüfen: Abschnitt{'e' if plural else ''} {sections} "
            f"beschreib{'en' if plural else 't'} die Änderung über ihren Inhalt («{words}»), ohne "
            f"{bag} zu nennen; ob der Satz die Änderung begründet, prüft der Brief nicht."
            + concerning(lacking),
        )
    else:
        add(
            "reason",
            "open",
            f"Begründung offen: Kein Satz des Kommentars {editions_label} nennt "
            f"{bag} mit Nummer oder Bezeichnung." + concerning(lacking),
        )
    add(
        "effective_date",
        "supported",
        f"gültig ab {long_date(date.fromisoformat(item.valid_from))} (Stichtag der Fassung)"
        if item.valid_from
        else "in der späteren Fassung nicht mehr gelistet",
    )
    owned = [e for e in item.in_force if e.own_section]
    verified = [e for e in owned if e.page_verified]
    disagree = [e for e in verified if _day(_IN_FORCE.search(e.text), 1) != e.edition]
    agreeing = {e.edition for e in verified if e not in disagree}
    unstated = [e for e in change_editions if e not in agreeing]
    if not moved:
        add("in_force", "not_applicable", "keine Änderung")
    elif disagree:
        others = [e for e in unstated if e not in {d.edition for d in disagree}]
        add(
            "in_force",
            "conflict",
            "Widerspruch beim Inkrafttreten: "
            + "; ".join(
                f"«{e.text}» (S. {e.page}) im Kommentar zur Fassung {e.edition}" for e in disagree
            )
            + "."
            + (
                f" Für {', '.join(others)} nennt kein eigener Abschnitt das Datum."
                if others
                else ""
            ),
        )
    elif change_editions and not unstated:
        add("in_force", "supported", "der eigene Abschnitt nennt das Datum der Fassung")
    elif agreeing:
        add(
            "in_force",
            "to_check",
            f"Inkrafttreten zu prüfen: Der eigene Abschnitt nennt das Datum "
            f"nur für {', '.join(sorted(agreeing))}, nicht für {', '.join(unstated)}.",
        )
    elif owned:
        add(
            "in_force",
            "open",
            f"Inkrafttreten offen: Der Satz des eigenen Abschnitts von {bag} "
            "steht nicht auf seiner angegebenen Seite." + concerning(unstated),
        )
    elif item.in_force:
        sections = ", ".join(sorted({str(e.section) for e in item.in_force}))
        add(
            "in_force",
            "to_check",
            (
                f"Inkrafttreten zu prüfen: Die Sätze zum Inkrafttreten stehen in den Abschnitten "
                f"{sections}, die {bag} nur erwähnen; ob sie für diese Position gelten, prüft der "
                "Brief nicht."
                if "," in sections
                else f"Inkrafttreten zu prüfen: Der Satz zum Inkrafttreten steht in Abschnitt "
                f"{sections}, der {bag} nur erwähnt; ob er für diese Position gilt, prüft der "
                "Brief nicht."
            )
            + concerning(unstated),
        )
    else:
        valid = (
            long_date(date.fromisoformat(item.valid_from))
            if item.valid_from
            else "der späteren Fassung"
        )

        def basis(day: str) -> str:
            titled = title_effective.get(day)
            if titled == day:
                return "nur laut Stichtag der Fassung und Titel des Dokuments"
            if titled:
                return (
                    "nur laut Stichtag der Fassung; der Titel des Kommentars nennt den "
                    + long_date(date.fromisoformat(titled))
                )
            return "nur laut Stichtag der Fassung"

        days = unstated or ([item.valid_from] if item.valid_from else [])
        stated = "; ".join(
            f"gültig ab {long_date(date.fromisoformat(day))} {basis(day)}" for day in days
        )
        add(
            "in_force",
            "open",
            f"Inkrafttreten im Kommentar offen: Kein zugeordneter Abschnitt "
            f"sagt, ab wann die Änderung von {bag} gilt; "
            f"{stated or f'gültig ab {valid} nur laut Stichtag der Fassung'}."
            + concerning(unstated),
        )
    shown = item.commentary + item.content + item.in_force
    unverified = [e for e in shown if not e.page_verified]
    if not shown:
        add("pages", "not_applicable", "kein Kommentartext zugeordnet")
    elif unverified:
        add(
            "pages",
            "open",
            "; ".join(
                f"Seitenangabe nicht bestätigt: «{e.text}» steht nicht "
                f"auf S. {e.page} des geprüften PDFs."
                for e in unverified
            ),
        )
    else:
        add("pages", "supported", "jeder zitierte Text steht auf seiner Seite")
    item.coverage, item.open_points = parts, open_points


def _unlisted(built: corpus.Corpus, parsed) -> str | None:
    """Why the cut cannot be cited, if a passage names a commentary the manifest does not list for
    its edition (F17: the API serves only the manifest's documents)."""
    listed = {
        (e.effective_date.isoformat(), d.sha256)
        for e in parsed.editions
        for d in e.documents
        if d.kind == "commentary_pdf"
    }
    unlisted = sorted(
        {(p.edition, p.document_sha256 or "") for p in built.passages}
        - listed
    )
    if not unlisted:
        return None
    edition, sha = unlisted[0]
    return (
        f"passages of the edition {edition} were cut from the document {sha[:12] or '(none)'}..., "
        "which the manifest does not list for that edition"
    )


def _sources(
    parsed, start: date, end: date, built: corpus.Corpus, split_lock: holdout.Lock
) -> list[Source]:
    titles = {d.edition: d.title for d in built.documents}
    found = []
    for edition in sorted(parsed.editions, key=lambda e: e.effective_date):
        day = edition.effective_date
        if not start <= day <= end:
            continue
        iso = day.isoformat()
        for kind in ("full_list_xlsx", "full_list_pdf", "amendment_pdf", "commentary_pdf"):
            if kind not in ("full_list_xlsx", "full_list_pdf") and day == start:
                continue  # the earlier edition's own changes are not this brief's
            for document in (d for d in edition.documents if d.kind == kind):
                title = titles.get(iso) if kind == "commentary_pdf" else None
                dates = title_dates(title) if kind == "commentary_pdf" else {"effective": iso}
                if kind == "commentary_pdf":
                    dates = _every_effective(document, title, dates, split_lock)
                found.append(
                    Source(
                        role=_ROLES[kind],
                        kind=kind,
                        edition=iso,
                        path=document.path,
                        sha256=document.sha256,
                        url=document.source_url,
                        title=title,
                        dates=dates,
                        effective_matches_edition=(
                            dates["effective"] == iso
                            if kind == "commentary_pdf" and "effective" in dates
                            else None
                        ),
                    )
                )
    return found


def _every_effective(document, title: str | None, dates: dict, split_lock: holdout.Lock) -> dict:
    """A commentary's dates with every effective date it covers (``effective_dates``, sorted,
    when they are more than the one ``effective`` gives): those its verified intake record
    states (holdout.Lock.effective), by which the holdout lock admitted it before it was opened.
    BriefRefused when its own title states an effective date its record does not, or a date that
    cannot be read (the lock never judged that date), or when no title was found on its first
    page (nothing could be checked)."""
    if not split_lock.states(document.sha256, title):
        raise BriefRefused(
            f"{document.path}: its title states an effective date its verified intake record "
            "does not, or no title of it can be read"
        )
    recorded = set(split_lock.effective(document.sha256) or ())
    every = sorted(recorded | set(holdout.effective_dates(title) or ()))
    if every and every != [dates.get("effective")]:
        return {**dates, "effective_dates": every}
    return dates


def _status(code: str, comparison: EditionComparison) -> tuple[str, list[Change]]:
    """The comparison's class of a position and its compared values: the changed fields, or
    every value of a position listed in one edition only."""

    changed = {p.tariff_code: p for p in comparison.changed}
    if code in changed:
        return "changed", [Change(c.field, c.from_value, c.to_value) for c in changed[code].changes]
    for status, listed in (("added", comparison.added), ("removed", comparison.removed)):
        for position in listed:
            if position.tariff_code == code:
                return status, [
                    Change(name, None, value) if status == "added" else Change(name, value, None)
                    for name, value in position.values.items()
                    if value is not None
                ]
    return "unchanged", []


def _recorded(
    question_sha256: str,
    editions: list[str],
    manifest_sha256: str,
    split_lock: holdout.Lock,
    titles: dict[str, str | None] | None = None,
) -> list[dict]:
    """Earlier one-question runs of exactly this question and these editions: what their public
    records say, and an answer's text only from the local answer.json whose SHA-256 the public
    record names. A recorded answer is shown as recorded, never run again.

    It is replayed only when every document its run read, as its record names them
    (run.corpus.documents), passes the frozen holdout as it binds the manifest (``split_lock``),
    whatever the manifest lists under their dates now (holdout.Lock.provenance, kept as
    ``provenance``; ``titles``, the brief's corpus titles by SHA-256, judge a record written
    before Round 7 that does not say whether its run read each title's dates). A run that read a
    document the lock does not permit (``locked``), or whose record names none it read or one
    without its SHA-256 or edition (``unverifiable``), keeps its claims, its missing evidence
    and its cited passages withheld, and its local answer.json is not opened."""

    found = []
    folder = run_question.RESULTS
    for path in sorted(folder.glob("*-question-*.json")) if folder.is_dir() else ():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        run = data.get("run") if isinstance(data, dict) else None
        if (
            not isinstance(run, dict)
            or run.get("question_sha256") != question_sha256
            or run.get("editions") != editions
        ):
            continue
        meta = data.get("answer") or {}
        corpus_record = run.get("corpus") or {}
        provenance = split_lock.provenance(corpus_record.get("documents"), titles)
        item = {
            "record": path.name,
            "tag": run.get("tag"),
            "condition": "fixed10" if path.stem.endswith("+fixed10") else "agent",
            "execution": (data.get("status") or {}).get("execution"),
            "status": meta.get("status"),
            "claims_count": meta.get("claims"),
            "cited_passages": (
                meta.get("cited_passages", []) if provenance == "permitted" else []
            ),
            "missing_evidence_items": meta.get("missing_evidence_items"),
            "answer_sha256": meta.get("answer_sha256"),
            "same_manifest": (
                corpus_record.get("manifest", {}).get("sha256") == manifest_sha256
                if corpus_record
                else None
            ),
            "text_verified": False,
            "claims": None,
            "missing_evidence": None,
            "provenance": provenance,
        }
        local = run_question.LOCAL / path.stem / "answer.json"
        if provenance == "permitted" and meta.get("answer_sha256") and local.is_file():
            try:
                answer = json.loads(local.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                answer = None
            if (
                answer is not None
                and run_question._sha256(json.dumps(answer, sort_keys=True))
                == meta["answer_sha256"]
            ):
                item.update(
                    text_verified=True,
                    claims=answer["claims"],
                    missing_evidence=answer["missing_evidence"],
                )
        found.append(item)
    return found


def _load(manifest: Path | holdout.Approved, editions: list[str]):
    """The hash-verified commentaries of the given editions with the cached e5 model, built as
    the one-question runner builds its corpus (the same tokenizer, budget and limit); an edition
    outside them needs no commentary. An approved manifest (holdout.Approved) is built from its
    one parse, never from the file read again."""

    try:
        e5 = run_question._e5()
        built = corpus.build_corpus(
            manifest,
            count_passage_tokens=lambda text: e5.count(text, "passage"),
            token_budget=run_question.TOKEN_BUDGET,
            model_limit=e5.limit,
            editions=set(editions),
        )
    except run_question._Stop as stop:
        raise BriefRefused(str(stop)) from None
    except corpus.CorpusError as exc:
        raise BriefRefused(str(exc)) from None
    over = [p.passage_id for p in built.passages if p.tokens > e5.limit]
    if over:
        raise BriefRefused(f"passages over the e5 limit {e5.limit}: {over}")
    return run_question._Loaded(e5=e5, built=built)


def long_date(day: date) -> str:
    return f"{day.day}. {_MONTHS[day.month - 1]} {day.year}"


def brief_question(bags: list[str], end: date) -> str:
    """The question the brief ranks the commentary passages for (the Zwischenbericht 1 form)."""

    named = (
        f"der Position {bags[0]}"
        if len(bags) == 1
        else "den Positionen " + ", ".join(bags[:-1]) + " und " + bags[-1]
    )
    return (
        f"Was hat sich zum {long_date(end)} bei {named} geändert? Erkläre den dokumentierten "
        "Zusammenhang und zeige Belege, Gültigkeit und offene Prüfpunkte."
    )


def _retrieval(
    loaded, question: str, editions: list[str], linked: set[str], urls: dict[str, str | None]
) -> dict:
    """A fresh ranking of the question over the selected commentaries, as the one-question
    runner's prepare step ranks it under its default condition: hybrid, the editions' passages
    only, the top 10. Nothing is generated or sent. Where the editions hold fewer passages than
    the condition takes, prepare refuses; the brief shows the ranking it has and says so."""

    condition = run_question.evidence_agent.CONDITIONS[run_question.DEFAULT_CONDITION]
    try:
        tokens = run_question._checked(loaded, question, editions)
    except run_question._Stop as stop:
        raise BriefRefused(str(stop)) from None
    ranked = [e for e in editions if any(p.edition == e for p in loaded.built.passages)]
    ranking = []
    if ranked:  # a verified commentary without numbered headings holds no passage
        retriever = run_question.retrieval.Retriever(
            loaded.built.passages, product_index.embedder(loaded.e5)
        )
        ranking = retriever.rank(question, method=run_question.METHOD, editions=ranked)
    passages = {p.passage_id: p for p in loaded.built.passages}
    top = ranking[: condition.passages]
    return {
        "condition": condition.name,
        "method": run_question.METHOD,
        "k": condition.passages,
        "complete": len(top) == condition.passages,
        "question": question,
        "question_sha256": run_question._sha256(question),
        "editions": editions,
        "query_tokens": tokens,
        "embedder": dict(loaded.e5.provenance),
        "sent": "nothing",
        "passages": [
            {
                "rank": n,
                "passage_id": hit.passage_id,
                "score": hit.score,
                "edition": passages[hit.passage_id].edition,
                "page": passages[hit.passage_id].page,
                "section": passages[hit.passage_id].section,
                "section_title": passages[hit.passage_id].section_title,
                "url": (
                    f"{urls[passages[hit.passage_id].edition]}#page={passages[hit.passage_id].page}"
                    if urls[passages[hit.passage_id].edition]
                    else None
                ),
                "linked": hit.passage_id in linked,
            }
            for n, hit in enumerate(top, start=1)
        ],
    }


def build(
    manifest: Path | holdout.Approved,
    positions: list[str],
    start: date,
    end: date,
    *,
    retrieve: bool = True,
) -> Brief:
    """The brief of the selected positions between the editions start and end.

    ``retrieve=False`` leaves out the ranking of the brief's question and the recorded answers:
    the edition import builds the brief of every changed position at once, whose question would
    be too long to rank (the agent ranks its own question when it runs).

    A span that reaches an edition the frozen holdout locks (either end, or an edition listed
    between them) is refused with BriefLocked before any document is opened; the lock binds the
    manifest's entries (holdout.Lock.within), so an edition that lists a document of a test edition
    under another date is locked as well.

    The manifest is approved once (holdout.approve: the split first, then one read of its bytes;
    ``manifest`` may be such an approval already). The check, the comparison, the corpus, the
    sources, the verified pages, the recorded answers' lock and the manifest's SHA-256 all come
    from that approval; the comparison takes its parse, so the manifest is not read again.
    """

    for position in positions:
        stored_code(position)  # the notation is checked before anything is read
    try:
        approved = manifest if isinstance(manifest, holdout.Approved) else holdout.approve(manifest)
    except manifest_io.ManifestError as exc:
        raise BriefRefused("the manifest refused: " + "; ".join(exc.problems)) from None
    parsed, root = approved.manifest, approved.root
    listed = sorted(e.effective_date for e in parsed.editions)
    missing = [d.isoformat() for d in dict.fromkeys((start, end)) if d not in listed]
    if missing:
        raise BriefInputError(f"edition {', '.join(missing)} is not listed in the manifest")
    if start >= end:
        raise BriefInputError(f"the earlier edition comes first: {start} is not before {end}")
    locked = approved.lock.refusal(
        [d.isoformat() for d in listed], start.isoformat(), end.isoformat()
    )
    if locked is not None:
        raise BriefLocked(locked)
    span = [d for d in listed if start <= d <= end]
    stored = _stored(approved, start, end, set(span))
    comparison = stored.comparison
    known = (
        {p.tariff_code for p in comparison.changed}
        | set(comparison.unchanged)
        | {p.tariff_code for p in comparison.added}
        | {p.tariff_code for p in comparison.removed}
    )
    codes = resolve(positions, known)
    loaded = _load(approved, [d.isoformat() for d in span if d > start])
    try:  # the passages the agent reads: footnotes apart, headings whole (product_passages.cut)
        built = product_index.in_memory(loaded.built, root, loaded.e5)
    except corpus.CorpusError as exc:
        raise BriefRefused(str(exc)) from None
    stale = _unlisted(built, parsed)
    if stale is not None:  # before the brief's own search embeds a passage of it
        raise BriefStale(stale)
    loaded = run_question._Loaded(e5=loaded.e5, built=built)
    sources = _sources(parsed, start, end, built, approved.lock)
    kinds = [(s.kind, s.edition) for s in sources]
    repeated = sorted({key for key in kinds if kinds.count(key) > 1})
    if repeated:
        raise BriefRefused(
            "the manifest lists several documents of one kind for one edition: "
            + ", ".join(f"{kind} {edition}" for kind, edition in repeated)
        )
    pages = {
        (s.kind, s.edition): _verified_pages(
            root,
            next(
                d
                for e in parsed.editions
                if e.effective_date.isoformat() == s.edition
                for d in e.documents
                if d.path == s.path
            ),
        )
        for s in sources
        if s.kind != "full_list_xlsx"
    }
    urls = {(s.kind, s.edition): s.url for s in sources}
    editions = [e for e in built.editions if start < date.fromisoformat(e) <= end]
    commentaries = _Commentaries(
        built,
        editions,
        {e: pages[("commentary_pdf", e)] for e in editions},
        {e: urls[("commentary_pdf", e)] for e in editions},
    )
    label = (
        "zur Fassung " + ", ".join(long_date(date.fromisoformat(e)) for e in editions)
        if editions
        else "keiner späteren Fassung"
    )
    amendment_editions = [e for (kind, e) in pages if kind == "amendment_pdf"]
    title_effective = {d.edition: title_dates(d.title).get("effective") for d in built.documents}
    previous = {later.isoformat(): earlier for earlier, later in zip(span, span[1:])}
    texts = {p.tariff_code: p for p in (comparison.workbook_text.positions or ())}
    items = []
    for requested, code in zip(positions, codes, strict=True):
        status, changes = _status(code, comparison)
        members = stored.members.get(code, {})
        member = members.get(end) or members.get(start)
        bag = bag_code(code)
        item = PositionBrief(
            requested=requested,
            code=code,
            bag_code=bag,
            status=status,
            designation=member.designation.de if member else None,
            valid_from=end.isoformat() if end in members else None,
            changes=changes,
            text_changes=[
                TextChangeView(t.column, t.from_cell, t.to_cell, t.from_text, t.to_text)
                for t in (texts[code].changes if code in texts else ())
            ],
        )
        item.commentary = commentaries.naming(bag, item.designation)
        item.content = commentaries.carrying(bag, item.text_changes, item.commentary)
        own = commentaries.own_sections(bag)
        item.in_force = commentaries.in_force(
            {(e.edition, e.section) for e in (*item.commentary, *item.content)} | own, own
        )
        item.notes = list(
            dict.fromkeys(
                e.text
                for e in item.commentary
                if e.match == "number" and _TIME_LIMIT.search(e.text)
            )
        )
        tp = {day: _decimal_text(record.tax_points) for day, record in members.items()}
        steps = {e: (tp.get(previous[e]), tp.get(date.fromisoformat(e))) for e in previous}
        moved_tp = {e: pair for e, pair in steps.items() if None not in pair and pair[0] != pair[1]}
        tp_steps = [e for e in moved_tp if e in editions]
        item.tax_point_steps = [EditionStep(e, *moved_tp[e]) for e in tp_steps]
        item.checks += _commentary_checks(
            item.commentary, {e: pair for e, pair in steps.items() if e in editions}, bag
        )
        change_editions = sorted(
            set(tp_steps)
            | {e for e in editions if _moved(code, stored.steps[date.fromisoformat(e)])}
        )
        expected_sheets: dict[str, list[tuple[str, str]]] = {
            "official_amendment": [],
            "list_pdf": [],
        }
        for edition in editions:
            before, after = steps.get(edition, (None, None))
            prior = previous.get(edition)
            listed = date.fromisoformat(edition) in members
            listed_before = prior is not None and prior in members
            # added, or its TP changed (also to or from a TP that is not a number)
            if listed and (not listed_before or before != after):
                expected_sheets["official_amendment"].append(("official_amendment", edition))
            if edition not in amendment_editions:
                continue
            sheet = _sheet(pages[("amendment_pdf", edition)], bag)
            if sheet is not None:
                expected = [before, after] if len(sheet[1]) == 2 else [after]
                item.checks.append(
                    _sheet_check(
                        "official_amendment",
                        edition,
                        sheet,
                        expected,
                        urls[("amendment_pdf", edition)],
                    )
                )
        for day in span:  # every edition's own list, one in between included
            source = (
                "list_pdf_from" if day == start else "list_pdf_to" if day == end else "list_pdf_mid"
            )
            key = ("full_list_pdf", day.isoformat())
            if day in members:
                expected_sheets["list_pdf"].append((source, day.isoformat()))
            if key not in pages:
                continue
            sheet = _sheet(pages[key], bag)
            if sheet is not None and day in members:
                item.checks.append(
                    _sheet_check(source, day.isoformat(), sheet, [tp[day]], urls[key])
                )
            elif sheet is not None:  # the list prints a sheet the edition does not hold
                page, stated, _ = sheet
                item.checks.append(
                    Check(
                        source,
                        day.isoformat(),
                        "conflict",
                        " ".join(stated),
                        "nicht gelistet",
                        page,
                        f"{urls[key]}#page={page}" if urls[key] else None,
                        None,
                        "die Fassung führt die Position nicht",
                    )
                )
        kinds_of = {"official_amendment": "amendment_pdf"}
        absent = {
            (source, edition)
            for expected in expected_sheets.values()
            for source, edition in expected
            if (kinds_of.get(source, "full_list_pdf"), edition) not in pages
        }
        _cover(
            item,
            absent=absent,
            title_effective=title_effective,
            expected_sheets=expected_sheets,
            editions_label=label,
            tp_steps=tp_steps,
            change_editions=change_editions,
            present={
                "official_amendment": bool(amendment_editions),
                "list_pdf": any(kind == "full_list_pdf" for kind, _ in pages),
            },
        )
        items.append(item)
    linked = {
        e.passage_id for item in items for e in (*item.commentary, *item.content, *item.in_force)
    }
    question = brief_question([item.bag_code for item in items], end)
    text = comparison.workbook_text
    retrieval = (
        _retrieval(loaded, question, editions, linked, commentaries.urls)
        if editions and retrieve
        else None
    )
    manifest_sha256 = approved.sha256  # the bytes approved, not the file read again
    return Brief(
        from_edition={"effective_date": comparison.from_edition.effective_date.isoformat()},
        to_edition={"effective_date": comparison.to_edition.effective_date.isoformat()},
        commentary_editions=editions,
        sources=sources,
        positions=items,
        retrieval=retrieval,
        recorded_answers=_recorded(
            retrieval["question_sha256"],
            editions,
            manifest_sha256,
            approved.lock,
            {d.sha256: d.title for d in built.documents},
        )
        if retrieval
        else [],
        scope={
            "compared_fields": list(comparison.compared_fields),
            "text_columns": list(text.columns_compared),
            "text_coverage": text.coverage,
            "columns_not_compared": sum(
                len(c) for c in comparison.scope_limitation.columns_not_compared.values()
            ),
            "summary": comparison.scope_limitation.summary,
        },
    )


_FIELDS = {
    "tax_points": "Taxpunkte",
    "price_chf": "Preis (CHF)",
    "unit": "Einheit",
    "category": "Kategorie",
    "designation.de": "Bezeichnung (de)",
    "designation.fr": "Bezeichnung (fr)",
    "designation.it": "Bezeichnung (it)",
}
_PARTS = {
    "values": "Werte vorher/nachher",
    "commentary_values": "Werte im Kommentar",
    "official_amendment": "Amtliche Änderung",
    "list_pdf": "Amtliche Liste (PDF)",
    "reason": "Begründung",
    "effective_date": "Gültig ab",
    "in_force": "Inkrafttreten laut Kommentar",
    "pages": "Seitenangaben",
}
_STATES = {
    "supported": "belegt",
    "found": "gefunden",
    "conflict": "Widerspruch",
    "to_check": "zu prüfen",
    "open": "offen",
    "not_applicable": "nicht anwendbar",
}
_SOURCE_LABELS = {
    "full_list_xlsx": "Amtliche Liste (Excel, Quelle der Werte)",
    "full_list_pdf": "Amtliche Liste (PDF)",
    "amendment_pdf": "Amtliche Änderung (Anhang 3 KLV)",
    "commentary_pdf": "Erläuternder Kommentar des BAG (keine Tarifquelle)",
}
_CHECK_LABELS = {
    "commentary": "**[Originaltext]** Kommentar",
    "official_amendment": "**[Amtlich geprüft]** Amtliche Änderung",
    "list_pdf_from": "**[Amtlich geprüft]** Amtliche Liste, frühere Fassung",
    "list_pdf_mid": "**[Amtlich geprüft]** Amtliche Liste, Zwischenfassung",
    "list_pdf_to": "**[Amtlich geprüft]** Amtliche Liste, spätere Fassung",
}
_VERDICTS = {
    "confirmed": "bestätigt",
    "conflict": "WIDERSPRUCH zu den eingefrorenen Werten",
    "to_check": "zu prüfen: Zahl aus dem Kommentar, nicht gewertet",
    "unreadable": "nicht lesbar",
    "not_checked": "nicht geprüft",
}
_MARKUP = re.compile(r"([\\\x60\[\]<>|*_])")  # \x60: the backtick
_CONTEXT = 80  # characters kept on each side of a text difference


def md(text: str | None) -> str:
    """Text from a document or a model shown as one line of text: whitespace runs (line breaks
    included) read as one space, and Markdown's link, HTML, code, table and emphasis characters
    escaped, so nothing in it renders as a heading, a link, a tag, a table cell or emphasis."""

    return _MARKUP.sub(r"\\\1", " ".join((text or "").split()))


def _long(iso: str | None) -> str:
    return long_date(date.fromisoformat(iso)) if iso else "-"


def _link(url: str | None, label: str) -> str:
    return f"[{label}]({url})" if url else label


def text_excerpts(before: str | None, after: str | None) -> tuple[str, str]:
    """Two published texts on one line each, shortened to their difference with some context
    when they are long; the JSON output keeps them verbatim."""

    a, b = corpus.normalize(before or ""), corpus.normalize(after or "")
    if len(a) <= 2 * _CONTEXT and len(b) <= 2 * _CONTEXT:
        return a, b
    head = 0
    while head < min(len(a), len(b)) and a[head] == b[head]:
        head += 1
    tail = 0
    while tail < min(len(a), len(b)) - head and a[-1 - tail] == b[-1 - tail]:
        tail += 1
    start = max(0, head - _CONTEXT)

    def cut(text: str) -> str:
        end = min(len(text), len(text) - tail + _CONTEXT)
        return ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")

    return cut(a), cut(b)


def _quote(item: Evidence) -> str:
    seen = "Seite geprüft" if item.page_verified else "Seite NICHT bestätigt"
    how = {"number": "Nummer", "designation": "Bezeichnung", "content": "Inhalt der Änderung"}.get(
        item.match, "Abschnitt"
    )
    section = "eigener Abschnitt" if item.own_section else "Abschnitt erwähnt die Position nur"
    text = f"…{md(item.text)}…" if item.shortened else md(item.text)
    cut = ", Ausschnitt eines langen Satzes" if item.shortened else ""
    return (
        f"**[Originaltext]** S. {item.page} ({seen}, Zuordnung über {how}, {section}{cut}): "
        f"«{text}» ({_link(item.url, f'PDF S. {item.page}')})"
    )


def _source_dates(source: Source) -> str:
    dates = source.dates
    if source.kind != "commentary_pdf":
        return f"gültig ab {_long(dates.get('effective'))} (Stichtag der Fassung)"
    if not dates:
        return "Titel ohne erkennbare Daten"
    parts = [f"beschlossen am {_long(dates['decided'])}"] if "decided" in dates else []
    if "published_in" in dates:
        parts.append(
            f"publiziert in {dates['published_in']}"
            + (f" vom {_long(dates['published'])}" if "published" in dates else "")
        )
    if "effective" not in dates:
        parts.append("kein gültiges Datum der Gültigkeit im Titel")
    else:
        match = (
            "= Stichtag der Fassung"
            if source.effective_matches_edition
            else "WIDERSPRICHT dem Stichtag der Fassung"
        )
        parts.append(f"gültig ab {_long(dates['effective'])} ({match})")
    return " · ".join(parts)


def _render_position(item: PositionBrief, brief: Brief) -> list[str]:
    title = (item.designation or "").strip()
    title = title if len(title) <= 120 else title[:119] + "…"
    start, end = (
        _long(brief.from_edition["effective_date"]),
        _long(brief.to_edition["effective_date"]),
    )
    out = [f"## {item.bag_code} {md(title)}".rstrip(), ""]
    if item.requested != item.bag_code:
        out += [
            f"Angefragt als «{md(item.requested)}», gespeichert als Code «{md(item.code)}».",
            "",
        ]
    out += ["**Änderung**", ""]
    if item.status == "changed":
        out += [
            f"- **[Berechnet]** {_FIELDS.get(c.field, c.field)}: {md(c.from_value)} → "
            f"{md(c.to_value)} ({start} → {end})"
            for c in item.changes
        ]
    elif item.status == "added":
        out.append(
            f"- **[Berechnet]** Neu in der Fassung {end}: "
            + "; ".join(
                f"{_FIELDS.get(c.field, c.field)} {md(c.to_value)}"
                for c in item.changes
                if c.field in ("tax_points", "price_chf", "category")
            )
        )
    elif item.status == "removed":
        out.append(
            f"- **[Berechnet]** Nicht mehr in der Fassung {end}; zuvor: "
            + "; ".join(
                f"{_FIELDS.get(c.field, c.field)} {md(c.from_value)}"
                for c in item.changes
                if c.field in ("tax_points", "price_chf", "category")
            )
        )
    else:
        out.append("- **[Berechnet]** Keine Änderung in den verglichenen Feldern")
    for t in item.text_changes:
        before, after = text_excerpts(t.from_text, t.to_text)
        out.append(
            f"- **[Berechnet]** Text «{md(t.column)}» (Zelle {t.from_cell} → {t.to_cell}): "
            f"«{md(before)}» → «{md(after)}»"
        )
    if item.checks:
        out += ["", "**Abgleich mit den Dokumenten**", ""]
        for c in item.checks:
            verdict = _VERDICTS[c.status]
            if c.status == "conflict":
                verdict += f" ({c.expected.replace('->', '→')})"
            elif c.status == "to_check":
                verdict += f" (eingefrorener Schritt {c.expected.replace('->', '→')} TP)"
            stated = c.stated.replace("->", "→")
            note = f"; {md(c.detail)}" if c.detail and c.status != "confirmed" else ""
            out.append(
                f"- {_CHECK_LABELS[c.source]} ({_long(c.edition)}) S. {c.page}: {stated} "
                f"TP, {verdict}{note} ({_link(c.url, f'PDF S. {c.page}')})"
            )
    out += ["", "**Dokumentierte Begründung**", ""]
    if not item.commentary:
        out.append("- Kein Satz des Kommentars nennt die Position (Nummer oder Bezeichnung).")
    sections: dict[tuple[str, str | None], list[Evidence]] = {}
    for e in item.commentary:
        sections.setdefault((e.edition, e.section), []).append(e)
    for (edition, section), quotes in sections.items():
        out.append(
            f"- Abschnitt {section} «{md(quotes[0].section_title)}» (Kommentar zur "
            f"Fassung {_long(edition)}):"
        )
        out += [f"  - {_quote(q)}" for q in quotes]
    for e in item.content:
        out.append(
            f"- Abschnitt {e.section} «{md(e.section_title)}» beschreibt die Änderung über ihren "
            f"Inhalt («{md(', '.join(e.matched))}»), ohne die Position zu nennen:"
        )
        out.append(f"  - {_quote(e)}")
    out += ["", "**Gültigkeit**", ""]
    out.append(
        f"- **[Berechnet]** gültig ab {_long(item.valid_from)} (Stichtag der Fassung)"
        if item.valid_from
        else f"- **[Berechnet]** in der Fassung {end} nicht mehr gelistet"
    )
    for source in brief.sources:
        if source.kind == "commentary_pdf":
            out.append(f"- Kommentar zur Fassung {_long(source.edition)}: {_source_dates(source)}")
    for e in item.in_force:
        out.append(f"- Inkrafttreten laut Abschnitt {e.section}: {_quote(e)}")
    out += ["", "**Offene Punkte und Unsicherheit**", ""]
    out += [f"- {md(p)}" for p in item.open_points]
    out += [
        f"- Hinweis (Befristung oder Evaluation) **[Originaltext]**: «{md(n)}»" for n in item.notes
    ]
    if not item.open_points and not item.notes:
        out.append("- Keine offenen Punkte in den geprüften Teilen.")
    out += ["", "| Teil | Stand | Detail |", "|---|---|---|"]
    out += [f"| {_PARTS[c.part]} | {_STATES[c.status]} | {md(c.detail)} |" for c in item.coverage]
    return [*out, ""]


def _render_recorded(answers: list[dict]) -> list[str]:
    out = ["## Aufgezeichnete Modellantwort **[Aufgezeichnet]**", ""]
    if not answers:
        out.append(
            "Keine aufgezeichnete Antwort zu genau dieser Frage und Fassung. Eine neue "
            "Antwort braucht einen kostenpflichtigen Aufruf (run_question.py run) und wurde "
            "hier nicht erzeugt."
        )
    for a in answers:
        replayed = a.get("provenance") == "permitted"  # else its cited passages are withheld
        cited = md(", ".join(a["cited_passages"])) if replayed else "(nicht gezeigt)"
        out.append(
            f"Lauf vom {md(a['tag'])} (Bedingung {a['condition']}), öffentliches Protokoll "
            f"results/{md(a['record'])}: Status {md(a['status'])}, {a['claims_count']} "
            f"Aussagen, {a['missing_evidence_items']} fehlende Belege; zitiert "
            f"{cited}. Aufgezeichnet, kein neuer Lauf; die "
            "Aussagen sind Modellausgabe und hier nicht geprüft."
        )
        if a["same_manifest"] is False:
            out += [
                "",
                "Achtung: aufgezeichnet gegen ein anderes Manifest als dieses (andere "
                "Quelldateien); die zitierten Passagen können andere Texte bezeichnen.",
            ]
        elif a["same_manifest"] is None:
            out += [
                "",
                "Achtung: Das Protokoll nennt kein Manifest; ob die zitierten Passagen "
                "dieselben Texte bezeichnen, ist offen.",
            ]
        if not a["text_verified"]:
            why = {
                "permitted": "Keine lokale answer.json mit dem SHA-256 des Protokolls.",
                "locked": "Der Lauf las eine Quelle, die der eingefrorene Holdout sperrt.",
            }.get(
                a.get("provenance"),
                "Welche Quellen der Lauf las, ist im Protokoll nicht prüfbar; der eingefrorene "
                "Holdout gibt die Antwort nicht frei.",
            )
            out += ["", f"Text nicht gezeigt: {why}", ""]
            continue
        out += ["", "Aussagen der aufgezeichneten Antwort:", ""]
        out += [f"- «{md(c['text'])}» ({md(', '.join(c['citations']))})" for c in a["claims"]]
        out += ["", "Fehlende Belege laut aufgezeichneter Antwort:", ""]
        out += [f"- «{md(m)}»" for m in a["missing_evidence"]]
        out.append("")
    return out


def render(brief: Brief) -> str:
    """The brief as readable Markdown (German)."""

    start, end = (
        _long(brief.from_edition["effective_date"]),
        _long(brief.to_edition["effective_date"]),
    )
    out = [
        f"# Change Brief: {', '.join(p.bag_code for p in brief.positions)}",
        "",
        f"Fassung {start} → {end}. Ohne generatives Modell und ohne Anbieteraufruf erstellt "
        "(das e5-Modell rankt lokal); nichts wurde gebucht oder in Repository oder Datenbank "
        "geschrieben.",
        "",
        "Kennzeichnung:",
        "",
        "- **[Berechnet]**: deterministisch aus den eingefrorenen Records beider Fassungen "
        "(Fassungsvergleich, ADR-023 und ADR-024).",
        "- **[Amtlich geprüft]**: Wert auf der genannten Seite der amtlichen Liste oder "
        "Änderung, maschinell mit dem berechneten Wert abgeglichen.",
        "- **[Originaltext]**: wörtlich aus dem BAG-Kommentar, auf der genannten Seite des "
        "hash-geprüften PDFs gefunden; zugeordnet über Positionsnummer oder Bezeichnung, ohne "
        "Modell. Eine Nennung ist kein Beleg dafür, dass der Satz die Änderung begründet.",
        "- **[Offline-Suche]**: frische Rangfolge der Kommentarpassagen, keine Antwort erzeugt.",
        "- **[Aufgezeichnet]**: Ausgabe eines früheren Modelllaufs, unverändert; kein neuer "
        "Lauf, Aussagen nicht geprüft.",
        "- Stand «gefunden»: wörtlicher Text aus dem eigenen Abschnitt der Position; ob er "
        "die Änderung begründet, beurteilt der Leser.",
        "",
        "## Quellen",
        "",
        "| Rolle | Fassung | Datei (SHA-256) | Daten | Link |",
        "|---|---|---|---|---|",
    ]
    out += [
        f"| {_SOURCE_LABELS[s.kind]} | {_long(s.edition)} | {md(Path(s.path).name)} "
        f"({s.sha256[:12]}…) | {_source_dates(s)} | {_link(s.url, 'BAG-Download')} |"
        for s in brief.sources
    ]
    out.append("")
    for item in brief.positions:
        out += _render_position(item, brief)
    out += ["## Frische Offline-Suche **[Offline-Suche]**", ""]
    r = brief.retrieval
    if r is None:
        out.append("Nicht ausgeführt: Keine Fassung nach der früheren hat einen Kommentar.")
    else:
        out += [
            f"Frage (aus der Auswahl erzeugt): «{md(r['question'])}» (SHA-256 "
            f"{r['question_sha256'][:12]}…). Bedingung {r['condition']} ({r['method']}, Top "
            f"{r['k']}), Fassung(en) {', '.join(r['editions'])}, Modell "
            f"{md(r['embedder'].get('model'))}; nichts gesendet.",
            "",
        ]
        if not r["complete"]:
            out += [
                f"Die Fassung(en) enthalten nur {len(r['passages'])} Passagen; "
                f"run_question.py prepare würde {r['condition']} hier ablehnen.",
                "",
            ]
        out += [
            "| Rang | Passage | Seite | Abschnitt | im Brief zitiert | Link |",
            "|---|---|---|---|---|---|",
        ]
        out += [
            f"| {p['rank']} | {p['passage_id']} | {p['page']} | {md(p['section'])} | "
            f"{'ja' if p['linked'] else 'nein'} | "
            f"{_link(p['url'], 'PDF S. ' + str(p['page']))} |"
            for p in r["passages"]
        ]
    out += ["", *_render_recorded(brief.recorded_answers)]
    s = brief.scope
    out += [
        "",
        "## Umfang und Grenzen",
        "",
        f"- Verglichene Felder: {', '.join(s['compared_fields'])}; als Text verglichen: "
        f"{len(s['text_columns'])} Spalten (Abdeckung {s['text_coverage']}); "
        f"{s['columns_not_compared']} weitere Spalten nicht verglichen.",
        "- Zuordnung zwischen Kommentar und Position: wörtliche Positionsnummer (NNNN.NN) "
        f"oder Bezeichnung (mindestens {_MIN_DESIGNATION} Zeichen). Sätze, die die Position "
        "nur umschreiben, werden nicht zugeordnet; eine Nennung belegt keine Begründung.",
        "- Begründung und Inkrafttreten gelten als belegt nur aus einem eigenen Abschnitt der "
        "Position (der Abschnittstitel nennt die Nummer); sonst sind sie zu prüfen.",
        "- Links: die BAG-Download-Adresse aus dem Manifest mit #page=N (je nach "
        "PDF-Betrachter). Die lokalen Dateien stimmen mit dem SHA-256 des Manifests überein; "
        "ob der BAG-Server heute dieselbe Datei liefert, prüft der Brief offline nicht.",
        "",
    ]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="change_brief.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--position", dest="positions", action="append", required=True)
    parser.add_argument("--from", dest="start", type=date.fromisoformat, required=True)
    parser.add_argument("--to", dest="end", type=date.fromisoformat, required=True)
    parser.add_argument("--manifest", type=Path, default=REPO / "data/manifests/bag-al.json")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)
    try:
        result = build(args.manifest, args.positions, args.start, args.end)
    except BriefInputError as exc:
        print(f"invalid input: {exc}", file=sys.stderr)
        return EXIT_INPUT
    except (BriefRefused, holdout.HoldoutError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    text = (
        json.dumps(asdict(result), ensure_ascii=False, indent=1)
        if args.format == "json"
        else render(result)
    )
    _emit(text + "\n")
    return EXIT_OK


def _emit(text: str) -> None:
    """Write the brief as UTF-8. A character UTF-8 cannot encode (a lone surrogate a recorded
    answer may hold) is written as its backslash escape instead of ending the output."""

    sys.stdout.flush()
    data = text.encode("utf-8", "backslashreplace")
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is None:  # a text-only stream, such as a test's capture
        sys.stdout.write(data.decode("utf-8"))
    else:
        buffer.write(data)
        buffer.flush()


if __name__ == "__main__":
    raise SystemExit(main())
