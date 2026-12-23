"""The evidence answer (Belegantwort): an answer that code builds from stored, checked evidence.

No model writes, orders, checks or judges anything on this path, and this module imports none: not
the provider, not the release gate, not a judge. Every domain display of the console's answer view
renders from one object of this module (``EvidenceAnswer``, versioned, unknown fields refused), and
the object holds only

* official values (VALUE): tax points of the two frozen records, shown as changed only where the
  amendment row states that pair and both list editions confirm their value, as unchanged only with
  two equal confirmed values; a difference is marked as calculated;
* official texts (TEXT): the wording of one column in both list workbooks, read from the
  hash-checked workbook rows themselves, never from the brief's copy;
* commentary sentences Erhan approved (COMMENTARY): each one under its role, with the bridge that
  makes its link to the asked change visible, read from the passages of the comparison's index
  revision and shown only while every bound hash and span still matches;
* fixed notices (NOTICE) from a closed list, where evidence or an approval is missing;
* the state of the check (``Check``) of each block's target, from the rows the approvals file keeps
  for it: whether the approval sheet searched the target, how many sentences it found, how each was
  decided (shown, read and not shown, an approval that no longer holds, undecided) and why one
  could not be put before the author, by class (no visible link to the position, the page check
  failed, the cut or the place is not certain). A role notice carries that state as its case.

The order is fixed: per position VALUE, TEXT, then the roles in the order of ``ROLES``; the pair's
elements last; each block's check after its elements. Within one role the sentences stand in the
order of the commentary (``_place``), whatever the order of their rows. Which sentences were found,
decided or blocked is shown only as these counts and classes: no text, page or row ID of a sentence that is
not approved stands anywhere in the answer. The simple search
(``SEARCH_WAY``) only records whether it found the parts of an approved sentence; it never decides
what is shown.
"""

from __future__ import annotations

import difflib
import hashlib
import re
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

import evidence_cut

SCHEMA = "evidence-answer/1"
APPROVALS_SCHEMA = "approvals/1"
SEARCH_WAY = "Einfache Suche, 10 Passagen, keine Nachsuche"
SEARCH_K = 10
MODEL = "ohne Modell"
# the columns the workbook cell reader offers (analyst_api._ROW_COLUMNS): a text change of another
# column has no original to open here, so it is reported as open
READABLE_COLUMNS = ("Bezeichnung", "Limitationen", "Bemerkungen")
ROLES = ("grund", "inkrafttreten", "folge", "zusammenhang", "vorgeschichte")
ROLE_HEADINGS = {
    "grund": "Grund der Änderung",
    "inkrafttreten": "Inkrafttreten",
    "folge": "Folge und weiteres Vorgehen laut Kommentar",
    "zusammenhang": "Zusammenhang der beiden Positionen",
    "vorgeschichte": "Vorgeschichte laut Kommentar, kein aktueller Entscheid",
}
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
# the closed list of notices: their texts are fixed, a notice carries only its code and the place
# it stands for (a position, a column, a reference date)
NOTICES = {
    "comparison_stale": "Vergleich veraltet: diese Antwort wird nicht aus ihm gebaut",
    "comparison_unknown": "Vergleich unbekannt",
    "position_stale": "Daten dieser Position veraltet: ihr Inhalt wird zurückgehalten",
    "position_missing": "Position nicht im Vergleich",
    "value_unconfirmed": "Taxpunkte nicht von beiden Listenfassungen und der Änderung bestätigt",
    "text_unconfirmed": "Text der Arbeitsmappe nicht bestätigt",
    "column_not_offered": "Spalte im Original hier nicht anzeigbar: Änderung offen",
    "no_reason": "Kein freigegebener Grund vorhanden",
    "no_in_force": "Kein Inkrafttreten für diese Änderung freigegeben",
    "no_connection": "Kein freigegebener Zusammenhang vorhanden",
    "no_history": "Keine freigegebene Vorgeschichte vorhanden",
    "approval_void": "Eine Freigabe passt nicht mehr zu den Quellen und wird nicht gezeigt",
    "pair_withheld": "Zusammenhang zurückgehalten: eine Position ist veraltet",
    "pair_missing": "Zusammenhang zurückgehalten: eine Position fehlt im Vergleich",
    "search_unavailable": "Suche nicht ausgeführt",
}
NoticeCode = Literal[
    "comparison_stale",
    "comparison_unknown",
    "position_stale",
    "position_missing",
    "value_unconfirmed",
    "text_unconfirmed",
    "column_not_offered",
    "no_reason",
    "no_in_force",
    "no_connection",
    "no_history",
    "approval_void",
    "pair_withheld",
    "pair_missing",
    "search_unavailable",
]
# the state of the check of one target's commentary sentences (``Check``), a closed list: the
# block states it once, each role notice of that block carries it as its case. It speaks of the rows
# of that target («hierzu»), never of the whole sheet, and never says that an answer is complete against
# the commentary: that is judged at the original (Erhan's finding of 23 December 2026)
CHECK_STATES = {
    "not_checked": "Nicht geprüft: für diese Frage gibt es keinen Freigabebogen",
    "nothing_found": "Nichts gefunden: der Freigabebogen fand keinen Satz des Kommentars zu dieser Frage",
    "complete": "Im Freigabebogen entschieden: Zu jedem Satz, der hierzu im Bogen steht, liegt ein Entscheid vor",
    "incomplete": "Im Freigabebogen nicht alles entschieden: Nicht jeder Satz, der hierzu im Bogen steht, konnte vorgelegt oder entschieden werden",
}
CheckState = Literal["not_checked", "nothing_found", "complete", "incomplete"]
# the counts of a check, in the order the console shows them, with their fixed labels: the target's
# sentences on the approval sheet (not the commentary's, and not what the search ranked), how each
# was decided, and why a sentence could not be put before the author
CHECK_COUNTS = {
    "found": "Sätze im Freigabebogen",
    "shown": "gezeigt",
    "not_shown": "gelesen und nicht gezeigt",
    "void": "freigegeben, passt nicht mehr zu den Quellen",
    "undecided": "noch nicht entschieden",
    "no_link": "nicht vorlegbar: keine sichtbare Verbindung zur Position",
    "page_check": "nicht vorlegbar: Seitenprüfung fehlgeschlagen",
    "cut": "nicht vorlegbar: Satzgrenze oder Stelle nicht sicher",
}
CHECK_HEADING = "Stand des Freigabebogens"
_PAIR_ROLES = ("zusammenhang", "vorgeschichte")
# the notice that stands where a role has no approved sentence; "folge" has none: the approval sheet
# offers it on declared rows only (approval_sheet.FOLLOW_UPS and SECTION_SENTENCES), so its absence
# says nothing
_ROLE_NOTICE = {
    "grund": "no_reason",
    "inkrafttreten": "no_in_force",
    "zusammenhang": "no_connection",
    "vorgeschichte": "no_history",
}
SOURCE_LABELS = {
    "amendment_pdf": "Amtliche Änderung (PDF)",
    "full_list_pdf": "Analysenliste (PDF)",
    "full_list_xlsx": "Analysenliste (Arbeitsmappe)",
    "commentary_pdf": "Kommentar des BAG (PDF)",
}
_NUMBER = re.compile(r"\d+(?:\.\d+)?")
# a position number of the list (``4700.00``): a section title that names one belongs to it
POSITION_NUMBER = re.compile(r"\b\d{4}\.\d{2}\b")
# what a section bridge (e) shows, and what it does not
SECTION_BRIDGE_LIMIT = (
    "Das zeigt, dass der Gegenstand des Abschnitts diese Position einschliesst, nicht, dass der "
    "Satz allein von dieser Position spricht."
)
_SHA = re.compile(r"[0-9a-f]{64}")


