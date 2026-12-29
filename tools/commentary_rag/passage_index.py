"""Z1: an incremental, revision-aware passage index over the BAG Analysenliste documents.

The index lives in PostgreSQL with pgvector, in its own schema (``passage_index`` by default)
that this module creates; it touches neither db/schema.sql nor the tariff tables. The same code
runs on one SQLite file, so the pilot's offline tests exercise every rule without a server.

* A **document** is one set of verified bytes, keyed by SHA-256, with its BAG URL, role
  (:data:`ROLES`), edition, effective dates, publication date (when a primary source states one,
  the document's title page or the publisher's page that lists it, as the dates file
  :class:`IndexDates` and a page record it pins show it) and the time the index first recorded
  it. New bytes at a URL already indexed are a correction: URL revision N + 1, superseding the
  bytes before. Byte-identical bytes are a duplicate and change nothing; the same bytes with
  another publication date refuse the ingest (a changed date needs a new index). A document of
  a supporting role (:data:`SUPPORTING_ROLES`, the handbook) belongs to no edition: it is filed
  under its own label and the effective dates the dates file states for it.
* A **passage** is one page-bounded piece of a document, cut by the commentary parser of
  corpus.py, or for the handbook by handbook_passages.py. Its key is a content address (document
  hash prefix, page, section, piece number and a hash prefix of the indexed text), so a row is
  written once and never updated. The exact position codes it names (``NNNN.NN``) are stored as
  their own field.
* An **embedding** is keyed by (hash of the embedded text, model): unchanged text is never
  embedded twice, across documents and revisions.
* A **revision** is a snapshot, the set of documents and passages a search sees. An ingest
  publishes a new one only when the snapshot changes, in one short transaction under a lock
  (an advisory lock on PostgreSQL, a write lock on SQLite), and only when every passage has its
  embedding; a failure leaves the published revisions untouched. Citations name
  (revision, passage_key) and stay resolvable: an old one returns its old text with the note
  «ersetzt in Revision N».

Locked evaluation sources: :meth:`PassageIndex.ingest` skips, without reading, every source an
:class:`ExclusionList` marks as test or sealed (by document hash, by section, or by effective
date from ``sealed_from``), and withdraws a source that became locked. Only
:meth:`PassageIndex.ingest_locked`, given a frozen settings file equal to the development
snapshot's settings, indexes locked sources, into a separate evaluation revision that records the
file's hash; the development pointer never moves there.

Ranking happens in the application, over the candidates the database selects by revision,
edition, role, validity and, when asked, publication and recording date: BM25 and e5 dense cosine through :class:`retrieval.Retriever` (the
in-memory pilot's own code), fused by RRF, ties broken by the passage locator, optionally
re-scored by a cross-encoder on the top N. Vectors are stored as float32, pgvector's precision.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
from array import array
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from itertools import pairwise
from pathlib import Path
from typing import Annotated, Any, Literal, Protocol

import psycopg
from psycopg.rows import dict_row
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)

import corpus
import handbook_passages
import holdout
import retrieval
from tarifhub_ingest.ingestion import manifest as manifest_io

DEFAULT_SCHEMA = "passage_index"
# Which stored documents a read may select (document SHA-256, edition, effective dates), decided
# from the document table alone: the product passes its holdout lock (holdout.Lock.admits)
Permitted = Callable[[str, str, Sequence[str]], bool]
ROLES = (
    "kommentar",
    "änderung",
    "gesamtliste_pdf",
    "gesamtliste_xlsx",
    "handbuch",
    "faktenblatt",
    "rundschreiben",
    "vorpublikation",
)
_KIND_ROLES = {
    "commentary_pdf": "kommentar",
    "amendment_pdf": "änderung",
    "full_list_pdf": "gesamtliste_pdf",
    "full_list_xlsx": "gesamtliste_xlsx",
    "handbook_pdf": "handbuch",
}
# roles with a parser here: the commentary parser (corpus.py) and the handbook cut
# (handbook_passages.py); ingest admits a role only for the document kind that maps to it
_PARSED_ROLES = frozenset({"kommentar", "handbuch"})
# roles of documents that belong to no edition: filed under their own label (it begins with a
# letter, so it never equals an edition date) and the effective dates the dates file states
SUPPORTING_ROLES = frozenset({"handbuch"})
NOT_MACHINE_READABLE = "nicht maschinell lesbar"
LOCKED_PAGE = "locked by the exclusion list"
NO_PASSAGE = "no passage"
# the reasons a page yields no passage, each a fixed code: a page row never holds a document's
# words (the parser's reason for a heading without text names the heading; the row keeps the code)
_PAGE_CODES = (
    corpus.FRONT_MATTER,
    corpus.TABLE_OF_CONTENTS,
    corpus.NO_TEXT,
    corpus.HEADING_ONLY,
)
KINDS = ("development", "evaluation")

_CODE = re.compile(r"(?<![\d.])\d{4}\.\d{2}(?!\.?\d)")
_SCHEMA_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
_MAX_JSON_BYTES = 1024 * 1024
_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)
_Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
_IsoDate = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]


class PassageIndexError(ValueError):
    """The index refuses: every problem is listed, and nothing was published."""

    def __init__(self, problems: Sequence[str]) -> None:
        self.problems = tuple(problems)
        super().__init__(
            "passage index refused:\n" + "\n".join(f"- {p}" for p in problems)
        )


class QueryTooLong(PassageIndexError):
    """A query over the embedding model's input limit: refused, never truncated."""


def position_codes(text: str) -> tuple[str, ...]:
    """The exact AL position codes (``NNNN.NN``) named in ``text``, sorted, each once."""

    return tuple(sorted(set(_CODE.findall(text))))


def _digest(value: object) -> str:
    canonical = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# --- inputs -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Source:
    """One document to index: its manifest entry (path and pinned hash) and what it is.

    ``edition`` is the edition date, or a commentary source ID such as ``2023-01-01-urgent``, or
    for a supporting document (the handbook) the label the dates file files it under; validity
    starts at the first of ``effective_dates``. ``title`` is the title a commentary source
    manifest or the dates file declares (checked against page 1); ``publication_date`` stays None
    unless a primary source states it (:func:`with_dates`). ``publication_source`` and
    ``validity_source`` say where a stated date is printed; ingest checks a title page's quote on
    page 1, and a publisher's page entry against ``page_record`` (the record the dates file pins,
    with ``page_record_sha256``, read again) and by the size it prints against the verified bytes.
    """

    root: Path
    document: manifest_io.ManifestDocument
    role: str
    edition: str
    effective_dates: tuple[str, ...]
    title: str | None = None
    publication_date: str | None = None
    publication_source: DateSource | PageSource | None = None
    validity_source: DateSource | None = None
    page_record: Path | None = None
    page_record_sha256: str | None = None

    @property
    def sha256(self) -> str:
        """The pinned SHA-256 of the document's bytes."""

        return self.document.sha256

    @property
    def source_url(self) -> str | None:
        """The BAG download URL: the identity a correction shares with the bytes it replaces."""

        return self.document.source_url

    @property
    def valid_from(self) -> str:
        """The first effective date."""

        return self.effective_dates[0]


def sources_from_manifest(
    manifest_path: Path, *, kinds: Sequence[str] = ("commentary_pdf",)
) -> list[Source]:
    """The documents of ``kinds`` in an AL manifest or a commentary-source manifest, by date.

    Parses the manifest with the existing strict loaders (ingestion's manifest schema, or
    corpus.py's commentary-source schema) and reads no document: bytes are read and verified
    only when a source is ingested, so a locked source listed here is never opened.
    """

    path = Path(manifest_path)
    if _manifest_kind(path) == corpus.SOURCES_KIND:
        try:
            listed, root = corpus._load_sources(path)
        except corpus.CorpusError as exc:
            raise PassageIndexError(list(exc.problems)) from None
        found = [
            Source(
                root,
                s.document,
                "kommentar",
                s.source_id,
                tuple(s.effective_dates),
                s.title,
            )
            for s in listed
            if corpus.COMMENTARY_KIND in kinds
        ]
    else:
        try:
            manifest, root = manifest_io._load(path)
        except manifest_io.ManifestError as exc:
            raise PassageIndexError(list(exc.problems)) from None
        return sources_from_parsed(manifest, root, kinds=kinds)
    return sorted(
        found, key=lambda s: (s.valid_from, s.edition, s.role, s.document.path)
    )


def effective_on(
    edition: str,
    document: manifest_io.ManifestDocument,
    effective: Callable[[str], tuple[str, ...] | None] | None = None,
) -> tuple[str, ...]:
    """The dates an AL manifest entry is effective on: its edition's first, then, for a commentary,
    every other date it is effective on, so the lock judges a commentary effective in a later
    edition by each of its dates. Those dates are what ``effective`` (the product's lock,
    holdout.Lock.effective: the verified intake record) states for its SHA-256; without it, what
    the title its entry declares states (holdout.effective_dates; none when they cannot be read)."""
    if document.kind != "commentary_pdf":
        return (edition,)
    if effective is not None:
        stated = effective(document.sha256) or ()
    else:
        stated = holdout.effective_dates(document.title) or ()
    return (edition, *sorted(set(stated) - {edition}))


def sources_from_parsed(
    manifest: object,
    root: Path,
    *,
    kinds: Sequence[str] = ("commentary_pdf",),
    effective: Callable[[str], tuple[str, ...] | None] | None = None,
) -> list[Source]:
    """The documents of ``kinds`` in an AL manifest already parsed (``manifest`` as the
    ingestion's loader returns it, ``root`` its repository root), by date, each with every date
    it is effective on (:func:`effective_on`; ``effective``, the product's lock, gives a
    commentary's dates from its verified intake record): what :func:`sources_from_manifest` lists
    for an AL manifest, built from a parse a caller approved (holdout.Approved) instead of the
    file read again. Reads no document."""

    found = [
        Source(
            root,
            d,
            _KIND_ROLES[d.kind],
            e.effective_date.isoformat(),
            effective_on(e.effective_date.isoformat(), d, effective),
        )
        for e in manifest.editions
        for d in e.documents
        if d.kind in kinds
    ]
    return sorted(
        found, key=lambda s: (s.valid_from, s.edition, s.role, s.document.path)
    )


# --- the dates no manifest states ---------------------------------------------------------------

INDEX_DATES_KIND = "index_dates"
_GERMAN_MONTHS = (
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
_GERMAN_DATE = re.compile(r"\b(\d{1,2})\. (" + "|".join(_GERMAN_MONTHS) + r") (\d{4})\b")
_Label = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9.-]{0,63}$")]


def _printed_dates(quote: str) -> list[str]:
    """The ISO dates a German quote prints (``1. Juli 2026``), in order."""

    found = []
    for day, month, year in _GERMAN_DATE.findall(corpus.normalize(quote)):
        try:
            found.append(date(int(year), _GERMAN_MONTHS.index(month) + 1, int(day)).isoformat())
        except ValueError:
            found.append(f"{day}. {month} {year} (no such day)")
    return found


def _calendar_date(value: str) -> str:
    date.fromisoformat(value)  # a pattern-valid string can still name no day (2026-02-30)
    return value


class DateSource(BaseModel):
    """Where a stated date is printed: a verbatim quote of the document's own dated title page,
    which ingest finds on page 1 of the verified bytes or refuses."""

    model_config = _STRICT

    kind: Literal["title_page"]
    quote: Annotated[str, StringConstraints(min_length=1, max_length=300)]


_Url = Annotated[str, StringConstraints(pattern=r"^https://\S+$", max_length=500)]
_Timestamp = Annotated[
    str, StringConstraints(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
]
# a file size as the publisher's page prints it: kB of 1000 bytes, two decimals
_PrintedSize = Annotated[str, StringConstraints(pattern=r"^[0-9]{1,7}\.[0-9]{2} kB$")]
# a page record lies beside the dates file and is named without a folder
_RecordFile = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9.-]{0,99}\.json$")]
_DOCUMENT_ID = re.compile(r"/dam/de/sd-web/([^/]+)/")


def printed_size_fits(size: str, length: int) -> bool:
    """Whether a size the publisher's page prints (``235.86 kB``: kB of 1000 bytes, two decimals)
    is ``length`` bytes rounded to 10 bytes, either way at an exact half: the tie between a page
    entry and the verified bytes. Integer arithmetic, so no float rounding decides it."""

    found = re.fullmatch(r"([0-9]{1,7})\.([0-9]{2}) kB", size)
    if found is None:
        return False
    tens = int(found.group(1)) * 100 + int(found.group(2))
    return abs(tens * 10 - length) <= 5


def _page_date_problems(source: Source, length: int) -> list[str]:
    """Why ingest refuses a source's date from the publisher's page: its pinned page record,
    read again, must hold its entry, and the size the page prints must fit the verified bytes."""

    stated, label = source.publication_source, source.document.path
    if source.page_record is None or source.page_record_sha256 is None:
        return [
            f"{label}: a date from the publisher's page needs its pinned page record "
            "(a source from with_dates or supporting_sources)"
        ]
    where = f"{label}: page record {source.page_record.name}"
    try:
        record, digest = _load_json_model(source.page_record, PageRecord, where)
    except PassageIndexError as exc:
        return list(exc.problems)
    if digest != source.page_record_sha256:
        return [f"{where}: its SHA-256 is {digest}, the dates file pins {source.page_record_sha256}"]
    problem = _page_entry_problem(record, stated, where)
    if problem:
        return [problem]
    if not printed_size_fits(stated.size, length):
        return [
            f"{label}: the publisher's page prints a size that is not of these bytes "
            f"({stated.size} for {length} bytes)"
        ]
    return []