class NoModel:
    """A model port that refuses: this path reads stored passages and never embeds, counts or
    asks (the passage index is opened with it to read a revision's passages)."""

    def __call__(self, *args, **kwargs):
        """Refuse."""
        raise RuntimeError("no model on the evidence path")

    def __getattr__(self, name: str):
        raise RuntimeError("no model on the evidence path")


def long_date(iso: str) -> str:
    """1. Juli 2026 for 2026-07-01."""
    year, month, day = (int(x) for x in iso.split("-"))
    return f"{day}. {_MONTHS[month - 1]} {year}"


# --------------------------------------------------------------------------- #
# The object
# --------------------------------------------------------------------------- #


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ChangeId(_Strict):
    """One change of one position between two editions: the field, ``tax_points`` or
    ``text:<column>``."""

    position: str
    field: str
    from_edition: str
    to_edition: str

    @property
    def key(self) -> str:
        """The change's identity: position, field, both editions."""
        return f"{self.position}|{self.field}|{self.from_edition}|{self.to_edition}"


class SourceRef(_Strict):
    """Where an element can be seen in an original: a page with what to mark, or a workbook row."""

    kind: Literal["amendment_pdf", "full_list_pdf", "full_list_xlsx", "commentary_pdf"]
    label: str
    edition: str
    document_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    mode: Literal["row", "text", "cells"]
    page: int | None = None
    find: list[str] = []
    occurrence: int | None = None
    position: str | None = None
    cells: list[str] = []
    bag_url: str | None = None

    @model_validator(mode="after")
    def _fixed_label(self) -> SourceRef:
        if self.label != SOURCE_LABELS[self.kind]:
            raise ValueError("a source's label is the fixed one of its kind")
        return self


class FrozenRecord(_Strict):
    """The frozen record a shown value comes from: its edition, version and record hash, as the
    console shows beside a frozen value (read from the stored brief, never changed here)."""

    edition: str
    version: int = Field(ge=1)
    record_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class ValueCard(_Strict):
    kind: Literal["value"] = "value"
    position: str
    change: ChangeId | None
    unit: Literal["TP"] = "TP"
    state: Literal["geändert", "unverändert"]
    from_value: str
    to_value: str
    from_edition: str
    to_edition: str
    difference: str | None = None
    difference_label: Literal["berechnet"] | None = None
    frozen: list[FrozenRecord]
    sources: list[SourceRef]


# a word of a text cell: letters and digits, joined by a stop, hyphen, slash or comma inside
# (01.02.2026, B-CH, 42,5, www.bag.admin.ch/ref), or one sign of punctuation
_WORD = re.compile(r"[^\W_]+(?:[.\-/,][^\W_]+)*|[^\w\s]|_")
# the bound of a named difference: at most this many changed runs, each at most this many words
# on either side; beyond it the card states that the wording differs in several places
MAX_RUNS, MAX_RUN_WORDS = 3, 6
DIFFERENCE_TEXTS = {
    "several": "Der Wortlaut unterscheidet sich an mehreren Stellen: beide Fassungen stehen oben ganz",
    "same_words": "Gleicher Wortlaut: Abstände und Zeilenumbrüche zählen nicht als Unterschied",
}


class WordRun(_Strict):
    """One changed run of words: as the earlier cell spells it, and as the later one does (empty
    where words were only put in or only taken out)."""

    before: str
    after: str

    @model_validator(mode="after")
    def _short(self) -> WordRun:
        if self.before == self.after:
            raise ValueError("a run changes something")
        if max(len(_WORD.findall(self.before)), len(_WORD.findall(self.after))) > MAX_RUN_WORDS:
            raise ValueError("a run is short")
        return self


class TextDifference(_Strict):
    """What changed between a text card's two wordings, computed word by word from the two cells
    (``word_difference``): the changed runs where they are few and short, else a fixed statement."""

    state: Literal["runs", "several", "same_words"]
    runs: list[WordRun] = []
    text: str | None = None
    label: Literal["berechnet"] = "berechnet"

    @model_validator(mode="after")
    def _fixed(self) -> TextDifference:
        if self.state == "runs":
            if not 1 <= len(self.runs) <= MAX_RUNS or self.text is not None:
                raise ValueError("a named difference has its runs, at most MAX_RUNS, and no statement")
        elif self.runs or self.text != DIFFERENCE_TEXTS[self.state]:
            raise ValueError("a difference not named by runs is the fixed statement of its state")
        return self