def _one_printed_date(value: str) -> str | None:
    """The ISO date of a text that is one German date and nothing else (``24. Juni 2026``)."""

    if not _GERMAN_DATE.fullmatch(corpus.normalize(value)):
        return None
    found = _printed_dates(value)
    return found[0] if len(found) == 1 and "(" not in found[0] else None


class PageSource(BaseModel):
    """Where a stated publication date is printed: the publisher's page that lists the document,
    as one archived capture of it shows it. A page record beside the dates file (``record``, pinned
    by its SHA-256 in ``page_records``) must hold the same entry, and ingest ties the printed size
    to the verified bytes; the page is admitted for publication dates only."""

    model_config = _STRICT

    kind: Literal["publisher_page"]
    record: _RecordFile
    page_url: _Url
    capture_url: _Url
    captured_at: _Timestamp
    document_url: _Url
    printed: Annotated[str, StringConstraints(min_length=1, max_length=40)]
    size: _PrintedSize


class PageEntry(BaseModel):
    """One document as the publisher's page lists it: its link, title, format, size and date as
    printed (a page record holds these and nothing else of the page)."""

    model_config = _STRICT

    document_id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
    url: _Url
    title: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    format: Annotated[str, StringConstraints(min_length=1, max_length=20)]
    size: _PrintedSize
    date: Annotated[str, StringConstraints(min_length=1, max_length=40)]

    @model_validator(mode="after")
    def _listed(self) -> PageEntry:
        """The link names the document id, and the date is one German date."""

        found = _DOCUMENT_ID.search(self.url)
        if found is None or found.group(1) != self.document_id:
            raise ValueError(f"the link does not hold the document id {self.document_id}")
        if _one_printed_date(self.date) is None:
            raise ValueError("the date must be one German date as printed (24. Juni 2026)")
        return self


class PageFetch(BaseModel):
    """How the capture was fetched: the unmodified bytes (``id_``), their SHA-256 as served
    (with their content encoding) and decoded, so a reader can repeat the extraction."""

    model_config = _STRICT

    url: _Url
    form: Literal["id_"]
    retrieved_on: _IsoDate
    content_encoding: Annotated[str, StringConstraints(max_length=20)] | None
    body_bytes: Annotated[int, Field(gt=0)]
    body_sha256: _Sha256
    html_bytes: Annotated[int, Field(gt=0)]
    html_sha256: _Sha256


class PageRecord(BaseModel):
    """A committed record of the entries one capture of the publisher's page shows (``kind``
    publisher_page_record, version 1): the page, the capture and its timestamp, how it was
    fetched, the extraction rule, and the entries of the indexed documents, nothing else."""

    model_config = _STRICT

    kind: Literal["publisher_page_record"]
    version: Literal[1]
    note: str | None = None
    page_url: _Url
    capture_url: _Url
    captured_at: _Timestamp
    fetched: PageFetch
    extraction: Annotated[str, StringConstraints(min_length=1, max_length=2000)]
    entries: Annotated[tuple[PageEntry, ...], Field(min_length=1)]

    @field_validator("version", mode="before")
    @classmethod
    def _integer_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("must be the integer 1")
        return value

    @model_validator(mode="after")
    def _unique(self) -> PageRecord:
        """One entry per link and per document id."""

        for name in ("url", "document_id"):
            values = [getattr(e, name) for e in self.entries]
            if len(set(values)) != len(values):
                raise ValueError(f"two entries name the same {name}")
        return self

    def entry(self, url: str) -> PageEntry | None:
        """The entry whose link is ``url``, or None."""

        return next((e for e in self.entries if e.url == url), None)


class PagePin(BaseModel):
    """A page record the dates file relies on, pinned by the SHA-256 of its bytes."""

    model_config = _STRICT

    file: _RecordFile
    sha256: _Sha256


class DocumentDates(BaseModel):
    """What the index takes for one document that its manifest entry does not state.

    ``publication_date`` comes from a primary source only (``publication_date_source``: the
    document's own dated title page, or the publisher's page that lists it, as a pinned page
    record shows it), never from an effective date or a file time; without one it is null and
    ``checked`` says what was looked at. A document that belongs to no edition (the handbook)
    also needs the label, effective dates and title the index files it under, and the place on
    its title page where its first effective date is printed.
    """

    model_config = _STRICT

    path: str
    sha256: _Sha256
    publication_date: _IsoDate | None
    publication_date_source: (
        Annotated[DateSource | PageSource, Field(discriminator="kind")] | None
    )
    checked: Annotated[str, StringConstraints(min_length=1, max_length=500)] | None = None
    edition: _Label | None = None
    effective_dates: tuple[_IsoDate, ...] | None = None
    effective_dates_source: DateSource | None = None
    title: Annotated[str, StringConstraints(min_length=1, max_length=1000)] | None = None

    @model_validator(mode="after")
    def _sourced(self) -> DocumentDates:
        """Every date with its source, and the source printing exactly that date."""

        if (self.publication_date is None) != (self.publication_date_source is None):
            raise ValueError("a publication date and its source come together, or neither")
        if self.publication_date is None and self.checked is None:
            raise ValueError("a null publication date says what was checked")
        if self.publication_date is not None:
            _calendar_date(self.publication_date)
            stated = self.publication_date_source
            if stated.kind == "title_page":
                if _printed_dates(stated.quote) != [self.publication_date]:
                    raise ValueError("the quote must print the publication date, and no other")
            elif _one_printed_date(stated.printed) != self.publication_date:
                raise ValueError(
                    "the page's printed date must be the publication date, and nothing else"
                )
        filed = (self.edition, self.effective_dates, self.effective_dates_source, self.title)
        if any(v is None for v in filed) and any(v is not None for v in filed):
            raise ValueError(
                "edition, effective dates, their source and title come together, or none"
            )
        if self.effective_dates is not None:
            dates = [_calendar_date(d) for d in self.effective_dates]
            if not dates or dates != sorted(set(dates)):
                raise ValueError("effective dates: at least one, strictly increasing")
            if _printed_dates(self.effective_dates_source.quote) != dates[:1]:
                raise ValueError("the quote must print the first effective date, and no other")
        return self


class IndexDates(BaseModel):
    """The dates file (``kind`` index_dates, version 1): one entry per document the index takes,
    and the page records (beside it) that its page-sourced dates rely on, each pinned by hash."""

    model_config = _STRICT

    kind: Literal["index_dates"]
    version: Literal[1]
    note: str | None = None
    page_records: tuple[PagePin, ...] = ()
    documents: tuple[DocumentDates, ...]
    # the folder load_index_dates read the file from, after checking every page record it pins;
    # None for a file parsed past the loader, whose page-sourced dates no source takes
    _directory: Path | None = PrivateAttr(default=None)

    @field_validator("version", mode="before")
    @classmethod
    def _integer_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("must be the integer 1")
        return value

    @model_validator(mode="after")
    def _unique(self) -> IndexDates:
        """One entry per document hash and per path; every page record named is pinned once."""

        for name in ("sha256", "path"):
            values = [getattr(d, name) for d in self.documents]
            if len(set(values)) != len(values):
                raise ValueError(f"two entries name the same {name}")
        pinned = [p.file for p in self.page_records]
        if len(set(pinned)) != len(pinned):
            raise ValueError("two pins name the same page record")
        for d in self.documents:
            stated = d.publication_date_source
            if isinstance(stated, PageSource) and stated.record not in pinned:
                raise ValueError(
                    f"{d.path}: its page record {stated.record} is not pinned in page_records"
                )
        return self

    def entry(self, sha256: str) -> DocumentDates | None:
        """The entry of a document hash, or None."""

        return next((d for d in self.documents if d.sha256 == sha256), None)


def load_index_dates(path: Path) -> IndexDates:
    """Read the dates file strictly, with every page record it pins (beside it, each checked
    against its pinned SHA-256); a date from the publisher's page is admitted only when its
    record holds the same entry: capture, document link, date and size as printed. A missing or
    malformed file, or any difference, refuses (fails closed)."""

    path = Path(path)
    dates = _load_json_model(path, IndexDates, "dates file")[0]
    records: dict[str, PageRecord] = {}
    problems: list[str] = []
    for pin in dates.page_records:
        try:
            record, digest = _load_json_model(
                path.parent / pin.file, PageRecord, f"page record {pin.file}"
            )
        except PassageIndexError as exc:
            problems += exc.problems
            continue
        if digest != pin.sha256:
            problems.append(
                f"page record {pin.file}: its SHA-256 is {digest}, the dates file pins {pin.sha256}"
            )
            continue
        records[pin.file] = record
    for d in dates.documents:
        stated = d.publication_date_source
        if not isinstance(stated, PageSource) or stated.record not in records:
            continue  # a pin that failed is reported above
        problem = _page_entry_problem(
            records[stated.record], stated, f"{d.path}: page record {stated.record}"
        )
        if problem:
            problems.append(problem)
    if problems:
        raise PassageIndexError(problems)
    dates._directory = path.parent
    return dates


def _page_entry_problem(record: PageRecord, stated: PageSource, where: str) -> str | None:
    """Why a page record does not hold a page-sourced date's entry, or None: the same capture,
    an entry for the document's link, and the same date and size as printed."""

    listed = record.entry(stated.document_url)
    if (record.page_url, record.capture_url, record.captured_at) != (
        stated.page_url,
        stated.capture_url,
        stated.captured_at,
    ):
        return f"{where} is of another capture than the dates file names"
    if listed is None:
        return f"{where} holds no entry for {stated.document_url}"
    if listed.date != stated.printed:
        return f"{where} prints another date for it: {listed.date}"
    if listed.size != stated.size:
        return f"{where} prints another size for it: {listed.size}"
    return None


def _page_record_of(
    dates: IndexDates, entry: DocumentDates
) -> tuple[Path | None, str | None, str | None]:
    """The page record a page-sourced date relies on (its path and pinned SHA-256), or why no
    source may take the date: the dates file was not read with :func:`load_index_dates`."""

    stated = entry.publication_date_source
    if not isinstance(stated, PageSource):
        return None, None, None
    if dates._directory is None:
        return None, None, (
            f"{entry.path}: a date from the publisher's page is admitted only from a dates file "
            "read with load_index_dates, which checks its page record"
        )
    pin = next(p for p in dates.page_records if p.file == stated.record)
    return dates._directory / pin.file, pin.sha256, None


def _elsewhere_on_the_page(entry: DocumentDates, source_url: str | None) -> str | None:
    """Why a page-sourced date is not this document's: the page lists another link."""

    stated = entry.publication_date_source
    if isinstance(stated, PageSource) and stated.document_url != source_url:
        return (
            f"{entry.path}: the publisher's page lists it at another link "
            f"({stated.document_url}) than its manifest URL ({source_url})"
        )
    return None


def with_dates(sources: Sequence[Source], dates: IndexDates) -> list[Source]:
    """``sources`` with the publication date (and where it is printed) the dates file states.

    Every source needs the entry of its SHA-256 at its own path, so no date is guessed: a source
    the file does not cover refuses. Only a supporting document may carry a filing label there.
    A date from the publisher's page must be the page's entry of the source's manifest URL.
    """

    problems, out = [], []
    for s in sources:
        entry = dates.entry(s.sha256)
        if entry is None:
            problems.append(f"{s.document.path}: no entry in the dates file")
        elif entry.path != s.document.path:
            problems.append(f"{s.document.path}: the dates file names it at {entry.path}")
        elif elsewhere := _elsewhere_on_the_page(entry, s.source_url):
            problems.append(elsewhere)
        elif entry.edition is not None and s.role not in SUPPORTING_ROLES:
            problems.append(
                f"{s.document.path}: the dates file files a document of an edition under "
                f"{entry.edition}"
            )
        elif (pinned := _page_record_of(dates, entry))[2]:
            problems.append(pinned[2])
        else:
            out.append(
                replace(
                    s,
                    publication_date=entry.publication_date,
                    publication_source=entry.publication_date_source,
                    page_record=pinned[0],
                    page_record_sha256=pinned[1],
                )
            )
    if problems:
        raise PassageIndexError(problems)
    return out


def supporting_sources(
    manifest_path: Path, dates: IndexDates, *, kinds: Sequence[str] = ("handbook_pdf",)
) -> list[Source]:
    """The supporting documents of ``kinds`` an AL manifest lists (the handbook: documents of no
    edition), each filed under the label, effective dates and title the dates file states for it,
    with its publication date. Reads no document; a document without such an entry refuses."""

    try:
        manifest, root = manifest_io._load(Path(manifest_path))
    except manifest_io.ManifestError as exc:
        raise PassageIndexError(list(exc.problems)) from None
    problems, found = [], []
    for d in manifest.supporting_documents:
        if d.kind not in kinds:
            continue
        role, entry = _KIND_ROLES.get(d.kind), dates.entry(d.sha256)
        if role not in SUPPORTING_ROLES:
            problems.append(f"{d.path}: a {d.kind} is not a document of a supporting role")
        elif entry is None or entry.edition is None:
            problems.append(
                f"{d.path}: the dates file states no label, effective dates and title for it"
            )
        elif entry.path != d.path:
            problems.append(f"{d.path}: the dates file names it at {entry.path}")
        elif elsewhere := _elsewhere_on_the_page(entry, d.source_url):
            problems.append(elsewhere)
        elif (pinned := _page_record_of(dates, entry))[2]:
            problems.append(pinned[2])
        else:
            found.append(
                Source(
                    root,
                    d,
                    role,
                    entry.edition,
                    tuple(entry.effective_dates),
                    entry.title,
                    entry.publication_date,
                    entry.publication_date_source,
                    entry.effective_dates_source,
                    page_record=pinned[0],
                    page_record_sha256=pinned[1],
                )
            )
    if problems:
        raise PassageIndexError(problems)
    return sorted(found, key=lambda s: (s.valid_from, s.edition, s.role, s.document.path))