def word_difference(before: str, after: str) -> TextDifference:
    """The difference of two wordings by words: a line break or other spacing is none. A run is
    shown as its own cell spells it, its words from the first to the last changed one, spacing
    made single."""
    a, b = list(_WORD.finditer(before)), list(_WORD.finditer(after))
    matcher = difflib.SequenceMatcher(None, [m.group() for m in a], [m.group() for m in b], autojunk=False)

    def spelled(words: list, text: str) -> str:
        return " ".join(text[words[0].start() : words[-1].end()].split()) if words else ""

    runs = [
        (spelled(a[i1:i2], before), spelled(b[j1:j2], after), max(i2 - i1, j2 - j1))
        for tag, i1, i2, j1, j2 in matcher.get_opcodes()
        if tag != "equal"
    ]
    if not runs:
        return TextDifference(state="same_words", text=DIFFERENCE_TEXTS["same_words"])
    if len(runs) > MAX_RUNS or any(n > MAX_RUN_WORDS for *_, n in runs):
        return TextDifference(state="several", text=DIFFERENCE_TEXTS["several"])
    return TextDifference(state="runs", runs=[WordRun(before=x, after=y) for x, y, _ in runs])


class TextCard(_Strict):
    kind: Literal["text"] = "text"
    position: str
    change: ChangeId
    column: str
    from_cell: str
    to_cell: str
    from_text: str
    to_text: str
    label: Literal["Aus den beiden Listenfassungen übernommen"] = (
        "Aus den beiden Listenfassungen übernommen"
    )
    difference: TextDifference  # computed from from_text and to_text, marked "berechnet"
    sources: list[SourceRef]

    @model_validator(mode="after")
    def _computed(self) -> TextCard:
        if self.difference != word_difference(self.from_text, self.to_text):
            raise ValueError("a text card's difference is the one its two wordings give")
        return self


class SegmentRef(_Strict):
    """One approved part of a commentary sentence, as the approval binds it."""

    document_sha256: str
    edition: str
    section: str
    page: int
    occurrence: int
    passage_id: str
    start: int
    end: int
    sha256: str


class Bridge(_Strict):
    """What makes the sentence's link to a position visible to the reader."""

    kind: Literal["a", "b", "c", "d", "e"]
    position: str
    label: str
    text: str | None = None
    sources: list[SourceRef] = []


class CommentaryCard(_Strict):
    kind: Literal["commentary"] = "commentary"
    role: Literal["grund", "inkrafttreten", "folge", "zusammenhang", "vorgeschichte"]
    role_heading: str
    positions: list[str]
    changes: list[ChangeId]
    text: str
    segments: list[SegmentRef]
    bridges: list[Bridge]
    sources: list[SourceRef]
    approval: str
    found: Literal["alle Teile", "einzelne Teile", "kein Teil", "nicht ermittelt"]

    @model_validator(mode="after")
    def _heading(self) -> CommentaryCard:
        if self.role_heading != ROLE_HEADINGS[self.role]:
            raise ValueError("a role's heading is fixed")
        return self


class Notice(_Strict):
    kind: Literal["notice"] = "notice"
    code: NoticeCode
    text: str
    position: str | None = None
    column: str | None = None
    reference: str | None = None  # "Fassung vom 1. Juli 2026": a reference date as what it is
    check: CheckState | None = None  # a role notice's case: the state of its block's check
    check_text: str | None = None

    @model_validator(mode="after")
    def _fixed(self) -> Notice:
        if self.text != NOTICES[self.code]:
            raise ValueError("a notice's text is the fixed one of its code")
        if self.check is not None and self.code not in _ROLE_NOTICE.values():
            raise ValueError("only a role notice carries the case of its check")
        if self.check_text != (CHECK_STATES[self.check] if self.check is not None else None):
            raise ValueError("a case's text is the fixed one of its state")
        if self.reference is not None and not re.fullmatch(
            r"Fassung vom \d{1,2}\. [A-Za-zä]+ \d{4}", self.reference
        ):
            raise ValueError("a reference names an edition's date")
        return self


def notice(code: str, check: str | None = None, **where: str | None) -> Notice:
    return Notice(
        code=code, text=NOTICES[code], check=check, check_text=CHECK_STATES[check] if check else None, **where
    )


class CheckCounts(_Strict):
    """The rows the approvals file keeps for one target, counted: every one found is in exactly one
    of the other counts. A blocked row counts once, in the first of its classes: the page check,
    then an uncertain cut or place, then a missing link to the position."""

    found: int = Field(0, ge=0)
    shown: int = Field(0, ge=0)  # approved, and the approval holds in this answer
    not_shown: int = Field(0, ge=0)  # read by the author, "nicht zeigen"
    void: int = Field(0, ge=0)  # approved, the approval no longer holds
    undecided: int = Field(0, ge=0)
    no_link: int = Field(0, ge=0)
    page_check: int = Field(0, ge=0)
    cut: int = Field(0, ge=0)

    @model_validator(mode="after")
    def _adds_up(self) -> CheckCounts:
        if self.found != sum(getattr(self, k) for k in CHECK_COUNTS if k != "found"):
            raise ValueError("every row found is counted once")
        return self


class Check(_Strict):
    """The state of the check of one target's commentary sentences, from the approvals file's rows
    for it: counts and reason classes only, never a sentence, page or row ID that is not approved."""

    state: CheckState
    text: str
    counts: CheckCounts | None  # None only where the sheet did not search the target

    @model_validator(mode="after")
    def _consistent(self) -> Check:
        if self.text != CHECK_STATES[self.state]:
            raise ValueError("a check's text is the fixed one of its state")
        if (self.counts is None) != (self.state == "not_checked"):
            raise ValueError("a target the sheet searched has its counts, and only that one")
        if self.counts is not None and self.state != _check_state(self.counts):
            raise ValueError("a check's state is the one its counts give")
        return self


def _check_state(counts: CheckCounts) -> str:
    if counts.found == 0:
        return "nothing_found"
    open_ = counts.void + counts.undecided + counts.no_link + counts.page_check + counts.cut
    return "incomplete" if open_ else "complete"


Element = Annotated[ValueCard | TextCard | CommentaryCard | Notice, Field(discriminator="kind")]


class Question(_Strict):
    positions: list[str]  # sorted: a swapped order is the same question
    from_edition: str
    to_edition: str
    comparison_key: str


class Rank(_Strict):
    rank: int
    passage_id: str


class SearchRun(_Strict):
    positions: list[str]  # the asked positions the one question names (sorted)
    ranks: list[Rank]  # the retriever's own list, before anything is attached