def _manifest_kind(path: Path) -> object:
    try:
        with open(path, "rb") as handle:
            data = json.loads(handle.read(_MAX_JSON_BYTES + 1))
    except (OSError, ValueError, RecursionError) as exc:
        raise PassageIndexError([f"{path}: {type(exc).__name__}"]) from None
    return data.get("kind") if isinstance(data, dict) else None


class Exclusion(BaseModel):
    """One locked source: a whole document, or only the listed sections and pages of it.

    A section covers its subsections (``4`` covers ``4.1``). Pages lock every passage on them
    whatever its section, which guards against a section assigned differently upstream.
    """

    model_config = _STRICT

    document_sha256: _Sha256
    reason: Literal["test", "sealed"]
    sections: tuple[str, ...] | None = None
    pages: tuple[int, ...] | None = None
    note: str | None = None

    @property
    def whole(self) -> bool:
        """Whether the exclusion locks the whole document."""

        return self.sections is None and self.pages is None


class ExclusionList(BaseModel):
    """The locked evaluation sources a development snapshot must not contain.

    The family split marks sources as test or sealed; ``sealed_from`` seals, in addition, every
    source with an effective date on or after it. ``status`` says whether the list is the frozen
    split or a provisional stand-in for it.
    """

    model_config = _STRICT

    version: Literal[1]
    status: Literal["provisional", "frozen"]
    sealed_from: _IsoDate | None = None
    excluded: tuple[Exclusion, ...] = ()
    split_sha256: _Sha256 | None = None
    note: str | None = None

    @field_validator("version", mode="before")
    @classmethod
    def _integer_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("must be the integer 1")
        return value

    def sha256(self) -> str:
        """A hash of the list's content (canonical JSON), recorded with every revision."""

        return _digest(self.model_dump(mode="json"))

    def lock(self, sha256: str, effective_dates: Sequence[str]) -> Exclusion | None:
        """The exclusion that locks a whole document, or None (section locks are separate)."""

        if self.sealed_from is not None and max(effective_dates) >= self.sealed_from:
            return Exclusion(
                document_sha256=sha256, reason="sealed", note="sealed_from"
            )
        return next(
            (e for e in self.excluded if e.document_sha256 == sha256 and e.whole), None
        )

    def parts_of(self, sha256: str) -> dict[str, list]:
        """The sections and pages locked within a document (sorted), for a partial lock."""

        entries = [
            e for e in self.excluded if e.document_sha256 == sha256 and not e.whole
        ]
        return {
            "sections": sorted({s for e in entries for s in e.sections or ()}),
            "pages": sorted({p for e in entries for p in e.pages or ()}),
        }

    def reason_for(self, sha256: str) -> str | None:
        """The reason of the first entry naming a document, whole or partial."""

        return next(
            (e.reason for e in self.excluded if e.document_sha256 == sha256), None
        )


def load_exclusions(path: Path) -> ExclusionList:
    """Read an exclusion list strictly; a missing or malformed file refuses (fails closed)."""

    return _load_json_model(Path(path), ExclusionList, "exclusion list")[0]


def exclusions_from_split(split_path: Path, sources: Sequence[Source]) -> ExclusionList:
    """The exclusion list a frozen family split (split.json, version 1) implies for ``sources``.

    Every family the split marks ``test`` locks its sections (``edition|2.5 Heading``) and its
    pages (``edition p.N``) in the commentary source of that edition; the reserved sealed-2027
    slot becomes ``sealed_from`` 2027-01-01. A test section without a number, or an edition
    without a commentary among ``sources``, refuses: the list never silently locks less than
    the split. The list records the split's SHA-256.
    """

    path = Path(split_path)
    try:
        data = path.read_bytes()
        split = json.loads(data)
    except (OSError, ValueError) as exc:
        raise PassageIndexError([f"split {path}: {type(exc).__name__}"]) from None
    if split.get("split") != "tarifhub-shared-split" or split.get("version") != 1:
        raise PassageIndexError(
            [f"split {path}: not a tarifhub-shared-split of version 1"]
        )
    commentaries = {s.edition: s for s in sources if s.role == "kommentar"}
    problems: list[str] = []
    entries: list[Exclusion] = []
    for family in split["families"]:
        if family["role"] != "test":
            continue
        sections: dict[str, set[str]] = {}
        pages: dict[str, set[int]] = {}
        for key in family["sections"]:
            edition, _, heading = key.partition("|")
            number = re.match(r"(\d+(?:\.\d+)*)\.?(?:\s|$)", heading)
            if number is None:
                problems.append(
                    f"{family['family_id']}: a test section without a number"
                )
                continue
            sections.setdefault(edition, set()).add(number[1])
        for key in family["pages"]:
            found = re.fullmatch(r"(\S+) p\.(\d+)", key)
            if found is None:
                problems.append(f"{family['family_id']}: a page key in an unknown form")
                continue
            pages.setdefault(found[1], set()).add(int(found[2]))
        for edition in sorted(set(sections) | set(pages)):
            if edition not in commentaries:
                problems.append(
                    f"{family['family_id']}: no commentary source for {edition}"
                )
                continue
            entries.append(
                Exclusion(
                    document_sha256=commentaries[edition].sha256,
                    reason="test",
                    sections=tuple(sorted(sections.get(edition, ()))) or None,
                    pages=tuple(sorted(pages.get(edition, ()))) or None,
                    note=family["family_id"],
                )
            )
    if problems:
        raise PassageIndexError(problems)
    sealed = any(
        slot.get("slot") == "sealed-2027" for slot in split.get("reserved", ())
    )
    return ExclusionList(
        version=1,
        status="frozen",
        sealed_from="2027-01-01" if sealed else None,
        excluded=tuple(entries),
        split_sha256=hashlib.sha256(data).hexdigest(),
        note=f"derived from {path.name}: the sections and pages of every test family",
    )


class IndexSettings(BaseModel):
    """What determines a revision's passages, vectors and ranking; its hash goes with each one.

    Ranking runs through retrieval.py, so the BM25 and RRF constants must be retrieval.py's.
    """

    model_config = _STRICT

    parser: str
    chunker: str
    token_budget: int
    embedding_model: str
    model_limit: int
    bm25_k1: float = retrieval.BM25_K1
    bm25_b: float = retrieval.BM25_B
    rrf_k: int = retrieval.RRF_K
    reranker: str | None = None
    rerank_top_n: int = 20

    @model_validator(mode="after")
    def _consistent(self) -> IndexSettings:
        problems = []
        if not 0 < self.token_budget <= self.model_limit:
            problems.append(
                f"token_budget {self.token_budget} must be in 1..{self.model_limit}"
            )
        if (self.bm25_k1, self.bm25_b, self.rrf_k) != (
            retrieval.BM25_K1,
            retrieval.BM25_B,
            retrieval.RRF_K,
        ):
            problems.append(
                "bm25_k1, bm25_b and rrf_k must be retrieval.py's constants"
            )
        if self.rerank_top_n < 1:
            problems.append("rerank_top_n must be positive")
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def sha256(self) -> str:
        """A hash of the settings (canonical JSON)."""

        return _digest(self.model_dump(mode="json"))


class FrozenSettings(BaseModel):
    """A settings file for the locked path: the development settings, marked frozen."""

    model_config = _STRICT

    version: Literal[1]
    frozen: bool
    settings: IndexSettings
    frozen_at: str | None = None
    note: str | None = None


def load_frozen_settings(path: Path) -> tuple[IndexSettings, str]:
    """The settings of a frozen settings file and the SHA-256 of its bytes."""

    model, digest = _load_json_model(Path(path), FrozenSettings, "frozen settings file")
    if not model.frozen:
        raise PassageIndexError([f"{path}: the settings file is not frozen"])
    return model.settings, digest


def _load_json_model(path: Path, model: type[BaseModel], label: str) -> tuple[Any, str]:
    try:
        with open(path, "rb") as handle:
            data = handle.read(_MAX_JSON_BYTES + 1)
    except FileNotFoundError:
        raise PassageIndexError([f"{label} not found: {path}"]) from None
    except OSError as exc:
        raise PassageIndexError([f"{label} {path}: {type(exc).__name__}"]) from None
    if len(data) > _MAX_JSON_BYTES:
        raise PassageIndexError(
            [f"{label} {path}: larger than {_MAX_JSON_BYTES} bytes"]
        )
    try:
        json.loads(data, object_pairs_hook=corpus._unique_keys)
        parsed = model.model_validate_json(data)
    except ValidationError as exc:
        raise PassageIndexError(
            [
                f"{label} {path}: {'.'.join(str(p) for p in err['loc']) or 'file'}: {err['msg']}"
                for err in exc.errors()
            ]
        ) from None
    except (ValueError, RecursionError) as exc:
        raise PassageIndexError([f"{label} {path}: {str(exc)[:200]}"]) from None
    return parsed, hashlib.sha256(data).hexdigest()


class Embedder(Protocol):
    """The embedding port (the ingestion service's e5 embedder, or an offline stub)."""

    def embed(self, text: str) -> list[float]:
        """The passage-side vector of ``text``."""
        ...

    def embed_query(self, text: str) -> list[float]:
        """The query-side vector of ``text``."""
        ...


class Reranker(Protocol):
    """A cross-encoder port: one relevance score per (query, text) pair."""

    model_id: str

    def score(self, query: str, texts: list[str]) -> list[float]:
        """Scores for ``texts`` against ``query``, in their order."""
        ...


# --- outputs ----------------------------------------------------------------------------------


class Scores(BaseModel):
    """The component scores of a hit: BM25, dense cosine, RRF and, when used, the reranker."""

    model_config = ConfigDict(frozen=True)

    bm25: float
    dense: float
    rrf: float
    rerank: float | None = None


class Hit(BaseModel):
    """One ranked passage of one revision, with where it stands and when it applies."""

    model_config = ConfigDict(frozen=True)

    rank: int
    passage_key: str
    locator: str
    revision: int
    document_sha256: str
    document_revision: int
    source_url: str
    role: str
    edition: str
    publication_date: str | None
    recorded_at: str
    valid_from: str
    valid_to: str | None
    page: int
    page_label: str | None
    section: str | None
    section_title: str | None
    codes: tuple[str, ...]
    text: str
    context: str | None
    scores: Scores


NoticeKind = Literal[
    "no_index",
    "no_documents",
    "edition_not_indexed",
    "edition_not_in_force",
    "nothing_in_force",
    "edition_without_passages",
    "page_not_machine_readable",
]


class Notice(BaseModel):
    """What a search could not cover, said instead of returning a silent empty list."""

    model_config = ConfigDict(frozen=True)

    kind: NoticeKind
    text: str
    edition: str | None = None
    document_sha256: str | None = None
    page: int | None = None
    role: str | None = None


class SearchResult(BaseModel):
    """The hits of one search, best first, and its notices."""

    model_config = ConfigDict(frozen=True)

    revision: int | None
    hits: list[Hit]
    notices: list[Notice]


class SelectedDocument(BaseModel):
    """A document a search with given filters ranks the passages of, from its metadata."""

    model_config = ConfigDict(frozen=True)

    document_sha256: str
    role: str
    edition: str
    valid_from: str
    valid_to: str | None
    publication_date: str | None
    recorded_at: str
    passages: int


class Selection(BaseModel):
    """The documents of one selection (:meth:`PassageIndex.select_documents`) and its notices."""

    model_config = ConfigDict(frozen=True)

    revision: int | None
    documents: list[SelectedDocument]
    notices: list[Notice]


class Citation(BaseModel):
    """A resolved (revision, passage_key): the cited text unchanged, and what became of it."""

    model_config = ConfigDict(frozen=True)

    revision: int
    passage_key: str
    locator: str
    text: str
    context: str | None
    page: int
    page_label: str | None
    section: str | None
    document_sha256: str
    document_revision: int
    source_url: str
    edition: str
    role: str
    current_revision: int | None
    replaced_in: int | None
    note: str | None
    successor_key: str | None = None
    successor_text_unchanged: bool | None = None


Action = Literal[
    "added",
    "corrected",
    "duplicate",
    "skipped_locked",
    "withdrawn_locked",
    "added_locked",
]


class DocumentOutcome(BaseModel):
    """What one ingest did with one source."""

    model_config = ConfigDict(frozen=True)

    action: Action
    source_url: str | None
    document_sha256: str
    edition: str
    role: str
    reason: str | None = None
    url_revision: int | None = None
    supersedes: str | None = None
    passages: int = 0
    excluded_sections: tuple[str, ...] = ()
    excluded_pages: tuple[int, ...] = ()


class IngestReport(BaseModel):
    """One ingest: per source what happened, and the revision in force afterwards."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["development", "evaluation"]
    published: bool
    revision: int | None
    previous_revision: int | None
    documents: list[DocumentOutcome]
    embedded: int
    settings_sha256: str
    exclusions_sha256: str
    frozen_settings_sha256: str | None = None


class RevisionInfo(BaseModel):
    """One published revision and the hashes it was built under."""

    model_config = ConfigDict(frozen=True)

    revision: int
    kind: Literal["development", "evaluation"]
    parent: int | None
    created_at: str
    settings_sha256: str
    exclusions_sha256: str | None
    frozen_settings_sha256: str | None
    note: str | None
    documents: int
    passages: int


class DocumentCoverage(BaseModel):
    """One document of a revision: its passages, and its pages that yield none and why."""

    model_config = ConfigDict(frozen=True)

    document_sha256: str
    source_url: str
    url_revision: int
    role: str
    edition: str
    valid_from: str
    valid_to: str | None
    page_count: int
    passages: int
    pages_with_passages: list[int]
    pages_not_machine_readable: list[int]
    pages_without_passages: dict[str, list[int]]
    excluded_sections: list[str]
    excluded_pages: list[int]


# a document row's columns without its title (text of its first page, read or declared): what a
# revision's documents are selected by before any caller decides which of them it may read
_METADATA = ", ".join(
    f"d.{c}"
    for c in (
        "document_sha256", "source_url", "url_revision", "supersedes", "role", "edition",
        "effective_dates", "publication_date", "recorded_at", "path", "page_count",
        "locked_reason",
    )
)  # fmt: skip


class HeldDocument(BaseModel):
    """A document a revision holds, as its metadata states it (no page row, no passage read)."""

    model_config = ConfigDict(frozen=True)

    document_sha256: str
    role: str
    edition: str
    effective_dates: tuple[str, ...]


class Coverage(BaseModel):
    """What one revision covers, per document and per edition."""

    model_config = ConfigDict(frozen=True)

    revision: int | None
    kind: str | None
    documents: list[DocumentCoverage]
    passages_by_edition: dict[str, int]


# --- storage ----------------------------------------------------------------------------------

_AFTER_EVERY_SEAL = "9999-12-31"  # stands for a date an earlier index lost (_date_earlier_documents)

_DDL = """
CREATE TABLE IF NOT EXISTS {p}document (
    document_sha256 TEXT PRIMARY KEY,
    source_url TEXT NOT NULL,
    url_revision INTEGER NOT NULL,
    supersedes TEXT REFERENCES {p}document (document_sha256),
    role TEXT NOT NULL,
    edition TEXT NOT NULL,
    effective_dates TEXT NOT NULL,
    publication_date TEXT,
    recorded_at TEXT NOT NULL,
    title TEXT,
    path TEXT NOT NULL,
    page_count INTEGER NOT NULL,
    locked_reason TEXT,
    UNIQUE (source_url, url_revision)
);
CREATE TABLE IF NOT EXISTS {p}page (
    document_sha256 TEXT NOT NULL REFERENCES {p}document (document_sha256),
    settings_sha256 TEXT NOT NULL,
    page INTEGER NOT NULL,
    page_label TEXT,
    status TEXT NOT NULL,
    PRIMARY KEY (document_sha256, settings_sha256, page)
);
CREATE TABLE IF NOT EXISTS {p}passage (
    passage_key TEXT PRIMARY KEY,
    document_sha256 TEXT NOT NULL REFERENCES {p}document (document_sha256),
    locator TEXT NOT NULL,
    page INTEGER NOT NULL,
    page_label TEXT,
    section TEXT,
    section_title TEXT,
    text TEXT NOT NULL,
    context TEXT,
    indexed_sha256 TEXT NOT NULL,
    codes TEXT NOT NULL,
    tokens INTEGER NOT NULL,
    split TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS {p}embedding (
    indexed_sha256 TEXT NOT NULL,
    model TEXT NOT NULL,
    vector {vector} NOT NULL,
    PRIMARY KEY (indexed_sha256, model)
);
CREATE TABLE IF NOT EXISTS {p}revision (
    revision_id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('development', 'evaluation')),
    parent INTEGER REFERENCES {p}revision (revision_id),
    created_at TEXT NOT NULL,
    settings TEXT NOT NULL,
    settings_sha256 TEXT NOT NULL,
    exclusions_sha256 TEXT,
    frozen_settings_sha256 TEXT,
    note TEXT
);
CREATE TABLE IF NOT EXISTS {p}revision_document (
    revision_id INTEGER NOT NULL REFERENCES {p}revision (revision_id),
    document_sha256 TEXT NOT NULL REFERENCES {p}document (document_sha256),
    excluded_parts TEXT NOT NULL,
    PRIMARY KEY (revision_id, document_sha256)
);
CREATE TABLE IF NOT EXISTS {p}revision_passage (
    revision_id INTEGER NOT NULL REFERENCES {p}revision (revision_id),
    passage_key TEXT NOT NULL REFERENCES {p}passage (passage_key),
    PRIMARY KEY (revision_id, passage_key)
);
CREATE TABLE IF NOT EXISTS {p}pointer (
    kind TEXT PRIMARY KEY CHECK (kind IN ('development', 'evaluation')),
    revision_id INTEGER NOT NULL REFERENCES {p}revision (revision_id)
);
CREATE TABLE IF NOT EXISTS {p}stated_date (
    document_sha256 TEXT NOT NULL,
    effective_date TEXT NOT NULL,
    PRIMARY KEY (document_sha256, effective_date)
);
CREATE INDEX IF NOT EXISTS passage_document ON {p}passage (document_sha256)
"""


class _Db:
    """One connection and the few SQLite/PostgreSQL differences the index needs.

    Statements use ``{p}`` for the schema prefix and ``%s`` placeholders; parameters are always
    bound, never formatted into SQL. PostgreSQL runs in autocommit with explicit transactions
    that first take an advisory lock; SQLite opens them with BEGIN IMMEDIATE (its write lock).
    """

    def __init__(self, url: str, schema: str) -> None:
        if not _SCHEMA_NAME.match(schema):
            raise PassageIndexError(
                [f"schema name {schema!r} must match {_SCHEMA_NAME.pattern}"]
            )
        if url.startswith("sqlite:///"):
            self.kind = "sqlite"
            self.conn = sqlite3.connect(
                url.removeprefix("sqlite:///"), timeout=60, isolation_level=None
            )
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")
            self.prefix = ""
        elif url.startswith(("postgresql://", "postgres://")):
            self.kind = "postgres"
            self.conn = psycopg.connect(url, autocommit=True, row_factory=dict_row)
            self.prefix = f'"{schema}".'
        else:
            raise PassageIndexError(
                ["the database URL must start with sqlite:/// or postgresql://"]
            )
        self._lock_key = int.from_bytes(
            hashlib.sha256(schema.encode()).digest()[:8], "big", signed=True
        )
        self._schema = schema

    def _sql(self, statement: str) -> str:
        sql = statement.replace("{p}", self.prefix)
        return sql.replace("%s", "?") if self.kind == "sqlite" else sql

    def execute(self, statement: str, params: Sequence[object] = ()) -> None:
        """Run one statement."""

        self.conn.execute(self._sql(statement), tuple(params))

    def executemany(self, statement: str, rows: Sequence[Sequence[object]]) -> None:
        """Run one statement for each row of parameters."""

        if not rows:
            return
        if self.kind == "sqlite":
            self.conn.executemany(self._sql(statement), [tuple(r) for r in rows])
        else:
            with self.conn.cursor() as cursor:
                cursor.executemany(self._sql(statement), [tuple(r) for r in rows])

    def rows(
        self, statement: str, params: Sequence[object] = ()
    ) -> list[dict[str, Any]]:
        """All result rows as dictionaries."""

        return [
            dict(r)
            for r in self.conn.execute(self._sql(statement), tuple(params)).fetchall()
        ]

    def any_of(self, column: str, values: Sequence[object]) -> tuple[str, list[object]]:
        """A condition ``column`` is one of ``values``, with its parameters (false when empty)."""

        if not values:
            return "1 = 0", []
        if self.kind == "postgres":
            return f"{column} = ANY(%s)", [list(values)]
        return f"{column} IN ({', '.join(['%s'] * len(values))})", list(values)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """One transaction that holds the index's write lock until it ends."""

        if self.kind == "sqlite":
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise
            self.conn.execute("COMMIT")
            return
        with self.conn.transaction():
            self.conn.execute("SELECT pg_advisory_xact_lock(%s)", (self._lock_key,))
            yield

    def create(self) -> None:
        """Create the schema and tables if they do not exist yet (idempotent)."""

        vector = "BLOB" if self.kind == "sqlite" else "vector"
        with self.transaction():
            if self.kind == "postgres":
                self.conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
                self.conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{self._schema}"')
            for statement in _DDL.split(";\n"):
                self.conn.execute(self._sql(statement.replace("{vector}", vector)))

    def vector_param(self, vector: Sequence[float]) -> object:
        """A vector as a bound parameter: float32 bytes (SQLite) or a pgvector literal."""

        values = array("f", vector)
        if self.kind == "sqlite":
            return values.tobytes()
        return "[" + ",".join(repr(x) for x in values.tolist()) + "]"

    def vector_value(self, raw: object) -> list[float]:
        """A stored vector back as the float32 values that were written."""

        if self.kind == "sqlite":
            values = array("f")
            values.frombytes(raw)
            return values.tolist()
        return array("f", (float(x) for x in str(raw).strip("[]").split(","))).tolist()

    @property
    def vector_select(self) -> str:
        """The vector column as the dialect returns it to :meth:`vector_value`."""

        return "e.vector" if self.kind == "sqlite" else "e.vector::text AS vector"

    @property
    def vector_cast(self) -> str:
        """The cast a vector parameter needs in an INSERT."""

        return "" if self.kind == "sqlite" else "::vector"

    def close(self) -> None:
        """Close the connection."""

        self.conn.close()


# --- the index --------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Piece:
    """A passage to store, as the commentary parser cut it."""

    document_sha256: str
    passage_key: str
    locator: str
    page: int
    page_label: str | None
    section: str | None
    section_title: str | None
    text: str
    context: str | None
    indexed_text: str
    indexed_sha256: str
    codes: tuple[str, ...]
    tokens: int
    split: str


@dataclass
class _Parsed:
    """One verified and parsed source."""

    source: Source
    page_count: int
    pieces: list[_Piece]
    pages: list[tuple[int, str | None, str]]  # (page, label, status)
    excluded: dict[str, list] = field(
        default_factory=lambda: {"sections": [], "pages": []}
    )
    kept: list[_Piece] = field(default_factory=list)
    title: str | None = None  # the title corpus._parse read on its first page (checked bytes)


@dataclass(frozen=True)
class _Candidate:
    """What retrieval.Retriever ranks: the locator as its ID, edition and indexed text."""

    passage_id: str
    edition: str
    indexed_text: str


class _StoredVectors:
    """An embedder for retrieval.Retriever that serves stored passage vectors."""

    def __init__(self, vectors: dict[str, list[float]], query: list[float]) -> None:
        self._vectors = vectors
        self._query = query

    def embed(self, text: str) -> list[float]:
        """The stored vector of an indexed text."""

        return self._vectors[text]

    def embed_query(self, text: str) -> list[float]:
        """The query vector computed once per search."""

        return self._query