class SearchInfo(_Strict):
    way: Literal["Einfache Suche, 10 Passagen, keine Nachsuche"] = SEARCH_WAY
    state: Literal["ausstehend", "ausgeführt", "nicht ermittelt"]
    index_schema: str | None = None
    index_revision: int | None = None
    runs: list[SearchRun] = []


class PositionBlock(_Strict):
    position: str
    current: bool
    elements: list[Element]
    # None where the position is withheld: counts beside a block that shows nothing would name
    # sentences as shown or void that the reader cannot see
    check: Check | None = None


class PairBlock(_Strict):
    positions: list[str]
    elements: list[Element]
    check: Check | None = None  # None where a position of the pair is withheld


class EvidenceAnswer(_Strict):
    schema_: Literal["evidence-answer/1"] = Field(SCHEMA, alias="schema")
    answer_id: str
    revision: int
    created_at: str
    mode: Literal["Mock", "Wiedergabe", "LIVE"]
    model: Literal["ohne Modell"] = MODEL
    question: Question
    search: SearchInfo
    positions: list[PositionBlock]
    pair: PairBlock | None
    notices: list[Notice]

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


# --------------------------------------------------------------------------- #
# VALUE and TEXT: from the brief's frozen records and checks, the workbook rows
# --------------------------------------------------------------------------- #


def _dec(value: str | None) -> Decimal | None:
    try:
        return Decimal(value) if value is not None else None
    except InvalidOperation:
        return None


def _anchor(payload: dict, claim: str, edition: str) -> dict | None:
    return next(
        (
            a
            for a in payload.get("anchors", [])
            if a.get("claim") == claim and a.get("edition") == edition and _SHA.fullmatch(
                a.get("document_sha256") or ""
            )
        ),
        None,
    )


def _row_source(anchor: dict, position: str) -> SourceRef:
    return SourceRef(
        kind=anchor["kind"],
        label=SOURCE_LABELS[anchor["kind"]],
        edition=anchor["edition"],
        document_sha256=anchor["document_sha256"],
        mode="row",
        page=anchor["page"],
        find=[position, *_NUMBER.findall(anchor.get("stated") or "")][: 1 + 2],
        bag_url=anchor.get("bag_url"),
    )


def _check(payload: dict, source: str, edition: str) -> dict | None:
    return next(
        (
            c
            for c in payload["item"].get("checks", [])
            if c.get("source") == source and c.get("edition") == edition
        ),
        None,
    )


def _frozen(payload: dict, start: str, end: str) -> list[FrozenRecord]:
    """The frozen records of ``start`` and ``end`` whose tax points the card shows, each with its
    version and full record hash; a record without them gets no chip (its value still stands)."""
    out = []
    for edition in (start, end):
        for record in payload.get("records", []):
            if record.get("edition") != edition:
                continue
            try:
                out.append(FrozenRecord(edition=edition, version=record.get("version"), record_hash=record.get("record_hash")))
            except ValueError:
                pass
            break
    return out


def value_card(payload: dict, start: str, end: str) -> ValueCard | Notice:
    """The tax points of one position, or the fixed notice when the sources do not confirm them.

    The values are those of the two frozen records. Changed: the amendment of ``end`` states
    exactly that pair, and the list PDFs of both editions each confirm their value. Unchanged: both
    records hold one value and both list PDFs confirm it. Anything else, a manipulated or missing
    value included, gives the notice and no card."""
    item = payload["item"]
    position = item["bag_code"]
    records = {r["edition"]: r.get("tax_points") for r in payload.get("records", [])}
    frozen = _frozen(payload, start, end)
    before, after = _dec(records.get(start)), _dec(records.get(end))
    if before is None or after is None:
        return notice("value_unconfirmed", position=position)
    lists = []
    for source, edition, value in (("list_pdf_from", start, before), ("list_pdf_to", end, after)):
        check = _check(payload, source, edition)
        anchor = _anchor(payload, source, edition)
        if (
            check is None
            or anchor is None
            or check.get("status") != "confirmed"
            or _dec(check.get("stated")) != value
            or _dec(anchor.get("stated")) != value
        ):
            return notice("value_unconfirmed", position=position)
        lists.append(_row_source(anchor, position))
    steps = [s for s in item.get("tax_point_steps", []) if s.get("edition") == end]
    if before == after:
        if steps or any(c.get("field") == "tax_points" for c in item.get("changes", [])):
            return notice("value_unconfirmed", position=position)
        return ValueCard(
            position=position,
            change=None,
            state="unverändert",
            from_value=records[start],
            to_value=records[end],
            from_edition=start,
            to_edition=end,
            frozen=frozen,
            sources=lists,
        )
    amendment = _check(payload, "official_amendment", end)
    anchor = _anchor(payload, "official_amendment", end)
    stated = _NUMBER.findall((amendment or {}).get("stated") or "")
    if (
        amendment is None
        or anchor is None
        or amendment.get("status") != "confirmed"
        or [_dec(x) for x in stated] != [before, after]
        or len(steps) != 1
        or [_dec(steps[0].get("from_value")), _dec(steps[0].get("to_value"))] != [before, after]
    ):
        return notice("value_unconfirmed", position=position)
    return ValueCard(
        position=position,
        change=ChangeId(position=position, field="tax_points", from_edition=start, to_edition=end),
        state="geändert",
        from_value=records[start],
        to_value=records[end],
        from_edition=start,
        to_edition=end,
        difference=f"{after - before:+}",
        difference_label="berechnet",
        frozen=frozen,
        sources=[_row_source(anchor, position), *lists],
    )


# a reader of one workbook row: (document SHA-256, position) -> {column: (cell, text)} or None
RowReader = Callable[[str, str], Mapping[str, tuple[str, str | None]] | None]
# a reader of one PDF page's lines of words (pdftotext on the checked bytes): (document SHA-256,
# page) -> the lines in reading order, or None when the page cannot be read
PageLines = Callable[[str, int], Sequence[Sequence[str]] | None]