class PassageIndex:
    """The passage index on one database; see the module docstring for the model."""

    def __init__(  # noqa: PLR0913 - the database, the model ports and the settings
        self,
        db: _Db,
        *,
        embedder: Embedder,
        count_passage_tokens: Callable[[str], int],
        count_query_tokens: Callable[[str], int],
        settings: IndexSettings,
        clock: Callable[[], datetime] | None = None,
        pdftotext: str = "pdftotext",
    ) -> None:
        self._db = db
        self._embedder = embedder
        self._count_passage = count_passage_tokens
        self._count_query = count_query_tokens
        self.settings = settings
        self._clock = clock or (lambda: datetime.now(UTC))
        self._pdftotext = pdftotext

    @classmethod
    def open(  # noqa: PLR0913 - keyword-only ports and settings
        cls,
        url: str,
        *,
        embedder: Embedder,
        count_passage_tokens: Callable[[str], int],
        count_query_tokens: Callable[[str], int],
        settings: IndexSettings,
        clock: Callable[[], datetime] | None = None,
        schema: str = DEFAULT_SCHEMA,
        pdftotext: str = "pdftotext",
    ) -> PassageIndex:
        """Connect to ``url`` (``sqlite:///path`` or ``postgresql://...``) and create the schema."""

        db = _Db(url, schema)
        try:
            db.create()
        except BaseException:
            db.close()
            raise
        index = cls(
            db,
            embedder=embedder,
            count_passage_tokens=count_passage_tokens,
            count_query_tokens=count_query_tokens,
            settings=settings,
            clock=clock,
            pdftotext=pdftotext,
        )
        index._date_earlier_documents()
        return index

    def close(self) -> None:
        """Close the database connection."""

        self._db.close()

    # --- revisions ------------------------------------------------------------------------

    def current_revision(self, kind: str = "development") -> int | None:
        """The revision a search of ``kind`` sees by default, or None before the first one."""

        rows = self._db.rows(
            "SELECT revision_id FROM {p}pointer WHERE kind = %s", (kind,)
        )
        return rows[0]["revision_id"] if rows else None

    def revisions(self) -> list[RevisionInfo]:
        """Every published revision, oldest first."""

        rows = self._db.rows(
            "SELECT r.revision_id, r.kind, r.parent, r.created_at, r.settings_sha256, "
            "r.exclusions_sha256, r.frozen_settings_sha256, r.note, "
            "(SELECT COUNT(*) FROM {p}revision_document d WHERE d.revision_id = r.revision_id) "
            "AS documents, "
            "(SELECT COUNT(*) FROM {p}revision_passage m WHERE m.revision_id = r.revision_id) "
            "AS passages FROM {p}revision r ORDER BY r.revision_id"
        )
        return [RevisionInfo(revision=r.pop("revision_id"), **r) for r in rows]

    def _revision(self, revision: int) -> dict[str, Any]:
        rows = self._db.rows(
            "SELECT * FROM {p}revision WHERE revision_id = %s", (revision,)
        )
        if not rows:
            raise PassageIndexError([f"unknown revision {revision}"])
        return rows[0]

    # --- ingest ---------------------------------------------------------------------------

    def ingest(
        self,
        sources: Sequence[Source],
        *,
        exclusions: ExclusionList,
        note: str | None = None,
    ) -> IngestReport:
        """Add, correct or confirm ``sources`` in a new development revision, if anything changed.

        Locked sources are skipped unread; a source locked since the last revision, by the list or by
        a date stated now (:meth:`_locks`), is withdrawn; sections the list locks are left out.
        Refuses (nothing published) when a source fails its hash, cannot be parsed, or the
        development revision was built with other settings.
        """

        if not isinstance(exclusions, ExclusionList):
            raise PassageIndexError(["an ExclusionList is required (fail closed)"])
        sources = list(sources)
        self._check_sources(sources)
        current = self.current_revision("development")
        if current is not None:
            built = self._revision(current)["settings_sha256"]
            if built != self.settings.sha256():
                raise PassageIndexError(
                    [
                        f"development revision {current} was built with other settings "
                        f"({built[:12]}); a rebuild under new settings needs a new schema"
                    ]
                )
        locks = self._locks(sources, exclusions)
        unlocked = [s for s in sources if locks[s.sha256] is None]
        self._check_stored_dates(unlocked)
        parsed = self._parse_all(unlocked)
        for item in parsed.values():
            item.excluded = exclusions.parts_of(item.source.sha256)
            heading_from = _heading_pages_from(item.pieces)
            item.kept = [
                replace(p, section_title=None)
                if _title_maybe_locked(p.section, p.page, heading_from, item.excluded)
                else p
                for p in item.pieces
                if not _locked_part(p.section, p.page, item.excluded)
            ]
        embedded = self._embed_missing(
            [p for item in parsed.values() for p in item.kept]
        )
        with self._db.transaction():
            self._check_stored_dates(unlocked)  # again under the lock: another ingest may have
            locks = self._locks(sources, exclusions)  # recorded these bytes since the first check
            self._store_dates(sources)
            return self._publish_development(
                sources, locks, parsed, exclusions, note, embedded
            )

    def ingest_locked(
        self,
        sources: Sequence[Source],
        *,
        exclusions: ExclusionList,
        frozen_settings: Path,
        note: str | None = None,
    ) -> IngestReport:
        """Index locked sources into an evaluation revision, under the frozen settings only.

        The frozen settings file must equal this index's settings and those of the development
        revision it extends; its hash is recorded with the new revision. Every source must be
        locked by ``exclusions``. The development pointer does not move.
        """

        settings, frozen_sha = load_frozen_settings(Path(frozen_settings))
        if settings != self.settings:
            raise PassageIndexError(
                ["the frozen settings differ from this index's settings"]
            )
        base = self.current_revision("development")
        if base is None:
            raise PassageIndexError(["no development revision to extend"])
        if self._revision(base)["settings_sha256"] != settings.sha256():
            raise PassageIndexError(
                [
                    f"the frozen settings differ from those of development revision {base}"
                ]
            )
        sources = list(sources)
        self._check_sources(sources)
        reasons = {}
        for s in sources:
            lock = exclusions.lock(s.sha256, s.effective_dates)
            reason = lock.reason if lock else exclusions.reason_for(s.sha256)
            if reason is None:
                raise PassageIndexError([f"not a locked source: {s.document.path}"])
            reasons[s.sha256] = reason
        self._check_stored_dates(sources)
        parsed = self._parse_all(sources)
        for item in parsed.values():
            item.kept = list(item.pieces)
        embedded = self._embed_missing(
            [p for item in parsed.values() for p in item.kept]
        )
        with self._db.transaction():
            self._check_stored_dates(sources)  # again under the lock, as in ingest
            self._store_dates(sources)
            return self._publish_evaluation(
                sources, reasons, parsed, exclusions, frozen_sha, note, embedded
            )

    def _check_sources(self, sources: Sequence[Source]) -> None:
        problems = []
        urls: dict[str | None, str] = {}
        for s in sources:
            label = s.document.path
            if urls.setdefault(s.source_url, s.sha256) != s.sha256:
                problems.append(
                    f"{label}: another document of this ingest has the same URL and other bytes"
                )
            if s.role not in ROLES:
                problems.append(f"{label}: unknown role {s.role!r}")
            elif s.role not in _PARSED_ROLES:
                problems.append(f"{label}: no parser for role {s.role!r} yet")
            elif _KIND_ROLES.get(s.document.kind) != s.role:
                problems.append(
                    f"{label}: a {s.document.kind} document cannot be indexed as {s.role}"
                )
            elif (s.role in SUPPORTING_ROLES) != s.edition[:1].isalpha():
                problems.append(
                    f"{label}: {s.edition!r} is no "
                    + ("label of a supporting document" if s.role in SUPPORTING_ROLES
                       else "edition")
                )
            if not s.source_url:
                problems.append(
                    f"{label}: a document without a source URL cannot be indexed"
                )
            if not s.effective_dates:
                problems.append(f"{label}: no effective date")
            for d in s.effective_dates:
                try:
                    date.fromisoformat(d)
                except ValueError:
                    problems.append(f"{label}: {d!r} is not an ISO date")
        if problems:
            raise PassageIndexError(problems)

    def _locks(
        self, sources: Sequence[Source], exclusions: ExclusionList
    ) -> dict[str, Exclusion | None]:
        """The lock of each document, by hash, judged by every effective date that a source of this
        ingest or the index states for its bytes: one locked date locks the document, whichever
        source states it."""

        stated: dict[str, set[str]] = {}
        for s in sources:
            stated.setdefault(s.sha256, set()).update(s.effective_dates)
        return {
            sha: exclusions.lock(sha, sorted(dates | self._stored_dates(sha)))
            for sha, dates in stated.items()
        }

    def _stored_dates(self, sha: str) -> set[str]:
        """Every effective date the index knows for these bytes: those of the document row and those
        any ingest has stated, also of a document that a lock kept out."""

        dates = {
            r["effective_date"]
            for r in self._db.rows(
                "SELECT effective_date FROM {p}stated_date WHERE document_sha256 = %s", (sha,)
            )
        }
        for row in self._db.rows(
            "SELECT effective_dates FROM {p}document WHERE document_sha256 = %s", (sha,)
        ):
            dates.update(json.loads(row["effective_dates"]))
        return dates

    def _date_earlier_documents(self) -> None:
        """Once per index made before the stated dates were kept: the dates of its documents' rows, and
        for a document a lock had taken out by then a date after every seal. The date that sealed it is
        lost there, but the revisions tell that it went and that no later file of its address took its
        place. Such a document comes back under a seal only in a new index."""

        undated = {
            r["document_sha256"]: r
            for r in self._db.rows(
                "SELECT d.document_sha256, d.effective_dates FROM {p}document d WHERE NOT EXISTS "
                "(SELECT 1 FROM {p}stated_date s WHERE s.document_sha256 = d.document_sha256)"
            )
        }
        if not undated:
            return
        members: dict[int, set[str]] = {
            r["revision_id"]: set()
            for r in self._db.rows(
                "SELECT revision_id FROM {p}revision WHERE kind = 'development' ORDER BY revision_id"
            )
        }
        for r in self._db.rows("SELECT revision_id, document_sha256 FROM {p}revision_document"):
            if r["revision_id"] in members:
                members[r["revision_id"]].add(r["document_sha256"])
        replaces = {
            r["document_sha256"]: r["supersedes"]
            for r in self._db.rows(
                "SELECT document_sha256, supersedes FROM {p}document WHERE supersedes IS NOT NULL"
            )
        }
        held = list(members.values())
        gone = {
            sha
            for earlier, later in pairwise(held)
            for sha in earlier - later - {replaces.get(new) for new in later - earlier}
        } - (held[-1] if held else set())
        dates = {(sha, d) for sha, r in undated.items() for d in json.loads(r["effective_dates"])}
        dates |= {(sha, _AFTER_EVERY_SEAL) for sha in gone & undated.keys()}
        with self._db.transaction():
            self._db.executemany(
                "INSERT INTO {p}stated_date (document_sha256, effective_date) VALUES (%s, %s) "
                "ON CONFLICT DO NOTHING",
                sorted(dates),
            )

    def _every_date(self, document: dict[str, Any]) -> tuple[str, ...]:
        """The dates a lock judges a stored document by, in every revision that holds it: those of its
        row in their order, then those stated since."""

        own = json.loads(document["effective_dates"])
        return (*own, *sorted(self._stored_dates(document["document_sha256"]) - set(own)))

    def _store_dates(self, sources: Sequence[Source]) -> None:
        """Keep the effective dates this ingest states, beside the document row, which is written once:
        a date can be added, and no later ingest takes one back."""

        self._db.executemany(
            "INSERT INTO {p}stated_date (document_sha256, effective_date) VALUES (%s, %s) "
            "ON CONFLICT DO NOTHING",
            sorted({(s.sha256, d) for s in sources for d in s.effective_dates}),
        )

    def _check_stored_dates(self, sources: Sequence[Source]) -> None:
        """Refuse when the index holds another publication date for a source's bytes.

        A document row is written once (ADR-031), so a date stated after the bytes were indexed
        would otherwise be dropped in silence as a duplicate: a changed date needs a new index.
        Selects the stored date alone, nothing of the document's text."""

        problems = []
        for s in sources:
            rows = self._db.rows(
                "SELECT publication_date FROM {p}document WHERE document_sha256 = %s",
                (s.sha256,),
            )
            if rows and rows[0]["publication_date"] != s.publication_date:
                problems.append(
                    f"{s.document.path}: the index holds publication date "
                    f"{rows[0]['publication_date']} for these bytes, the source states "
                    f"{s.publication_date}; a changed date needs a new index, not an ingest"
                )
        if problems:
            raise PassageIndexError(problems)

    def _parse_all(self, sources: Sequence[Source]) -> dict[str, _Parsed]:
        executable = shutil.which(self._pdftotext)
        problems: list[str] = []
        parsed: dict[str, _Parsed] = {}
        for source in sources:
            if source.sha256 in parsed:
                continue
            data, found = manifest_io._verify(source.root, source.document, keep=True)
            if found or data is None:
                problems += found
                continue
            if executable is None:
                problems.append(f"{self._pdftotext} not found: install poppler")
                break
            # the handbook is read in layout (its cut needs each line's indentation)
            handbook = source.role == "handbuch"
            extract = handbook_passages.extract_pages if handbook else corpus._extract_pages
            pages, problem = extract(executable, data)
            if problem:
                problems.append(f"{source.document.path}: {problem}")
                continue
            first = corpus.normalize(" ".join(pages[0].splitlines())) if pages else ""
            if source.title is not None and corpus.normalize(source.title) not in first:
                problems.append(f"{source.document.path}: the declared title is not on page 1")
            for what, stated in (
                ("publication date", source.publication_source),
                ("first effective date", source.validity_source),
            ):
                if stated is None:
                    continue
                if stated.kind == "title_page":
                    if corpus.normalize(stated.quote) not in first:
                        problems.append(
                            f"{source.document.path}: the quote stating its {what} is not on "
                            "page 1"
                        )
                else:
                    problems += _page_date_problems(source, len(data))
            result = (handbook_passages.cut if handbook else corpus._parse)(
                source.edition,
                source.document,
                source.sha256,
                pages,
                self._count_passage,
                self.settings.token_budget,
            )
            problems += result.problems
            parsed[source.sha256] = self._pieces(source, pages, result)
        if problems:
            raise PassageIndexError(problems)
        return parsed

    def _pieces(self, source: Source, pages: list[str], result) -> _Parsed:
        pieces = []
        for p in result.passages:
            indexed_sha = hashlib.sha256(p.indexed_text.encode("utf-8")).hexdigest()
            number = p.passage_id.rsplit("/", 1)[-1]
            pieces.append(
                _Piece(
                    document_sha256=source.sha256,
                    passage_key=(
                        f"{source.sha256[:12]}/p{p.page}/s{p.section or '-'}/{number}/"
                        f"{indexed_sha[:8]}"
                    ),
                    locator=f"{source.role}/{p.passage_id}",
                    page=p.page,
                    page_label=p.page_label,
                    section=p.section,
                    section_title=p.section_title,
                    text=p.text,
                    context=p.context,
                    indexed_text=p.indexed_text,
                    indexed_sha256=indexed_sha,
                    codes=position_codes(p.indexed_text),
                    tokens=p.tokens,
                    split=p.split,
                )
            )
        labels = {p.page: p.page_label for p in result.passages}
        statuses = []
        for page in range(1, len(pages) + 1):
            reasons = [e.reason for e in result.excluded if e.page == page]
            if page in labels:
                status = "passages"
            elif corpus.NO_TEXT in reasons:
                status = NOT_MACHINE_READABLE
            else:
                status = page_status("; ".join(reasons))
            statuses.append((page, labels.get(page), status))
        return _Parsed(
            source=source,
            page_count=len(pages),
            pieces=pieces,
            pages=statuses,
            title=result.title,
        )

    def _embed_missing(self, pieces: Sequence[_Piece]) -> int:
        """Embed every indexed text without a stored vector; each is stored as soon as it exists.

        Runs before (outside) the publishing transaction and is idempotent, so a failed ingest
        keeps the vectors it computed and a retry does not compute them again.
        """

        wanted = {p.indexed_sha256: p.indexed_text for p in pieces}
        condition, params = self._db.any_of("indexed_sha256", sorted(wanted))
        have = {
            r["indexed_sha256"]
            for r in self._db.rows(
                "SELECT indexed_sha256 FROM {p}embedding WHERE model = %s AND "
                + condition,
                [self.settings.embedding_model, *params],
            )
        }
        todo = [(h, wanted[h]) for h in sorted(wanted) if h not in have]
        for digest, text in todo:
            vector = self._embedder.embed(text)
            self._db.execute(
                "INSERT INTO {p}embedding (indexed_sha256, model, vector) VALUES (%s, %s, %s"
                + self._db.vector_cast
                + ") ON CONFLICT DO NOTHING",
                (digest, self.settings.embedding_model, self._db.vector_param(vector)),
            )
        return len(todo)

    def _snapshot(self, revision: int | None) -> tuple[dict[str, dict], dict[str, str]]:
        """The documents of a revision (by hash, with their excluded sections) and its passages
        (passage key to document hash). Metadata only: a document's title, which may be text of
        its first page, is never selected here, since a caller decides from these rows which
        documents it may read at all (:meth:`titles` reads it for the admitted ones)."""

        if revision is None:
            return {}, {}
        documents = {
            r["document_sha256"]: r
            for r in self._db.rows(
                f"SELECT {_METADATA}, m.excluded_parts FROM {{p}}revision_document m JOIN "
                "{p}document d ON d.document_sha256 = m.document_sha256 WHERE m.revision_id = %s",
                (revision,),
            )
        }
        passages = {
            r["passage_key"]: r["document_sha256"]
            for r in self._db.rows(
                "SELECT p.passage_key, p.document_sha256 FROM {p}revision_passage m JOIN {p}passage p "
                "ON p.passage_key = m.passage_key WHERE m.revision_id = %s",
                (revision,),
            )
        }
        return documents, passages

    def _publish_development(  # noqa: PLR0913 - the plan of one ingest
        self,
        sources: list[Source],
        locks: dict[str, Exclusion | None],
        parsed: dict[str, _Parsed],
        exclusions: ExclusionList,
        note: str | None,
        embedded: int,
    ) -> IngestReport:
        current = self.current_revision("development")
        members, member_passages = self._snapshot(current)
        outcomes: list[DocumentOutcome] = []
        new_documents: dict[str, dict] = {}
        removed: set[str] = set()
        for source in sources:
            sha = source.sha256
            lock = locks[sha]
            if lock is not None:
                outcomes.append(_outcome(source, "skipped_locked", reason=lock.reason))
                continue
            stored = self._document(sha)
            if sha in members or sha in new_documents:
                first = (members.get(sha) or new_documents[sha])["source_url"]
                reason = (
                    None if first == source.source_url else f"same bytes as {first}"
                )
                outcomes.append(
                    _outcome(
                        source,
                        "duplicate",
                        reason=reason,
                        url_revision=(stored or new_documents[sha])["url_revision"],
                    )
                )
                continue
            latest = self._latest_at_url(source.source_url)
            if stored is not None:
                if latest is not None and latest["document_sha256"] != sha:
                    raise PassageIndexError(
                        [
                            f"{source.document.path}: these bytes are an earlier revision of "
                            f"{source.source_url}; restoring them needs a decision, not an ingest"
                        ]
                    )
                row, action = stored, "added"
            else:
                url_revision = latest["url_revision"] + 1 if latest else 1
                supersedes = latest["document_sha256"] if latest else None
                action = "corrected" if supersedes in members else "added"
                if supersedes in members:
                    removed.add(supersedes)
                row = self._document_row(
                    source, parsed[sha], url_revision, supersedes, None
                )
                new_documents[sha] = row
            outcomes.append(
                _outcome(
                    source,
                    action,
                    url_revision=row["url_revision"],
                    supersedes=row["supersedes"],
                )
            )
            if action == "added" and stored is not None:
                new_documents[sha] = stored
        for sha, document in sorted(members.items()):
            lock = locks.get(sha) or exclusions.lock(sha, sorted(self._stored_dates(sha)))
            if lock is not None and sha not in removed:
                removed.add(sha)
                outcomes = [o for o in outcomes if o.document_sha256 != sha]
                outcomes.append(
                    DocumentOutcome(
                        action="withdrawn_locked",
                        source_url=document["source_url"],
                        document_sha256=sha,
                        edition=document["edition"],
                        role=document["role"],
                        reason=lock.reason,
                        url_revision=document["url_revision"],
                    )
                )
        target: dict[str, dict[str, list]] = {}
        pieces: dict[str, _Piece | None] = {}
        for sha in (set(members) - removed) | set(new_documents):
            parts = exclusions.parts_of(sha)
            target[sha] = parts
            if sha in parsed:
                for p in parsed[sha].kept:
                    pieces[p.passage_key] = p
            else:
                kept = self._db.rows(
                    "SELECT passage_key, section, page FROM {p}passage WHERE document_sha256 = %s",
                    (sha,),
                )
                for r in kept:
                    if r["passage_key"] in member_passages and not _locked_part(
                        r["section"], r["page"], parts
                    ):
                        pieces[r["passage_key"]] = None
        per_document = Counter(
            p.document_sha256 if p is not None else member_passages[key]
            for key, p in pieces.items()
        )
        outcomes = [
            o.model_copy(
                update={
                    "passages": per_document[o.document_sha256],
                    "excluded_sections": tuple(
                        target.get(o.document_sha256, {}).get("sections", ())
                    ),
                    "excluded_pages": tuple(
                        target.get(o.document_sha256, {}).get("pages", ())
                    ),
                }
            )
            if o.action in ("added", "corrected", "duplicate")
            else o
            for o in outcomes
        ]
        unchanged = (
            set(target) == set(members)
            and set(pieces) == set(member_passages)
            and all(
                json.loads(members[s]["excluded_parts"]) == v for s, v in target.items()
            )
        )
        if unchanged:
            return self._report(
                "development",
                False,
                current,
                current,
                outcomes,
                embedded,
                exclusions,
                None,
            )
        revision = self._write_revision(
            "development",
            current,
            target,
            pieces,
            new_documents,
            parsed,
            exclusions,
            None,
            note,
        )
        return self._report(
            "development", True, revision, current, outcomes, embedded, exclusions, None
        )

    def _publish_evaluation(  # noqa: PLR0913 - the plan of one locked ingest
        self,
        sources: list[Source],
        reasons: dict[str, str],
        parsed: dict[str, _Parsed],
        exclusions: ExclusionList,
        frozen_sha: str,
        note: str | None,
        embedded: int,
    ) -> IngestReport:
        base = self.current_revision("development")
        previous = self.current_revision("evaluation")
        members, member_passages = self._snapshot(base)
        target = {sha: json.loads(d["excluded_parts"]) for sha, d in members.items()}
        pieces: dict[str, _Piece | None] = dict.fromkeys(member_passages)
        new_documents: dict[str, dict] = {}
        outcomes = []
        for source in sources:
            sha = source.sha256
            stored = self._document(sha)
            if stored is None and sha not in new_documents:
                latest = self._latest_at_url(source.source_url)
                new_documents[sha] = self._document_row(
                    source,
                    parsed[sha],
                    latest["url_revision"] + 1 if latest else 1,
                    latest["document_sha256"] if latest else None,
                    reasons[sha],
                )
            target[sha] = {"sections": [], "pages": []}
            for p in parsed[sha].kept:
                pieces[p.passage_key] = p
            row = stored or new_documents[sha]
            outcomes.append(
                _outcome(
                    source,
                    "added_locked",
                    reason=reasons[sha],
                    url_revision=row["url_revision"],
                    passages=len(parsed[sha].kept),
                )
            )
        revision = self._write_revision(
            "evaluation",
            base,
            target,
            pieces,
            new_documents,
            parsed,
            exclusions,
            frozen_sha,
            note,
        )
        return self._report(
            "evaluation",
            True,
            revision,
            previous if previous else base,
            outcomes,
            embedded,
            exclusions,
            frozen_sha,
        )

    def _write_revision(  # noqa: PLR0913 - one snapshot and what it was built under
        self,
        kind: str,
        parent: int | None,
        target: dict[str, dict[str, list]],
        pieces: dict[str, _Piece | None],
        new_documents: dict[str, dict],
        parsed: dict[str, _Parsed],
        exclusions: ExclusionList,
        frozen_sha: str | None,
        note: str | None,
    ) -> int:
        """Write one revision inside the caller's transaction and point ``kind`` at it."""

        new_pieces = [p for p in pieces.values() if p is not None]
        locators = [p.locator for p in new_pieces] + [
            r["locator"]
            for r in self._passage_rows([k for k, p in pieces.items() if p is None])
        ]
        repeated = sorted(x for x, n in Counter(locators).items() if n > 1)
        if repeated:
            raise PassageIndexError(
                [f"two passages share the locator {x}" for x in repeated]
            )
        for row in new_documents.values():
            self._db.execute(
                "INSERT INTO {p}document (document_sha256, source_url, url_revision, supersedes, "
                "role, edition, effective_dates, publication_date, recorded_at, title, path, "
                "page_count, locked_reason) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
                "%s, %s) ON CONFLICT DO NOTHING",
                [
                    row[c]
                    for c in (
                        "document_sha256",
                        "source_url",
                        "url_revision",
                        "supersedes",
                        "role",
                        "edition",
                        "effective_dates",
                        "publication_date",
                        "recorded_at",
                        "title",
                        "path",
                        "page_count",
                        "locked_reason",
                    )
                ],
            )
        settings_sha = self.settings.sha256()
        self._db.executemany(
            "INSERT INTO {p}page (document_sha256, settings_sha256, page, page_label, status) "
            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            [
                (sha, settings_sha, page, label, status)
                for sha, item in parsed.items()
                for page, label, status in item.pages
            ],
        )
        self._db.executemany(
            "INSERT INTO {p}passage (passage_key, document_sha256, locator, page, page_label, "
            "section, section_title, text, context, indexed_sha256, codes, tokens, split) VALUES "
            "(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            [
                (
                    p.passage_key,
                    p.document_sha256,
                    p.locator,
                    p.page,
                    p.page_label,
                    p.section,
                    p.section_title,
                    p.text,
                    p.context,
                    p.indexed_sha256,
                    json.dumps(list(p.codes)),
                    p.tokens,
                    p.split,
                )
                for p in new_pieces
            ],
        )
        missing = self._without_embedding(list(pieces))
        if missing:
            raise PassageIndexError(
                [
                    f"{missing} passage(s) without an embedding: the revision "
                    "is incomplete and was not published"
                ]
            )
        revision = self._db.rows(
            "SELECT COALESCE(MAX(revision_id), 0) + 1 AS next FROM {p}revision"
        )[0]["next"]
        self._db.execute(
            "INSERT INTO {p}revision (revision_id, kind, parent, created_at, settings, "
            "settings_sha256, exclusions_sha256, frozen_settings_sha256, note) VALUES "
            "(%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                revision,
                kind,
                parent,
                self._clock().isoformat(),
                json.dumps(self.settings.model_dump(mode="json"), sort_keys=True),
                settings_sha,
                exclusions.sha256(),
                frozen_sha,
                note,
            ),
        )
        self._db.executemany(
            "INSERT INTO {p}revision_document (revision_id, document_sha256, excluded_parts) "
            "VALUES (%s, %s, %s)",
            [
                (revision, sha, json.dumps(parts, sort_keys=True))
                for sha, parts in sorted(target.items())
            ],
        )
        self._db.executemany(
            "INSERT INTO {p}revision_passage (revision_id, passage_key) VALUES (%s, %s)",
            [(revision, key) for key in sorted(pieces)],
        )
        self._db.execute(
            "INSERT INTO {p}pointer (kind, revision_id) VALUES (%s, %s) "
            "ON CONFLICT (kind) DO UPDATE SET revision_id = excluded.revision_id",
            (kind, revision),
        )
        return revision

    def passages(
        self, revision: int | None = None, *, permitted: Permitted | None = None
    ) -> list[dict[str, Any]]:
        """Every passage of a revision (default: the current development one) with its document's
        edition, role, title and URL, in locator order: what a caller needs to show or quote it.

        With ``permitted``, only the passages of the documents it lets through, decided first from
        their metadata alone (hash, edition, effective dates); the query that selects the text is
        restricted to those documents, so the others' text never leaves the database."""

        revision = (
            self.current_revision("development") if revision is None else revision
        )
        if revision is None:
            return []
        statement = (
            "SELECT p.passage_key, p.locator, p.page, p.page_label, p.section, p.section_title, "
            "p.text, p.context, p.indexed_sha256, d.document_sha256, d.edition, d.role, d.title, "
            "d.source_url FROM {p}revision_passage m JOIN {p}passage p ON p.passage_key = "
            "m.passage_key JOIN {p}document d ON d.document_sha256 = p.document_sha256 "
            "WHERE m.revision_id = %s"
        )
        params: list[object] = [revision]
        if permitted is not None:
            condition, allowed = self._db.any_of(
                "d.document_sha256", self._permitted_documents(revision, permitted)
            )
            statement += " AND " + condition
            params += allowed
        return self._db.rows(statement + " ORDER BY p.locator", params)

    def _permitted_documents(self, revision: int, permitted: Permitted) -> list[str]:
        """The documents of a revision's passages that ``permitted`` lets through, read from the
        document table alone (no passage text is selected)."""

        rows = self._db.rows(
            "SELECT DISTINCT d.document_sha256, d.edition, d.effective_dates FROM "
            "{p}revision_passage m JOIN {p}passage p ON p.passage_key = m.passage_key JOIN "
            "{p}document d ON d.document_sha256 = p.document_sha256 WHERE m.revision_id = %s",
            (revision,),
        )
        return sorted(
            r["document_sha256"]
            for r in rows
            if permitted(r["document_sha256"], r["edition"], self._every_date(r))
        )

    def counts(self) -> dict[str, int]:
        """Rows per table: documents, passages, embeddings and revisions (a rerun's proof that
        nothing was written twice)."""

        return {
            table: self._db.rows(f"SELECT COUNT(*) AS n FROM {{p}}{table}")[0]["n"]
            for table in ("document", "passage", "embedding", "revision")
        }

    def _without_embedding(self, keys: list[str]) -> int:
        condition, params = self._db.any_of("p.passage_key", keys)
        rows = self._db.rows(
            "SELECT COUNT(*) AS n FROM {p}passage p LEFT JOIN {p}embedding e ON "
            "e.indexed_sha256 = p.indexed_sha256 AND e.model = %s WHERE e.indexed_sha256 IS NULL "
            "AND " + condition,
            [self.settings.embedding_model, *params],
        )
        unknown = len(keys) - len(self._passage_rows(keys))
        return rows[0]["n"] + unknown

    def _passage_rows(self, keys: Sequence[str]) -> list[dict[str, Any]]:
        """Where the passages with these keys stand (key, document, page, locator), never their
        text: a coverage or a new revision needs no passage body, and a document the frozen
        holdout withdraws must be withdrawn without its text leaving the database."""
        condition, params = self._db.any_of("passage_key", list(keys))
        return self._db.rows(
            "SELECT passage_key, document_sha256, page, locator FROM {p}passage WHERE " + condition,
            params,
        )

    def _document(self, sha: str) -> dict[str, Any] | None:
        rows = self._db.rows(
            "SELECT * FROM {p}document WHERE document_sha256 = %s", (sha,)
        )
        return rows[0] if rows else None

    def _latest_at_url(self, url: str | None) -> dict[str, Any] | None:
        """The hash and URL revision of the latest document at ``url`` (which may be locked by
        now: none of its text, its title included, is selected)."""
        rows = self._db.rows(
            "SELECT document_sha256, url_revision FROM {p}document WHERE source_url = %s "
            "ORDER BY url_revision DESC",
            (url,),
        )
        return rows[0] if rows else None

    def _document_row(
        self,
        source: Source,
        item: _Parsed,
        url_revision: int,
        supersedes: str | None,
        locked: str | None,
    ) -> dict[str, Any]:
        return {
            "document_sha256": source.sha256,
            "source_url": source.source_url,
            "url_revision": url_revision,
            "supersedes": supersedes,
            "role": source.role,
            "edition": source.edition,
            "effective_dates": json.dumps(list(source.effective_dates)),
            "publication_date": source.publication_date,
            "recorded_at": self._clock().isoformat(),
            # the title its entry declared (found on page 1), else the one read from its checked
            # bytes: what a later run checks a commentary no longer listed against
            "title": source.title if source.title is not None else item.title,
            "path": source.document.path,
            "page_count": item.page_count,
            "locked_reason": locked,
        }

    def _report(  # noqa: PLR0913 - the fields of one report
        self,
        kind: str,
        published: bool,
        revision: int | None,
        previous: int | None,
        outcomes: list[DocumentOutcome],
        embedded: int,
        exclusions: ExclusionList,
        frozen_sha: str | None,
    ) -> IngestReport:
        return IngestReport(
            kind=kind,
            published=published,
            revision=revision,
            previous_revision=previous,
            documents=outcomes,
            embedded=embedded,
            settings_sha256=self.settings.sha256(),
            exclusions_sha256=exclusions.sha256(),
            frozen_settings_sha256=frozen_sha,
        )

    # --- search ---------------------------------------------------------------------------

    def search(  # noqa: PLR0913 - the search contract's filters and options
        self,
        query: str,
        *,
        editions: Sequence[str] | None = None,
        roles: Sequence[str] | None = None,
        as_of: str | None = None,
        k: int = 5,
        revision: int | None = None,
        method: str = "hybrid",
        reranker: Reranker | None = None,
        permitted: Permitted | None = None,
        published_by: str | None = None,
        publication_known: bool = False,
        recorded_by: str | None = None,
    ) -> SearchResult:
        """The top ``k`` passages for ``query`` among the selected documents of a revision.

        ``editions`` and ``roles`` restrict the documents (an edition also selects the supporting
        documents in force on its first effective date). Without ``roles`` the search takes every
        role but the supporting ones: a supporting role is searched only when ``roles`` names it,
        so a revision with the handbook answers a search without roles as one without it would.
        ``as_of`` keeps those in force on that
        date (from the first effective date to the next one of a document of the same role in
        the revision). ``published_by`` leaves out the documents published after that date; a
        document without a known publication date stays, unless ``publication_known`` (which
        also applies alone) asks for known dates only. ``recorded_by`` keeps the documents the
        index first recorded on or before that date (UTC). The defaults select what the search
        selected before these filters. Without ``revision``, the current development revision. A
        query over the model limit is refused; a selection without passages comes back with
        notices, never silently empty. ``permitted`` (hash, edition, effective dates) leaves out
        the documents it refuses before any passage is read: to the search they are not in the
        index.
        """

        problems = []
        if not corpus.normalize(query):
            problems.append("the query is empty")
        if method not in retrieval.METHODS:
            problems.append(f"unknown method {method!r}")
        if k < 1:
            problems.append("k must be positive")
        (as_of, published_by, recorded_by), found = _checked_filters(
            roles, as_of, published_by, publication_known, recorded_by
        )
        problems += found
        if problems:
            raise PassageIndexError(problems)
        revision = (
            self.current_revision("development") if revision is None else revision
        )
        settings = (
            IndexSettings.model_validate_json(self._revision(revision)["settings"])
            if revision is not None
            else self.settings
        )
        tokens = self._count_query(query)
        if tokens > settings.model_limit:
            raise QueryTooLong(
                [
                    f"a query of {tokens} tokens is over the model limit "
                    f"{settings.model_limit}: refused, not truncated"
                ]
            )
        if revision is None:
            return SearchResult(
                revision=None,
                hits=[],
                notices=[
                    Notice(
                        kind="no_index", text="Der Index enthält noch keine Revision."
                    )
                ],
            )
        info = self._revision(revision)
        if info["kind"] == "evaluation" and (
            reranker.model_id if reranker else None
        ) != (settings.reranker):
            raise PassageIndexError(
                [
                    f"revision {revision} is an evaluation revision: its "
                    f"frozen settings fix the reranker to {settings.reranker!r}"
                ]
            )
        selected, notices = self._select(
            revision,
            editions,
            roles,
            as_of,
            permitted,
            dated=(published_by, publication_known, recorded_by),
        )
        candidates = self._candidates(revision, selected)
        if not candidates:
            return SearchResult(revision=revision, hits=[], notices=notices)
        ranked = self._rank(query, candidates, method, reranker, settings.rerank_top_n)
        hits = [
            self._hit(n, revision, candidates[locator], scores, selected)
            for n, (locator, scores) in enumerate(ranked[:k], start=1)
        ]
        return SearchResult(revision=revision, hits=hits, notices=notices)

    def select_documents(  # noqa: PLR0913 - the search contract's filters
        self,
        *,
        editions: Sequence[str] | None = None,
        roles: Sequence[str] | None = None,
        as_of: str | None = None,
        revision: int | None = None,
        permitted: Permitted | None = None,
        published_by: str | None = None,
        publication_known: bool = False,
        recorded_by: str | None = None,
    ) -> Selection:
        """The documents whose passages :meth:`search` ranks under these filters, with the
        notices it gives, decided from the documents' metadata alone (no passage is read): a
        document without passages counts too. Without ``revision``, the current development
        revision."""

        (as_of, published_by, recorded_by), problems = _checked_filters(
            roles, as_of, published_by, publication_known, recorded_by
        )
        if problems:
            raise PassageIndexError(problems)
        revision = (
            self.current_revision("development") if revision is None else revision
        )
        if revision is None:
            return Selection(
                revision=None,
                documents=[],
                notices=[
                    Notice(kind="no_index", text="Der Index enthält noch keine Revision.")
                ],
            )
        selected, notices = self._select(
            revision,
            editions,
            roles,
            as_of,
            permitted,
            dated=(published_by, publication_known, recorded_by),
        )
        return Selection(
            revision=revision,
            documents=[
                SelectedDocument(
                    **{name: d[name] for name in SelectedDocument.model_fields}
                )
                for d in selected.values()
            ],
            notices=notices,
        )

    def _documents_with_validity(
        self, revision: int, permitted=None
    ) -> list[dict[str, Any]]:
        """The documents of a revision with their validity (from the dates of the revision's
        documents of the same role: a commentary ends where the next commentary starts, the
        handbook where the next handbook does), each with its page rows. ``permitted`` (sha256,
        edition, effective dates) -> bool decides from the documents' metadata which ones are
        read at all: the page rows of the others are never selected from the database."""
        documents, passages = self._snapshot(revision)
        counts: dict[str, int] = {}
        for sha in passages.values():
            counts[sha] = counts.get(sha, 0) + 1
        starts_of: dict[str, set[str]] = {}
        for d in documents.values():
            starts_of.setdefault(d["role"], set()).add(json.loads(d["effective_dates"])[0])
        settings_sha = self._revision(revision)["settings_sha256"]
        out = []
        for sha, d in sorted(
            documents.items(),
            key=lambda i: (
                json.loads(i[1]["effective_dates"])[0],
                i[1]["edition"],
                i[0],
            ),
        ):
            dates = json.loads(d["effective_dates"])
            if permitted is not None and not permitted(sha, d["edition"], self._every_date(d)):
                continue  # decided from its metadata: none of its rows is read
            later = sorted(s for s in starts_of[d["role"]] if s > max(dates))
            pages = [
                {**row, "status": page_status(row["status"])}
                for row in self._db.rows(
                    "SELECT page, status FROM {p}page WHERE document_sha256 = %s "
                    "AND settings_sha256 = %s ORDER BY page",
                    (sha, settings_sha),
                )
            ]
            out.append(
                {
                    **d,
                    "valid_from": dates[0],
                    "valid_to": later[0] if later else None,
                    "passages": counts.get(sha, 0),
                    "pages": pages,
                }
            )
        return out

    def _select(  # noqa: PLR0913 - one filter after the other, each with its notice
        self,
        revision: int,
        editions,
        roles,
        as_of,
        permitted=None,
        dated: tuple[str | None, bool, str | None] = (None, False, None),
    ):
        # validity as the whole revision has it; the documents not permitted stay unread
        documents = self._documents_with_validity(revision, permitted)
        notices: list[Notice] = []
        selected = documents
        if roles:
            selected = [d for d in selected if d["role"] in roles]
            if not selected:
                notices.append(
                    Notice(
                        kind="no_documents",
                        text=(
                            f"Keine Dokumente mit der Rolle {', '.join(roles)} in Revision {revision}."
                        ),
                    )
                )
        else:  # a supporting role is searched only when named
            selected = [d for d in selected if d["role"] not in SUPPORTING_ROLES]
        published_by, publication_known, recorded_by = dated
        if published_by is not None or publication_known:
            before = selected
            selected = [
                d
                for d in selected
                if (d["publication_date"] is None and not publication_known)
                or (
                    d["publication_date"] is not None
                    and (published_by is None or d["publication_date"] <= published_by)
                )
            ]
            if before and not selected:
                bound = f" bis {published_by}" if published_by is not None else ""
                text = (
                    f"Keine Dokumente mit bekanntem Veröffentlichungsdatum{bound}"
                    if publication_known
                    else f"Keine Dokumente veröffentlicht{bound}"
                )
                notices.append(
                    Notice(kind="no_documents", text=f"{text} in Revision {revision}.")
                )
        if recorded_by is not None:
            before = selected
            selected = [d for d in selected if d["recorded_at"][:10] <= recorded_by]
            if before and not selected:
                notices.append(
                    Notice(
                        kind="no_documents",
                        text=(
                            f"Keine Dokumente bis {recorded_by} in den Index aufgenommen "
                            f"(Revision {revision})."
                        ),
                    )
                )
        if editions:
            for edition in dict.fromkeys(editions):
                if not any(d["edition"] == edition for d in documents):
                    notices.append(
                        Notice(
                            kind="edition_not_indexed",
                            edition=edition,
                            text=f"Fassung {edition}: nicht im Index.",
                        )
                    )
            # a supporting document (of no edition) applies to an edition it is in force on
            starts = {
                d["valid_from"]
                for d in documents
                if d["edition"] in editions and d["role"] not in SUPPORTING_ROLES
            }
            selected = [
                d
                for d in selected
                if d["edition"] in editions
                or (
                    d["role"] in SUPPORTING_ROLES
                    and any(
                        d["valid_from"] <= day and (d["valid_to"] is None or day < d["valid_to"])
                        for day in starts
                    )
                )
            ]
        if as_of is not None:
            in_force = [
                d
                for d in selected
                if d["valid_from"] <= as_of
                and (d["valid_to"] is None or as_of < d["valid_to"])
            ]
            for edition in dict.fromkeys(editions or ()):
                if any(d["edition"] == edition for d in selected) and not any(
                    d["edition"] == edition for d in in_force
                ):
                    notices.append(
                        Notice(
                            kind="edition_not_in_force",
                            edition=edition,
                            text=(f"Fassung {edition}: gilt am {as_of} nicht."),
                        )
                    )
            if selected and not in_force and not editions:
                notices.append(
                    Notice(
                        kind="nothing_in_force",
                        text=f"Am {as_of} gilt keine Fassung im Index.",
                    )
                )
            selected = in_force
        for d in selected:
            if d["passages"] == 0:
                notices.append(
                    Notice(
                        kind="edition_without_passages",
                        edition=d["edition"],
                        document_sha256=d["document_sha256"],
                        role=d["role"],
                        text=(
                            f"Fassung {d['edition']} ({d['role']}): keine Passagen im Index, "
                            "kein Text mit nummerierten Abschnitten erkannt."
                        ),
                    )
                )
            for page in d["pages"]:
                if page["status"] == NOT_MACHINE_READABLE:
                    notices.append(
                        Notice(
                            kind="page_not_machine_readable",
                            edition=d["edition"],
                            document_sha256=d["document_sha256"],
                            page=page["page"],
                            role=d["role"],
                            text=(
                                f"Fassung {d['edition']} ({d['role']}), Seite {page['page']}: "
                                f"{NOT_MACHINE_READABLE}."
                            ),
                        )
                    )
        if not selected and not notices:  # never silently empty
            text = (
                f"Keine Dokumente mit den gewählten Filtern in Revision {revision}."
                if documents
                else f"Keine Dokumente in Revision {revision}, die diese Suche lesen darf."
            )
            notices.append(Notice(kind="no_documents", text=text))
        return {d["document_sha256"]: d for d in selected}, notices

    def _candidates(self, revision: int, selected: dict[str, dict]) -> dict[str, dict]:
        condition, params = self._db.any_of("p.document_sha256", sorted(selected))
        rows = self._db.rows(
            "SELECT p.*, " + self._db.vector_select + " FROM {p}revision_passage m "
            "JOIN {p}passage p ON p.passage_key = m.passage_key "
            "JOIN {p}embedding e ON e.indexed_sha256 = p.indexed_sha256 AND e.model = %s "
            "WHERE m.revision_id = %s AND " + condition,
            [
                json.loads(self._revision(revision)["settings"])["embedding_model"],
                revision,
                *params,
            ],
        )
        return {
            r["locator"]: {
                **r,
                "edition": selected[r["document_sha256"]]["edition"],
                "vector": self._db.vector_value(r["vector"]),
            }
            for r in rows
        }

    def _rank(
        self,
        query: str,
        candidates: dict[str, dict],
        method: str,
        reranker: Reranker | None,
        top_n: int,
    ) -> list[tuple[str, Scores]]:
        def indexed(row: dict) -> str:
            return (
                row["text"]
                if row["context"] is None
                else f"{row['context']} {row['text']}"
            )

        texts = {locator: indexed(row) for locator, row in candidates.items()}
        pool = [
            _Candidate(locator, candidates[locator]["edition"], texts[locator])
            for locator in sorted(candidates)
        ]
        vectors = {texts[loc]: row["vector"] for loc, row in candidates.items()}
        retriever = retrieval.Retriever(
            pool, embedder=_StoredVectors(vectors, self._embedder.embed_query(query))
        )
        editions = list(retriever.editions)
        bm25 = retriever.rank(query, method="bm25", editions=editions)
        dense = retriever.rank(query, method="dense", editions=editions)
        fused = retrieval.fuse(
            [[h.passage_id for h in bm25], [h.passage_id for h in dense]]
        )
        score = {
            "bm25": {h.passage_id: h.score for h in bm25},
            "dense": {h.passage_id: h.score for h in dense},
            "rrf": {h.passage_id: h.score for h in fused},
        }
        order = [
            h.passage_id
            for h in {"bm25": bm25, "dense": dense, "hybrid": fused}[method]
        ]
        rerank: dict[str, float] = {}
        if reranker is not None:
            head = order[:top_n]
            values = reranker.score(query, [texts[loc] for loc in head])
            rerank = {loc: float(v) for loc, v in zip(head, values, strict=True)}
            order = sorted(head, key=lambda loc: (-rerank[loc], loc)) + order[top_n:]
        return [
            (
                loc,
                Scores(
                    bm25=score["bm25"][loc],
                    dense=score["dense"][loc],
                    rrf=score["rrf"][loc],
                    rerank=rerank.get(loc),
                ),
            )
            for loc in order
        ]

    def _hit(
        self,
        rank: int,
        revision: int,
        row: dict,
        scores: Scores,
        selected: dict[str, dict],
    ) -> Hit:
        d = selected[row["document_sha256"]]
        return Hit(
            rank=rank,
            passage_key=row["passage_key"],
            locator=row["locator"],
            revision=revision,
            document_sha256=row["document_sha256"],
            document_revision=d["url_revision"],
            source_url=d["source_url"],
            role=d["role"],
            edition=d["edition"],
            publication_date=d["publication_date"],
            recorded_at=d["recorded_at"],
            valid_from=d["valid_from"],
            valid_to=d["valid_to"],
            page=row["page"],
            page_label=row["page_label"],
            section=row["section"],
            section_title=row["section_title"],
            codes=tuple(json.loads(row["codes"])),
            text=row["text"],
            context=row["context"],
            scores=scores,
        )

    # --- citations and coverage -----------------------------------------------------------

    def resolve(self, revision: int, passage_key: str) -> Citation:
        """The passage ``passage_key`` as revision ``revision`` held it, and what became of it.

        A passage no longer in the current revision of its kind carries the note
        «ersetzt in Revision N» when a corrected document replaced it in revision N, or
        «entfernt in Revision N» when it was withdrawn (a locked source or section).
        """

        info = self._revision(revision)
        members = self._db.rows(
            "SELECT p.*, d.url_revision, d.source_url, d.edition, d.role FROM "
            "{p}revision_passage m JOIN {p}passage p ON p.passage_key = m.passage_key JOIN "
            "{p}document d ON d.document_sha256 = p.document_sha256 "
            "WHERE m.revision_id = %s AND m.passage_key = %s",
            (revision, passage_key),
        )
        if not members:
            raise PassageIndexError(
                [f"passage {passage_key} is not in revision {revision}"]
            )
        row = members[0]
        current = self.current_revision(info["kind"])
        replaced_in = note = successor_key = None
        unchanged = None
        if current is None or not self._member(current, passage_key):
            later = self._db.rows(
                "SELECT MIN(r.revision_id) AS n FROM {p}revision r WHERE r.kind = %s AND "
                "r.revision_id > %s AND NOT EXISTS (SELECT 1 FROM {p}revision_passage m WHERE "
                "m.revision_id = r.revision_id AND m.passage_key = %s)",
                (info["kind"], revision, passage_key),
            )[0]["n"]
            replaced_in = later
            successors = self._db.rows(
                "SELECT d.document_sha256 FROM {p}document d JOIN {p}revision_document m ON "
                "m.document_sha256 = d.document_sha256 WHERE d.supersedes = %s AND "
                "m.revision_id = %s",
                (row["document_sha256"], later),
            )
            if successors:
                note = f"ersetzt in Revision {later}"
                same = self._db.rows(
                    "SELECT p.passage_key, p.indexed_sha256 FROM {p}revision_passage m JOIN "
                    "{p}passage p ON p.passage_key = m.passage_key WHERE m.revision_id = %s AND "
                    "p.document_sha256 = %s AND p.locator = %s",
                    (later, successors[0]["document_sha256"], row["locator"]),
                )
                if same:
                    successor_key = same[0]["passage_key"]
                    unchanged = same[0]["indexed_sha256"] == row["indexed_sha256"]
            else:
                note = f"entfernt in Revision {later}"
        return Citation(
            revision=revision,
            passage_key=passage_key,
            locator=row["locator"],
            text=row["text"],
            context=row["context"],
            page=row["page"],
            page_label=row["page_label"],
            section=row["section"],
            document_sha256=row["document_sha256"],
            document_revision=row["url_revision"],
            source_url=row["source_url"],
            edition=row["edition"],
            role=row["role"],
            current_revision=current,
            replaced_in=replaced_in,
            note=note,
            successor_key=successor_key,
            successor_text_unchanged=unchanged,
        )

    def _member(self, revision: int, passage_key: str) -> bool:
        return bool(
            self._db.rows(
                "SELECT 1 AS x FROM {p}revision_passage WHERE revision_id = %s "
                "AND passage_key = %s",
                (revision, passage_key),
            )
        )

    def titles(self, shas: Sequence[str]) -> dict[str, str | None]:
        """The title the index kept for each of ``shas`` (as its entry declared it and the index
        found it on its first page, else as the index read it from the checked bytes at ingest;
        None when it kept none), selected for those documents alone: call it only with documents
        the caller has admitted, since a title can be text of the document."""
        condition, params = self._db.any_of("document_sha256", list(shas))
        return {
            r["document_sha256"]: r["title"]
            for r in self._db.rows(
                f"SELECT document_sha256, title FROM {{p}}document WHERE {condition}", params
            )
        }

    def held(self, revision: int | None = None) -> list[HeldDocument]:
        """The documents a revision (default: the current development one) holds, from their
        metadata alone: what a lock needs to decide which to withdraw, without reading a row of
        their pages or passages."""
        revision = (
            self.current_revision("development") if revision is None else revision
        )
        documents, _ = self._snapshot(revision)
        return [
            HeldDocument(
                document_sha256=d["document_sha256"],
                role=d["role"],
                edition=d["edition"],
                effective_dates=self._every_date(d),
            )
            for _, d in sorted(documents.items())
        ]

    def coverage(self, revision: int | None = None, permitted=None) -> Coverage:
        """Per document of a revision (default: the current development one) what it covers.
        ``permitted`` (sha256, edition, effective dates) -> bool: only those documents, the page
        rows of the others never read (:meth:`held` lists them all from metadata alone)."""

        revision = (
            self.current_revision("development") if revision is None else revision
        )
        if revision is None:
            return Coverage(
                revision=None, kind=None, documents=[], passages_by_edition={}
            )
        kind = self._revision(revision)["kind"]
        _, passages = self._snapshot(revision)
        on_page: dict[str, set[int]] = {}
        for row in self._passage_rows(list(passages)):
            on_page.setdefault(row["document_sha256"], set()).add(row["page"])
        documents, by_edition = [], {}
        for d in self._documents_with_validity(revision, permitted):
            pages = on_page.get(d["document_sha256"], set())
            without: dict[str, list[int]] = {}
            for page in d["pages"]:
                if page["page"] not in pages and page["status"] != NOT_MACHINE_READABLE:
                    # A page whose passages the exclusion list keeps out says so.
                    reason = (
                        LOCKED_PAGE if page["status"] == "passages" else page["status"]
                    )
                    without.setdefault(reason, []).append(page["page"])
            documents.append(
                DocumentCoverage(
                    document_sha256=d["document_sha256"],
                    source_url=d["source_url"],
                    url_revision=d["url_revision"],
                    role=d["role"],
                    edition=d["edition"],
                    valid_from=d["valid_from"],
                    valid_to=d["valid_to"],
                    page_count=d["page_count"],
                    passages=d["passages"],
                    pages_with_passages=sorted(pages),
                    pages_not_machine_readable=[
                        p["page"]
                        for p in d["pages"]
                        if p["status"] == NOT_MACHINE_READABLE
                    ],
                    pages_without_passages=without,
                    excluded_sections=json.loads(d["excluded_parts"])["sections"],
                    excluded_pages=json.loads(d["excluded_parts"])["pages"],
                )
            )
            by_edition[d["edition"]] = by_edition.get(d["edition"], 0) + d["passages"]
        return Coverage(
            revision=revision,
            kind=kind,
            documents=documents,
            passages_by_edition=by_edition,
        )