def text_cards(payload: dict, start: str, end: str, rows: RowReader) -> list[TextCard | Notice]:
    """One card per text change of the brief whose wording both workbooks hold in the named cells;
    the wording shown is the workbooks', read from their rows. A column the cell reader does not
    offer is reported as open; a change the rows do not confirm gives the fixed notice."""
    item = payload["item"]
    position = item["bag_code"]
    printed = _amendment_row(payload, end)
    out: list[TextCard | Notice] = []
    for change in item.get("text_changes", []):
        column = change.get("column") or ""
        if column not in READABLE_COLUMNS:
            out.append(notice("column_not_offered", position=position, column=column))
            continue
        sides = []
        for edition, cell in ((start, change.get("from_cell")), (end, change.get("to_cell"))):
            anchor = _anchor(payload, "workbook", edition)
            row = rows(anchor["document_sha256"], position) if anchor else None
            held = (row or {}).get(column)
            if anchor is None or held is None or held[0] != cell or held[1] is None:
                sides = []
                break
            sides.append((anchor, cell, held[1]))
        if len(sides) != 2 or _norm(sides[0][2]) == _norm(sides[1][2]):
            out.append(notice("text_unconfirmed", position=position, column=column))
            continue
        out.append(
            TextCard(
                position=position,
                change=ChangeId(
                    position=position, field=f"text:{column}", from_edition=start, to_edition=end
                ),
                column=column,
                from_cell=sides[0][1],
                to_cell=sides[1][1],
                from_text=sides[0][2],
                to_text=sides[1][2],
                difference=word_difference(sides[0][2], sides[1][2]),
                sources=[
                    *printed,
                    *(
                        SourceRef(
                            kind="full_list_xlsx",
                            label=SOURCE_LABELS["full_list_xlsx"],
                            edition=a["edition"],
                            document_sha256=a["document_sha256"],
                            mode="cells",
                            position=position,
                            cells=[c],
                            bag_url=a.get("bag_url"),
                        )
                        for a, c, _ in sides
                    ),
                ],
            )
        )
    return out


def _amendment_row(payload: dict, end: str) -> list[SourceRef]:
    """The amendment's row of the position (the page the official change prints it on), where the
    brief's check confirms it there: the text change's official place beside the workbook cells.
    The changed wording itself is not searched on that page (a struck digit and its replacement
    read as one number), the row is marked by its position and the tax points it states."""
    check = _check(payload, "official_amendment", end)
    anchor = _anchor(payload, "official_amendment", end)
    if check is None or anchor is None or check.get("status") != "confirmed" or not anchor.get("page"):
        return []
    return [_row_source(anchor, payload["item"]["bag_code"])]


def _norm(text: str) -> str:
    return " ".join(text.split())


def changes(payload: dict, start: str, end: str) -> list[ChangeId]:
    """The changes an approval can be bound to: the tax points the brief steps, each text change."""
    item = payload["item"]
    position = item["bag_code"]
    out = []
    if any(s.get("edition") == end for s in item.get("tax_point_steps", [])):
        out.append(ChangeId(position=position, field="tax_points", from_edition=start, to_edition=end))
    for change in item.get("text_changes", []):
        out.append(
            ChangeId(
                position=position,
                field=f"text:{change.get('column')}",
                from_edition=start,
                to_edition=end,
            )
        )
    return out


# --------------------------------------------------------------------------- #
# Approvals: read from the approvals file, valid only while every bound value still holds
# --------------------------------------------------------------------------- #


def _segment_holds(seg: dict, records: Mapping[str, dict]) -> bool:
    rec = records.get(seg.get("passage_id"))
    if rec is None:
        return False
    start, end = seg.get("start"), seg.get("end")
    if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(rec["text"])):
        return False
    text = rec["text"][start:end]
    return (
        rec.get("document_sha256") == seg.get("document_sha256")
        and rec.get("edition") == seg.get("edition")
        and rec.get("section") == seg.get("section")
        and rec.get("page") == seg.get("page")
        and hashlib.sha256(text.encode("utf-8")).hexdigest() == seg.get("sha256")
        and seg.get("occurrence") == _occurrence(seg, records)
    )


def _order(passage_id: str) -> tuple:
    """A passage's place in the reading order of its page: section, then main text before
    footnotes, then its number (``2026-07-01/p4/s2.3/2``)."""
    *_, section, n = passage_id.split("/")
    numbers = tuple(int(x) for x in re.findall(r"\d+", section))
    return (n.startswith("fn"), numbers, int(re.sub(r"\D", "", n) or 0))


def _place(row: dict) -> tuple:
    """Where an approved sentence begins in the reading order of its commentary: the page, then its
    passage's place on that page (``_order``, which knows no page), then the start in the passage.
    The edition comes first, so that sentences of two commentaries never mix."""
    first = row["segments"][0]
    return (first["edition"], first["page"], _order(first["passage_id"]), first["start"])


def _occurrence(seg: dict, records: Mapping[str, dict]) -> int:
    """Which of the equal texts on its page the segment is, counted from 0 in reading order: the
    page view marks that one (``occurrence``), so a date sentence that stands twice on a page is
    bound to its own place."""
    rec = records[seg["passage_id"]]
    text = rec["text"][seg["start"] : seg["end"]]
    count = 0
    for other in sorted(
        (r for r in records.values()
         if r.get("document_sha256") == rec.get("document_sha256") and r.get("page") == rec.get("page")),
        key=lambda r: _order(r["passage_id"]),
    ):
        stop = seg["start"] if other["passage_id"] == seg["passage_id"] else len(other["text"])
        at = other["text"].find(text)
        while 0 <= at and at + len(text) <= stop:
            count += 1
            at = other["text"].find(text, at + len(text))
        if other["passage_id"] == seg["passage_id"]:
            return count
    return -1


def _adjacent(sentence: Sequence[dict], neighbour: Sequence[dict], records: Mapping[str, dict]) -> bool:
    """The neighbour stands right before or right after the sentence, in the same passage, with
    nothing but space between them."""
    for left, right in ((neighbour[-1], sentence[0]), (sentence[-1], neighbour[0])):
        if left["passage_id"] == right["passage_id"] and left["end"] <= right["start"]:
            gap = records[left["passage_id"]]["text"][left["end"] : right["start"]]
            if not gap.strip():
                return True
    return False


def _text(segments: Sequence[dict], records: Mapping[str, dict]) -> str:
    return " ".join(records[s["passage_id"]]["text"][s["start"] : s["end"]] for s in segments)