def _checked_filters(
    roles: Sequence[str] | None,
    as_of: str | None,
    published_by: str | None,
    publication_known: object,
    recorded_by: str | None,
) -> tuple[tuple[str | None, str | None, str | None], list[str]]:
    """The date bounds of a search in one ISO spelling, and what is wrong with the filters."""

    problems = [
        f"unknown role {r!r}; known: {', '.join(ROLES)}" for r in roles or () if r not in ROLES
    ]
    bounds = {"as_of": as_of, "published_by": published_by, "recorded_by": recorded_by}
    for name, value in bounds.items():
        if value is None:
            continue
        try:
            # compared as text with the ISO dates of the index: one spelling for every date
            bounds[name] = date.fromisoformat(value).isoformat()
        except (TypeError, ValueError):
            problems.append(f"{name} {value!r} is not an ISO date")
    if type(publication_known) is not bool:
        problems.append("publication_known must be True or False")
    return (bounds["as_of"], bounds["published_by"], bounds["recorded_by"]), problems


def page_status(status: str) -> str:
    """A page row's status as its fixed codes, in the order it names them: ``passages``,
    NOT_MACHINE_READABLE, NO_PASSAGE, or the corpus parser's reasons (_PAGE_CODES) joined by "; ".
    A row an earlier index stored with a heading's words reads as its code alone."""
    if status in ("passages", NOT_MACHINE_READABLE, NO_PASSAGE):
        return status
    found = sorted((status.find(code), code) for code in _PAGE_CODES if code in status)
    return "; ".join(code for _, code in found) or NO_PASSAGE