def _carries(bridge: dict, text: str, rows: RowReader) -> bool:
    """The other sentence of a bridge d or e still carries the position: its number (a), or the
    designation the workbook row holds now in the bound cell (c)."""
    position = bridge.get("position")
    if bridge.get("carries") == "a":
        return position in text
    if bridge.get("carries") == "c":
        cell = bridge.get("cell") or {}
        held = rows(cell.get("document_sha256") or "", position)
        designation = (held or {}).get("Bezeichnung")
        return (
            designation is not None
            and designation[1] == cell.get("text")
            and bool(designation[1])
            and _norm(designation[1]) in _norm(text)
        )
    return False


def _section_bridge_holds(bridge: dict, row: dict, records: Mapping[str, dict], rows: RowReader) -> bool:
    """Bridge e still holds: the bridge sentence and the section's title hold (span and hash), both
    lie in the approved sentence's own document and section, the title is that section's title as
    its passages record it and still names no position, the bridge sentence is another sentence
    than the approved one, and it still carries the number or the designation the workbook row
    holds now."""
    segs, title = bridge.get("segments") or [], bridge.get("heading") or []
    if not segs or not title or not all(_segment_holds(s, records) for s in (*segs, *title)):
        return False
    own = {(s.get("document_sha256"), s.get("section")) for s in row["segments"]}
    if len(own) != 1 or {(s["document_sha256"], s["section"]) for s in (*segs, *title)} != own:
        return False
    if any(
        s["passage_id"] == r.get("passage_id") and s["start"] < r.get("end", -1) and r.get("start", -1) < s["end"]
        for s in segs
        for r in row["segments"]
    ):
        return False  # the approved sentence is no bridge to itself
    (section,) = {s for _, s in own}
    heading = _text(title, records)
    named = {
        _norm(f"{section} {records[s['passage_id']].get('section_title') or ''}")
        for s in (*title, *segs, *row["segments"])
    }
    if title[0]["start"] != 0 or named != {_norm(heading)} or POSITION_NUMBER.search(heading):
        return False
    return _carries(bridge, _text(segs, records), rows)


def _bridge_holds(bridge: dict, row: dict, records: Mapping[str, dict], rows: RowReader) -> bool:
    """A bridge still shows its link: the number in the sentence (a), a heading that names the
    position (b), the workbook row's designation in the sentence (c), the adjacent sentence that
    carries a or c (d), or another sentence of a section whose title names no position that
    carries a or c (e)."""
    position = bridge.get("position")
    sentence = _text(row["segments"], records)
    kind = bridge.get("kind")
    if kind == "e":
        return _section_bridge_holds(bridge, row, records, rows)
    if kind == "a":
        return position in sentence
    if kind == "b":  # the title of the sentence's own section
        segs = bridge.get("segments") or []
        own = {(s.get("document_sha256"), s.get("section")) for s in row["segments"]}
        return (
            bool(segs)
            and all(_segment_holds(s, records) for s in segs)
            and {(s.get("document_sha256"), s.get("section")) for s in segs} == own
            and position in _text(segs, records)
        )
    if kind == "c":
        cell = bridge.get("cell") or {}
        held = rows(cell.get("document_sha256") or "", position)
        designation = (held or {}).get("Bezeichnung")
        return (
            designation is not None
            and designation[0] == cell.get("cell")
            and designation[1] == cell.get("text")
            and bool(designation[1])
            and _norm(designation[1]) in _norm(sentence)
        )
    if kind == "d":
        segs = bridge.get("segments") or []
        if not segs or not all(_segment_holds(s, records) for s in segs):
            return False
        if not _adjacent(row["segments"], segs, records):
            return False
        return _carries(bridge, _text(segs, records), rows)
    return False


def valid(  # noqa: PLR0913 - the row and what it is bound to
    row: dict, *, key: str, records: Mapping[str, dict], rows: RowReader, asked: list[str],
          current_changes: Mapping[str, ChangeId]) -> bool:
    """Whether an approved row may stand in this answer: its comparison, its target (the asked
    single position or exactly the asked pair), its role (``Zusammenhang`` only for a pair, a pair
    only ``Zusammenhang`` or ``Vorgeschichte``), every bound change still a change of the brief,
    every segment's span and hash, the hash of the whole sentence they make, and one holding
    bridge per position."""
    if row.get("status") != "approved" or row.get("comparison_key") != key:
        return False
    target = sorted(row.get("target") or [])
    if target != sorted(asked) and not (len(target) == 1 and target[0] in asked):
        return False
    if len(target) == 2 and target != sorted(asked):
        return False
    if row.get("role") not in ROLES:
        return False
    if row["role"] == "zusammenhang" and len(target) != 2:
        return False  # a connection is the pair's
    if len(target) == 2 and row["role"] not in _PAIR_ROLES:
        return False  # a pair is offered its connection and its history, nothing else
    for change in row.get("changes") or []:
        known = current_changes.get(ChangeId(**change).key)
        if known is None:
            return False
    segments = row.get("segments") or []
    if not segments or not all(_segment_holds(s, records) for s in segments):
        return False
    if hashlib.sha256(_text(segments, records).encode("utf-8")).hexdigest() != row.get("text_sha256"):
        return False  # the approved sentence whole: no part of it left out, none swapped in
    bridges = row.get("bridges") or []
    if sorted(b.get("position") for b in bridges) != target:
        return False  # one bridge per position of the target
    return all(_bridge_holds(b, row, records, rows) for b in bridges)


# --------------------------------------------------------------------------- #
# Currency, in one place: the comparison, its index, every asked position's brief
# --------------------------------------------------------------------------- #


class Currency(_Strict):
    """Whether the answer may be built: ``comparison`` names the notice that replaces the whole
    answer (None: current); ``stale`` and ``missing`` the asked positions withheld."""

    comparison: Literal["comparison_stale", "comparison_unknown"] | None = None
    stale: list[str] = []
    missing: list[str] = []


def currency(  # noqa: PLR0913 - the comparison, its briefs and the current cuts
    comparison: dict | None,
    briefs: Mapping[str, dict | None],
    asked: Sequence[str],
    *,
    schema: str,
    brief_version: int,
    revision_held: bool,
) -> Currency:
    """The one check of currency: a comparison of an earlier index cut or brief derivation, or one
    whose index revision the store no longer holds, gives only its notice; a position whose brief is
    of an earlier derivation is withheld, the others stay."""
    if comparison is None:
        return Currency(comparison="comparison_unknown")
    summary = comparison.get("summary") or {}
    if (
        (summary.get("index") or {}).get("schema") != schema
        or (summary.get("derivation") or {}).get("brief_version") != brief_version
        or not revision_held
    ):
        return Currency(comparison="comparison_stale")
    stale, missing = [], []
    for position in asked:
        payload = briefs.get(position)
        if payload is None:
            missing.append(position)
        elif (payload.get("reason") or {}).get("brief_version") != brief_version:
            stale.append(position)
    return Currency(stale=stale, missing=missing)