def _locked_part(section: str | None, page: int, parts: dict[str, list]) -> bool:
    """Whether a passage lies in a locked section (or below one: ``2`` covers ``2.5``) or on a
    locked page. A passage without a section (a handbook footnote) cannot be placed in or out of
    one: it is locked whenever any section of its document is (fail closed)."""

    if page in parts["pages"]:
        return True
    if section is None:
        return bool(parts["sections"])
    return any(section == s or section.startswith(f"{s}.") for s in parts["sections"])


def _heading_pages_from(pieces: Sequence[_Piece]) -> dict[str | None, int]:
    """For each section, the first page its heading may stand on: the page of the passage of
    a section before the section's first one in reading order (locked ones included), since the
    heading follows that text; page 1 for the first section. A footnote (no section) stands
    below the text of its page, so it never moves that page past a heading."""

    start: dict[str | None, int] = {}
    previous = 1
    for p in sorted(pieces, key=lambda p: p.page):  # stable: reading order within a page
        start.setdefault(p.section, previous)
        previous = p.page if p.section is not None else previous
    return start


def _title_maybe_locked(
    section: str | None, page: int, heading_from: dict[str | None, int], parts: dict[str, list]
) -> bool:
    """Whether the section title a kept passage carries may be printed on a locked page: a
    passage continuing its section from an earlier page carries the heading of that page, which
    may also stand at the foot of a page, above a page without text. Fail closed: true when a
    locked page lies anywhere from the first page the heading may stand on to the page before
    this one."""

    if section is None:
        return False
    return any(q in parts["pages"] for q in range(heading_from[section], page))


def _outcome(source: Source, action: str, **fields: object) -> DocumentOutcome:
    return DocumentOutcome(
        action=action,
        source_url=source.source_url,
        document_sha256=source.sha256,
        edition=source.edition,
        role=source.role,
        **fields,
    )