# --------------------------------------------------------------------------- #
# The answer
# --------------------------------------------------------------------------- #


def _commentary_source(seg: dict, records: Mapping[str, dict], text: str) -> SourceRef:
    rec = records[seg["passage_id"]]
    url = rec.get("source_url")
    return SourceRef(
        kind="commentary_pdf",
        label=SOURCE_LABELS["commentary_pdf"],
        edition=seg["edition"],
        document_sha256=seg["document_sha256"],
        mode="text",
        page=seg["page"],
        find=[text],
        occurrence=seg["occurrence"],
        bag_url=f"{url}#page={seg['page']}" if url else None,
    )


def _bridge(bridge: dict, records: Mapping[str, dict], lines: PageLines | None) -> Bridge:
    """The bridge as the reader sees it: its heading or its neighbouring sentence stands as the page
    prints it, like the sentence of the card (_printed); each source finds its place by the stored text."""
    position, kind = bridge["position"], bridge["kind"]
    if kind == "a":
        return Bridge(kind="a", position=position, label=f"Die Nummer {position} steht im Satz")
    if kind == "b":
        segs = bridge["segments"]
        heading = _printed(segs, records, lines)
        return Bridge(
            kind="b",
            position=position,
            label=f"Der Titel von Abschnitt {segs[0]['section']} nennt {position}",
            text=heading,
            sources=[
                _commentary_source(s, records, records[s["passage_id"]]["text"][s["start"] : s["end"]])
                for s in segs
            ],
        )
    cell = bridge.get("cell") or {}
    workbook = (
        [
            SourceRef(
                kind="full_list_xlsx",
                label=SOURCE_LABELS["full_list_xlsx"],
                edition=cell["edition"],
                document_sha256=cell["document_sha256"],
                mode="cells",
                position=position,
                cells=[c for c in (cell.get("position_cell"), cell.get("cell")) if c],
            )
        ]
        if cell
        else []
    )
    if kind == "c":
        return Bridge(
            kind="c",
            position=position,
            label=(
                f"Bezeichnung der Position {position} laut Arbeitsmappe vom "
                f"{long_date(cell['edition'])}, Blatt {cell.get('sheet')}, Zellen "
                f"{cell.get('position_cell')} und {cell.get('cell')}"
            ),
            text=cell.get("text"),
            sources=workbook,
        )
    segs = bridge["segments"]
    sentence_sources = [
        _commentary_source(s, records, records[s["passage_id"]]["text"][s["start"] : s["end"]])
        for s in segs
    ]
    how = " mit der Nummer" if bridge.get("carries") == "a" else " mit der Bezeichnung"
    if kind == "e":
        title = bridge["heading"]
        heading = _printed(title, records, lines)
        section = title[0]["section"]
        return Bridge(
            kind="e",
            position=position,
            label=(
                f"Abschnittsbrücke: Der Titel von Abschnitt {section} «{heading[len(section) + 1 :]}» "
                f"nennt keine Position. Ein anderer Satz dieses Abschnitts nennt {position}{how}. "
                f"{SECTION_BRIDGE_LIMIT}"
            ),
            text=_printed(segs, records, lines),
            sources=sentence_sources
            + [
                _commentary_source(s, records, records[s["passage_id"]]["text"][s["start"] : s["end"]])
                for s in title
            ]
            + workbook,
        )
    return Bridge(
        kind="d",
        position=position,
        label=f"Der Satz daneben nennt {position}{how}",
        text=_printed(segs, records, lines),
        sources=sentence_sources + workbook,
    )


def _found(row: dict, search: SearchInfo) -> str:
    """Whether the one search of the question ranked the sentence's passages in its top 10."""
    if search.state != "ausgeführt":
        return "nicht ermittelt"
    ranked = {r.passage_id for run in search.runs for r in run.ranks}
    parts = {s["passage_id"] for s in row["segments"]}
    hit = parts & ranked
    return "alle Teile" if hit == parts else ("einzelne Teile" if hit else "kein Teil")


def _printed(segs: Sequence[dict], records: Mapping[str, dict], lines: PageLines | None) -> str:
    """The approved sentence, or a bridge's heading or neighbouring sentence, as its pages print it
    (evidence_cut.printed: a hyphen the stored passages lost at a line break before a capital stands
    again); the stored text where a page cannot be read. The approval stays bound to the stored text
    and its hash."""
    parts = []
    for s in segs:
        stored = records[s["passage_id"]]["text"][s["start"] : s["end"]]
        page = lines(s["document_sha256"], s["page"]) if lines else None
        parts.append(evidence_cut.printed(page, stored, s.get("occurrence") or 0) if page else stored)
    return " ".join(parts)


def _card(row: dict, records: Mapping[str, dict], search: SearchInfo, lines: PageLines | None) -> CommentaryCard:
    segs = row["segments"]
    return CommentaryCard(
        role=row["role"],
        role_heading=ROLE_HEADINGS[row["role"]],
        positions=sorted(row["target"]),
        changes=[ChangeId(**c) for c in row.get("changes") or []],
        text=_printed(segs, records, lines),
        segments=[SegmentRef(**{k: s[k] for k in SegmentRef.model_fields}) for s in segs],
        bridges=[_bridge(b, records, lines) for b in sorted(row["bridges"], key=lambda b: b["position"])],
        sources=[
            _commentary_source(s, records, records[s["passage_id"]]["text"][s["start"] : s["end"]])
            for s in segs
        ],
        approval=f"{row.get('sheet')}:{row['row_id']}",
        found=_found(row, search),
    )


# the fixed beginnings of the problems the sheet writes for a blocked row (approval_sheet.state,
# evidence_cut.checked), and of the reader's own refusal, which names no class
_PAGE_CHECK, _NO_LINK, _REFUSED = "Seitenprüfung:", "Keine Brücke zu ", "abgelehnt:"


def _blocked_class(reason: str | None) -> str:
    """The one class of a blocked row, from the problems its reason joins: the page check failed,
    then an uncertain cut or place (any other problem), then no link to the position."""
    parts = [p for p in (reason or "").split("; ") if p and not p.startswith(_REFUSED)]
    if any(p.startswith(_PAGE_CHECK) for p in parts):
        return "page_check"
    if not parts or any(not p.startswith(_NO_LINK) for p in parts):
        return "cut"
    return "no_link"


def _target_check(target: Sequence[str], approvals: Mapping, held: Callable[[dict], bool]) -> Check:
    """The state of the check of one target, from the rows the approvals file keeps for it. The
    sheet searched a target that its file names (``targets``) or that has a row there (a file
    written before ``targets`` names none); any other target is not checked, never "nothing
    found"."""
    wanted = sorted(target)
    mine = [r for r in approvals.get("rows") or [] if sorted(r.get("target") or []) == wanted]
    covered = [
        sorted(t)
        for t in approvals.get("targets") or []
        if isinstance(t, list) and all(isinstance(p, str) for p in t)
    ]
    if not mine and wanted not in covered:
        return Check(state="not_checked", text=CHECK_STATES["not_checked"], counts=None)
    n = dict.fromkeys(CHECK_COUNTS, 0)
    for row in mine:
        n["found"] += 1
        status = row.get("status")
        if status == "approved":
            n["shown" if held(row) else "void"] += 1
        elif status == "nicht zeigen":
            n["not_shown"] += 1
        elif status == "blocked":
            n[_blocked_class(row.get("reason"))] += 1
        else:
            n["undecided"] += 1
    counts = CheckCounts(**n)
    state = _check_state(counts)
    return Check(state=state, text=CHECK_STATES[state], counts=counts)


def build(  # noqa: PLR0913 - the answer's inputs, each from one place
    *,
    answer_id: str,
    revision: int,
    created_at: str,
    mode: Literal["Mock", "Wiedergabe", "LIVE"],
    question: Question,
    status: Currency,
    briefs: Mapping[str, dict | None],
    records: Mapping[str, dict],
    approvals: Mapping,
    rows: RowReader,
    search: SearchInfo,
    lines: PageLines | None = None,
) -> EvidenceAnswer:
    """The answer to ``question``: every eligible element in the fixed order, nothing else.
    ``lines`` reads the commentary pages, so that a sentence is shown as printed (_printed)."""
    asked = sorted(question.positions)
    start, end = question.from_edition, question.to_edition
    if status.comparison is not None:
        return EvidenceAnswer(
            answer_id=answer_id,
            revision=revision,
            created_at=created_at,
            mode=mode,
            question=question,
            search=SearchInfo(state="nicht ermittelt"),
            positions=[],
            pair=None,
            notices=[notice(status.comparison)],
        )
    withheld = set(status.stale) | set(status.missing)
    current_changes = {
        c.key: c
        for p in asked
        if p not in withheld and briefs.get(p) is not None
        for c in changes(briefs[p], start, end)
    }
    approved = [r for r in (approvals.get("rows") or []) if r.get("status") == "approved"]

    def held(row: dict) -> bool:
        return valid(
            row,
            key=question.comparison_key,
            records=records,
            rows=rows,
            asked=asked,
            current_changes=current_changes,
        )

    # the search's details of a withheld position are withheld with it
    search = search.model_copy(
        update={"runs": [r for r in search.runs if not set(r.positions) & withheld]}
    )
    blocks = []
    for position in asked:
        if position in status.missing:
            blocks.append(PositionBlock(position=position, current=False, elements=[notice("position_missing", position=position)]))
            continue
        if position in status.stale:
            blocks.append(PositionBlock(position=position, current=False, elements=[notice("position_stale", position=position)]))
            continue
        payload = briefs[position]
        elements: list = [value_card(payload, start, end), *text_cards(payload, start, end, rows)]
        own = [r for r in approved if sorted(r.get("target") or []) == [position]]
        check = _target_check([position], approvals, held)
        void = any(not held(r) for r in own)
        for role in ("grund", "inkrafttreten", "folge", "vorgeschichte"):
            good = sorted((r for r in own if r.get("role") == role and held(r)), key=_place)
            if role == "inkrafttreten":
                for change in changes(payload, start, end):
                    beside = [
                        r for r in good if change.key in {ChangeId(**c).key for c in r.get("changes") or []}
                    ]
                    if beside:
                        elements += [_card(r, records, search, lines) for r in beside]
                    else:
                        elements.append(
                            notice(
                                "no_in_force",
                                check.state,
                                position=position,
                                reference=f"Fassung vom {long_date(end)}",
                            )
                        )
                continue
            if good:
                elements += [_card(r, records, search, lines) for r in good]
            elif role in _ROLE_NOTICE:
                elements.append(notice(_ROLE_NOTICE[role], check.state, position=position))
        if void:
            elements.append(notice("approval_void", position=position))
        blocks.append(PositionBlock(position=position, current=True, elements=elements, check=check))
    pair = None
    if len(asked) == 2:
        if withheld & set(asked):
            # the pair names the true reason of each withheld position, as its block does
            reasons = [
                code
                for code, held_back in (("pair_missing", status.missing), ("pair_withheld", status.stale))
                if set(held_back) & set(asked)
            ]
            pair = PairBlock(positions=asked, elements=[notice(code) for code in reasons])
        else:
            mine = [r for r in approved if sorted(r.get("target") or []) == asked]
            check = _target_check(asked, approvals, held)
            elements = []
            void = any(not held(r) for r in mine)
            for role in ("zusammenhang", "vorgeschichte"):
                good = sorted((r for r in mine if r.get("role") == role and held(r)), key=_place)
                elements += [_card(r, records, search, lines) for r in good] or [
                    notice(_ROLE_NOTICE[role], check.state)
                ]
            if void:
                elements.append(notice("approval_void"))
            pair = PairBlock(positions=asked, elements=elements, check=check)
    notices = [] if search.state != "nicht ermittelt" else [notice("search_unavailable")]
    return EvidenceAnswer(
        answer_id=answer_id,
        revision=revision,
        created_at=created_at,
        mode=mode,
        question=question,
        search=search,
        positions=blocks,
        pair=pair,
        notices=notices,
    )
