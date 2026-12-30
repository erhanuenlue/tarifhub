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

Since 24 December 2026 every one of the changed positions has its approvals, in a second file beside the
one of the four prepared positions (``merged``). Its rows bind more: the change's values or text hashes,
sentences that stand together or not at all, and a note about the files of the BAG that a sentence needs
beside it. Its fixed notices (``FIXED``) say what the commentary does not, or what the files print
differently, each only from an approved entry whose proof is read again for the answer.

What the answer says first (``Overview``) is derived from these elements: a name per position and short
statements in fixed forms, each with the approved sentences it rests on. A sentence worded in
another way than a form expects gives no statement and stands below like every other. Since 25 December
2026 a change that is exactly one of the forms of ``evidence_forms`` is named by it, where the approvals
hold that form for the position (``granted``); any other change keeps the general sentence. A statement or
a sentence and what restricts it are one element: a note, a condition or an official text stands inside it,
and where one of the two does not hold, neither is shown.

The order is fixed: per position VALUE, TEXT, then the roles in the order of ``ROLES``, a note about the
files before the entry into force (it stands with its statement at the top instead, where there is one), and a
sentence that shows an official text below it right behind the card of that text; the pair's elements last; each block's check after its elements. Within one role the sentences stand in the
order of the commentary (``_place``), whatever the order of their rows. One exception: the reasons of
a changed value begin with the sentence that names both its values (``_own_step_first``). The console
draws the overview and the pair's block before the positions. Which sentences were found,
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
from typing import Annotated, Any, ClassVar, Literal, NamedTuple, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

import evidence_cut
import evidence_forms as forms

SCHEMA = "evidence-answer/1"
APPROVALS_SCHEMA = "approvals/1"
SEARCH_WAY = "Einfache Suche, 10 Passagen, keine Nachsuche"
SEARCH_K = 10
MODEL = "ohne Modell"
# the columns the workbook cell reader offers (analyst_api._ROW_COLUMNS): a text change of another
# column has no original to open here, so it is reported as open. A new position shows every filled cell of its
# row whatever its column (``_row_cells``): this list decides only which text changes are offered
READABLE_COLUMNS = ("Bezeichnung", "Limitationen", "Bemerkungen", "Kumulierbarkeit", "Gynäkologie und Geburtshilfe")
ROLES = ("grund", "beschreibung", "redaktionell", "inkrafttreten", "folge", "zusammenhang", "vorgeschichte")
ROLE_HEADINGS = {
    "grund": "Grund der Änderung",
    "beschreibung": "So beschreibt der Kommentar die Änderung",
    "redaktionell": "Redaktioneller Hinweis des Kommentars",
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
    "described_only": "Der Kommentar des BAG beschreibt diese Änderung, nennt aber keinen Grund dafür.",
    "not_named": "Der Kommentar des BAG zum 1. Juli 2026 nennt diese Position nicht und erklärt diese Änderung nicht.",
    "amendment_prints_old": "Das Änderungsdokument des BAG druckt hier noch die alte Angabe SR 11.11. In der Analysenliste per 1. Juli 2026 steht SR 811.11, im PDF und in der Excel-Datei.",
    "workbook_only": "Der Fehler stand nur in der Excel-Datei der Analysenliste. Im PDF per 1. Januar 2026 steht bereits SR 811.11.",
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
    "described_only",
    "not_named",
    "amendment_prints_old",
    "workbook_only",
]
# the fixed notices Erhan approved word for word on his two sheets of 24 December 2026, with the heading each
# stands under. They stand in an answer only from an approved entry of the approvals (``_fixed_holds``)
FIXED = {
    "described_only": "Grund der Änderung",
    "not_named": "Grund der Änderung",
    "amendment_prints_old": "Hinweis zu den Dateien des BAG",
    "workbook_only": "Hinweis zu den Dateien des BAG",
}
# what the files must print for a note about them, the reference to the act on medical professions (MedBG): the
# old one without its first digit, or the corrected one. The note at the list of positions (PICKER_NOTE) is one
OLD_ACT, NEW_ACT = "11.11", "811.11"
PICKER_NOTE = (
    "6299.50 ist nicht unter den 174 Änderungen, weil in beiden Excel-Dateien schon SR 811.11 steht (Zellen I1227 und I1228). "
    "Korrigiert wurde nur das PDF der Liste: im Januar SR 11.11 (Seite 874), im Juli SR 811.11 (Seite 881)."
)
FILE_PROOFS = {
    "amendment_prints_old": (("amendment_pdf", "to", OLD_ACT), ("full_list_pdf", "to", NEW_ACT), ("full_list_xlsx", "to", NEW_ACT)),
    "workbook_only": (("full_list_xlsx", "from", OLD_ACT), ("full_list_pdf", "from", NEW_ACT)),
    "pdf_only": (
        ("full_list_pdf", "from", OLD_ACT), ("full_list_pdf", "to", NEW_ACT),
        ("full_list_xlsx", "from", NEW_ACT), ("full_list_xlsx", "to", NEW_ACT),
    ),
}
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
_REFERENCE = re.compile(r"MedBG[,;] SR (\d+\.\d+)\)")  # as the list, the amendment and the workbook print it
# bridge g: the sentence that names the missing digit and the corrected reference, and the change it must be
_CORRECTION = ("Ziffer 8", f"SR {NEW_ACT}")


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


class _Later(_Strict):
    """An element with fields added after answers had been recorded: such a field is in the answer only where
    it holds something, never as null, so an answer without it stays byte for byte what it was."""

    LATER: ClassVar[tuple[str, ...]] = ()

    @model_serializer(mode="wrap")
    def _only_what_is_there(self, handler: Any) -> dict:
        out = handler(self)
        return {k: v for k, v in out.items() if k not in self.LATER or v}


class ChangeId(_Strict):
    """One change of one position between two editions: the field, ``tax_points``, ``text:<column>`` or
    ``added`` (new in the later edition)."""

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


class RowCell(_Strict):
    """One filled cell of a workbook row, verbatim, with the place it opens."""

    column: str
    cell: str
    text: str
    source: SourceRef

    @model_validator(mode="after")
    def _filled(self) -> RowCell:
        if not self.text.strip() or self.source.mode != "cells" or self.source.cells != [self.cell]:
            raise ValueError("a cell of the row holds a text and opens at itself")
        return self


class NewCard(_Later):
    """A position the later edition lists for the first time: its tax points there, never a step from nothing.
    ``cells`` are the filled cells of its row that no statement at the top shows."""

    LATER = ("cells",)

    kind: Literal["new"] = "new"
    position: str
    change: ChangeId
    unit: Literal["TP"] = "TP"
    state: Literal["neu in der Liste"] = "neu in der Liste"
    value: str
    from_edition: str
    to_edition: str
    frozen: list[FrozenRecord]
    sources: list[SourceRef]
    cells: list[RowCell] = []

    @model_validator(mode="after")
    def _added(self) -> NewCard:
        if self.change.field != "added" or self.change.position != self.position:
            raise ValueError("a new position's change is its admission")
        return self


# a word of a text cell: letters and digits, joined by a stop, hyphen, slash or comma inside
# (01.02.2026, B-CH, 42,5, www.bag.admin.ch/ref), or one sign of punctuation
_WORD = re.compile(r"[^\W_]+(?:[.\-/,][^\W_]+)*|[^\w\s]|_")
# the bound of a named difference: at most this many changed runs, each at most this many words
# on either side; beyond it the card states that the wording differs in several places
MAX_RUNS, MAX_RUN_WORDS = 3, 6
DIFFERENCE_TEXTS = {
    "several": "Der Wortlaut unterscheidet sich an mehreren Stellen: beide Fassungen stehen oben ganz",
    # beside a single open item (TextCard.item) the whole texts are closed: the sentence must not say they stand there
    "several_in_item": "Der Wortlaut unterscheidet sich an mehreren Stellen: oben steht nur die geänderte Ziffer, der ganze Text beider Fassungen lässt sich dort aufklappen",
    "same_words": "Gleicher Wortlaut: Abstände und Zeilenumbrüche zählen nicht als Unterschied",
    "filled": "In der früheren Fassung ist die Zelle leer: der ganze Text ist neu",
    "emptied": "In der späteren Fassung ist die Zelle leer: der ganze Text ist weggefallen",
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


class PositionSets(_Strict):
    """Two lists of position numbers compared as sets, under the words both lists begin with."""

    heading: Literal["Nicht kumulierbar mit"] = forms.WORDING["position_set"]["card"]
    added: list[str]
    kept: list[str]
    removed: list[str]


class TextDifference(_Later):
    """What changed between a text card's two wordings, computed from the two cells (``word_difference``): the sets of
    two lists of position numbers, or word by word the changed runs where they are few and short, else a fixed
    statement. No run holds a position number: an added number is no exchanged one."""

    LATER = ("sets",)

    state: Literal["runs", "sets", "several", "several_in_item", "same_words", "filled", "emptied"]
    runs: list[WordRun] = []
    text: str | None = None
    label: Literal["berechnet"] = "berechnet"
    sets: PositionSets | None = None

    @model_validator(mode="after")
    def _fixed(self) -> TextDifference:
        if (self.sets is not None) != (self.state == "sets"):
            raise ValueError("sets stand in the difference of two lists, and only there")
        if self.state == "sets":
            if self.runs or self.text is not None:
                raise ValueError("the sets are the whole difference")
        elif self.state == "runs":
            if not 1 <= len(self.runs) <= MAX_RUNS or self.text is not None:
                raise ValueError("a named difference has its runs, at most MAX_RUNS, and no statement")
            if any(forms.holds_position(r.before + " " + r.after) for r in self.runs):
                raise ValueError("no run holds a position number")
        elif self.runs or self.text != DIFFERENCE_TEXTS[self.state]:
            raise ValueError("a difference not named by runs is the fixed statement of its state")
        return self


def _changed_runs(before: str, after: str) -> list[tuple[str, str, int]]:
    """The changed runs of words, each as its own cell spells it, with the words of its longer side."""
    a, b = list(_WORD.finditer(before)), list(_WORD.finditer(after))
    matcher = difflib.SequenceMatcher(None, [m.group() for m in a], [m.group() for m in b], autojunk=False)

    def spelled(words: list, text: str) -> str:
        return " ".join(text[words[0].start() : words[-1].end()].split()) if words else ""

    return [
        (spelled(a[i1:i2], before), spelled(b[j1:j2], after), max(i2 - i1, j2 - j1))
        for tag, i1, i2, j1, j2 in matcher.get_opcodes()
        if tag != "equal"
    ]


def _numbers_changed(before: str, after: str) -> bool:
    """Whether a changed run of words holds a position number: then nothing is set against anything."""
    return any(forms.holds_position(f"{x} {y}") for x, y, _ in _changed_runs(before, after))


def word_difference(before: str, after: str) -> TextDifference:
    """The difference of two wordings. Two lists of position numbers, one of which may be empty, are compared as
    sets. Where one of the two cells is empty, that is the difference. Else by words: a line break or other spacing
    is none; a run is shown as its own cell spells it, its words from the first to the last changed one, spacing
    made single. Where a changed run holds a position number, no run is named at all. Which statement stands for several
    places follows from what the card shows open: the one changed item (``item_of``), or both texts whole."""
    if forms.norm(before) != forms.norm(after) and (sets := forms.position_sets(before, after)):
        return TextDifference(state="sets", sets=PositionSets(**dict(zip(("added", "kept", "removed"), sets, strict=True))))
    if bool(before.strip()) != bool(after.strip()):
        state = "emptied" if before.strip() else "filled"
        return TextDifference(state=state, text=DIFFERENCE_TEXTS[state])
    runs = _changed_runs(before, after)
    if not runs:
        return TextDifference(state="same_words", text=DIFFERENCE_TEXTS["same_words"])
    if len(runs) > MAX_RUNS or any(n > MAX_RUN_WORDS for *_, n in runs) or _numbers_changed(before, after):
        state = "several_in_item" if item_of(before, after) else "several"
        return TextDifference(state=state, text=DIFFERENCE_TEXTS[state])
    return TextDifference(state="runs", runs=[WordRun(before=x, after=y) for x, y, _ in runs])


class ChangedItem(_Strict):
    """The one numbered item of a cell that differs, verbatim in both wordings."""

    number: str
    before: str
    after: str


def item_of(before: str, after: str) -> ChangedItem | None:
    """The changed item, where both cells have the same numbered items, more than one, and exactly one differs. None
    where a changed run holds a position number: such texts are shown whole."""
    found = forms.changed_item(before, after)
    if found is None or len(forms.numbered_items(before) or {}) < 2 or _numbers_changed(before, after):
        return None
    return ChangedItem(number=found[0], before=found[1], after=found[2])


class TextCard(_Later):
    LATER = ("item",)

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
    item: ChangedItem | None = None  # the numbered item to show first, the whole texts behind it

    @model_validator(mode="after")
    def _computed(self) -> TextCard:
        if self.difference != word_difference(self.from_text, self.to_text):
            raise ValueError("a text card's difference is the one its two wordings give")
        if self.item != item_of(self.from_text, self.to_text):
            raise ValueError("a text card's item is the one its two wordings give")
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

    kind: Literal["a", "b", "c", "d", "e", "f", "g", "h"]
    position: str
    label: str
    text: str | None = None
    sources: list[SourceRef] = []


def about_of(changes: Sequence[ChangeId]) -> str:
    """Which of a position's changes a sentence belongs to, for a position that has more than one."""
    named = [
        f"die Spalte «{c.field.removeprefix('text:')}»" if c.field.startswith("text:") else "die Taxpunkte" for c in changes
    ]
    return f"Betrifft {' und '.join(named)}."


class ListText(_Strict):
    """The official text a sentence may not stand without, verbatim, under the approved line."""

    lead: str
    column: str
    text: str
    source: SourceRef

    @model_validator(mode="after")
    def _whole(self) -> ListText:
        if self.lead != forms.WORDING["list_text_below"]["lead"] or not self.text.strip():
            raise ValueError("the official text stands under its approved line")
        return self


class FileNote(_Strict):
    """An approved note that a sentence or a statement may not stand without, with its places."""

    code: Literal["contents_only", "amendment_prints_old", "workbook_only"]
    text: str
    sources: list[SourceRef]

    @model_validator(mode="after")
    def _worded(self) -> FileNote:
        if self.text != (forms.WORDING["contents_only"]["note"] if self.code == "contents_only" else NOTICES[self.code]):
            raise ValueError("a note's text is the approved one of its code")
        if not self.sources:
            raise ValueError("a note names its places")
        return self


class TableRow(_Strict):
    """The position's row of the commentary's table in its three columns. The card's text stays what is approved."""

    head: list[str]
    row: list[str]
    left_out: bool  # rows stand between the head and this one

    @model_validator(mode="after")
    def _columns(self) -> TableRow:
        if tuple(self.head) != forms.TABLE_HEAD or len(self.row) != len(self.head):
            raise ValueError("the table has the three columns of the commentary")
        return self


class CommentaryCard(_Later):
    LATER = ("about", "form", "list_text", "note", "table")

    kind: Literal["commentary"] = "commentary"
    role: Literal["grund", "beschreibung", "redaktionell", "inkrafttreten", "folge", "zusammenhang", "vorgeschichte"]
    role_heading: str
    positions: list[str]
    changes: list[ChangeId]
    text: str
    segments: list[SegmentRef]
    bridges: list[Bridge]
    sources: list[SourceRef]
    approval: str
    found: Literal["alle Teile", "einzelne Teile", "kein Teil", "nicht ermittelt"]
    about: str | None = None  # which change it belongs to, where its position has more than one
    # a sentence approved only together with something else says so by its form, and holds it
    form: Literal["list_text_below", "contents_only"] | None = None
    list_text: ListText | None = None
    note: FileNote | None = None
    table: TableRow | None = None

    @model_validator(mode="after")
    def _heading(self) -> CommentaryCard:
        if self.role_heading != ROLE_HEADINGS[self.role]:
            raise ValueError("a role's heading is fixed")
        if (self.list_text is not None) != (self.form == "list_text_below"):
            raise ValueError("a sentence approved only with an official text stands with it")
        if (self.note.code if self.note else None) != ("contents_only" if self.form == "contents_only" else None):
            raise ValueError("a sentence approved only with a note stands with it")
        if (self.role == "redaktionell") != (self.form == "contents_only"):
            raise ValueError("an editorial note of the commentary stands with the approved line on the files")
        if self.table is not None and self.text.split("\n")[-1] != " ".join(self.table.row):
            raise ValueError("a table's row is the row the text holds")
        if self.about is not None and self.about != about_of(self.changes):
            raise ValueError("what a sentence is about is the changes it is approved for")
        return self


class Notice(_Later):
    LATER = ("heading", "sources")

    kind: Literal["notice"] = "notice"
    code: NoticeCode
    text: str
    position: str | None = None
    column: str | None = None
    reference: str | None = None  # "Fassung vom 1. Juli 2026": a reference date as what it is
    check: CheckState | None = None  # a role notice's case: the state of its block's check
    check_text: str | None = None
    heading: str | None = None  # of a notice of FIXED: what it stands under
    sources: list[SourceRef] = []  # and where to check it; one that says something is absent has none

    @model_validator(mode="after")
    def _fixed(self) -> Notice:
        if self.text != NOTICES[self.code]:
            raise ValueError("a notice's text is the fixed one of its code")
        if self.heading != FIXED.get(self.code):
            raise ValueError("a fixed notice stands under its own heading, no other has one")
        if bool(self.sources) != (self.code in FIXED and self.code != "not_named"):
            raise ValueError("a fixed notice names its places, one that says something is absent has none")
        if self.check is not None and self.code not in _ROLE_NOTICE.values():
            raise ValueError("only a role notice carries the case of its check")
        if self.check_text != (CHECK_STATES[self.check] if self.check is not None else None):
            raise ValueError("a case's text is the fixed one of its state")
        if self.reference is not None and not re.fullmatch(
            r"Fassung vom \d{1,2}\. [A-Za-zä]+ \d{4}", self.reference
        ):
            raise ValueError("a reference names an edition's date")
        return self


def notice(code: str, check: str | None = None, **where: Any) -> Notice:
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


Element = Annotated[ValueCard | NewCard | TextCard | CommentaryCard | Notice, Field(discriminator="kind")]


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


# the forms of the overview's statements, a closed list: a text is one fixed German sentence whose slots
# hold only official values, a computed difference or sum, or what an approved sentence states. The
# console holds the same patterns and refuses any other text (lib/evidence.ts STATEMENT_FORMS)
_TP = r"\d+(?:\.\d+)?"
_DAY = r"\d{1,2}\. [A-Za-zä]+ \d{4}"
STATEMENT_FORMS = {
    "value_changed": rf"(?:Ab dem {_DAY} (?:steigt|sinkt) der Tarif|Der Tarif (?:steigt|sinkt)) um {_TP} Taxpunkte, von {_TP} auf {_TP}\.",
    "value_unchanged": rf"Der Tarif bleibt bei {_TP} Taxpunkten\.",
    "value_new": rf"(?:Ab dem {_DAY} steht die Position neu in der Analysenliste|Die Position steht neu in der Analysenliste), mit {_TP} Taxpunkten\.",
    "text_changed": rf"(?:Ab dem {_DAY} ändert sich der Text|Der Text ändert sich) in der Spalte «[^»]+»(?:\.|: «[^»]+» wird durch «[^»]+» ersetzt\.)",
    "offset": rf"Die Erhöhung gleicht die tiefere [^.,]+ aus(?: \(Position \d{{4}}\.\d{{2}}, von {_TP} auf {_TP} Taxpunkte\))?\.",
    "total": rf"Verrechnet das Labor pro Auftrag beide Positionen je einmal, bleibt die Vergütung bei CHF {_TP} pro Analyse: vorher {_TP} \+ {_TP}, neu {_TP} \+ {_TP} Taxpunkte\.",
    "evaluation": rf"Der Tarif bleibt bis {_DAY} in Evaluation und muss im Rahmen der Tarifrevision transAL-2 neu berechnet werden\.",
    **forms.TEXTS,
}
StatementForm = Literal[
    "value_changed", "value_unchanged", "value_new", "text_changed", "offset", "total", "evaluation",
    "reference_edition", "position_set", "percent_of_commentary", "sr_number", "double_word", "spelling_workbook_only",
    "language_workbook_only", "cumulation_limit", "new_position_columns",
]
# the forms that hold what code computed: they always carry the word "berechnet", the others never. An official text shown
# verbatim under a heading (forms.HEADINGS) is not computed, whatever its form
COMPUTED_FORMS = (
    "value_changed", "text_changed", "total", "reference_edition", "position_set", "percent_of_commentary", "sr_number",
    "double_word", "spelling_workbook_only", "language_workbook_only", "cumulation_limit",
)
# the approved sentences a form rests on, at least; a date ("Ab dem ...") needs one as well
FORM_APPROVALS = {
    "offset": 1, "total": 2, "evaluation": 1, "reference_edition": 1, "position_set": 1, "percent_of_commentary": 1,
    "sr_number": 1, "double_word": 1,
}


class PositionName(_Strict):
    """What the position is called: the short name an approved sentence prints beside its number, where the
    workbook's designation begins with it, else that designation whole."""

    position: str
    text: str
    sources: list[SourceRef]


class Statement(_Later):
    """One statement of the overview, in one of the fixed forms, with the approved sentences it rests on
    (each one a card of the same answer) and the originals behind it. ``frozen`` holds the records of
    official values in the text that no value card of the answer shows. A statement of ``evidence_forms`` names the
    approval of its form; an official text stands verbatim under a ``heading``, a new edition as ``before`` and
    ``after``, and a note that restricts the statement stands in it."""

    LATER = ("column", "heading", "before", "after", "note", "form_approval")

    form: StatementForm
    positions: list[str]
    text: str
    label: Literal["berechnet"] | None = None
    approvals: list[str] = []
    sources: list[SourceRef]
    frozen: list[FrozenRecord] = []
    column: str | None = None
    heading: str | None = None
    before: str | None = None
    after: str | None = None
    note: FileNote | None = None
    form_approval: str | None = None

    @model_validator(mode="after")
    def _fixed(self) -> Statement:
        verbatim = self.heading is not None
        if verbatim and not re.fullmatch(forms.HEADINGS.get(self.form, "(?!)"), self.heading):
            raise ValueError("an official text stands under a heading of its form")
        if verbatim != (self.form == "new_position_columns") and self.form != "position_set":
            raise ValueError("an official text, and only that, stands under a heading")
        if not verbatim and not re.fullmatch(STATEMENT_FORMS[self.form], self.text) or not self.text.strip():
            raise ValueError("a statement's text is the fixed form of its kind")
        if (self.label is not None) != (self.form in COMPUTED_FORMS and not verbatim):
            raise ValueError("a computed statement, and no other, says that it is computed")
        w = forms.WORDING["reference_edition"]
        if (self.before, self.after) != ((w["before"], w["after"]) if self.form == "reference_edition" else (None, None)):
            raise ValueError("a new edition names the earlier and the later one")
        if self.note is not None and (self.form != "sr_number" or self.note.code not in FILE_PROOFS):
            raise ValueError("a note about the files stands with the correction it is about")
        if (self.form_approval is not None) != (self.form in forms.WORDING):
            raise ValueError("a statement of an approved form names that approval, and no other does")
        if len(set(self.approvals)) < FORM_APPROVALS.get(self.form, int(self.text.startswith("Ab dem "))):
            raise ValueError("a statement names every approved sentence it rests on")
        if not self.sources:
            raise ValueError("a statement has its originals")
        return self


class Overview(_Strict):
    """What the answer says first: names and statements that code derives from the answer's own cards."""

    names: list[PositionName]
    statements: list[Statement]


class EvidenceAnswer(_Strict):
    schema_: Literal["evidence-answer/1"] = Field(SCHEMA, alias="schema")
    answer_id: str
    revision: int
    created_at: str
    mode: Literal["Mock", "Wiedergabe", "LIVE"]
    model: Literal["ohne Modell"] = MODEL
    question: Question
    search: SearchInfo
    overview: Overview | None = None  # None where no asked position has a confirmed value
    positions: list[PositionBlock]
    pair: PairBlock | None
    notices: list[Notice]

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    @model_validator(mode="after")
    def _overview_rests_on_shown_cards(self) -> EvidenceAnswer:
        if self.overview is not None:
            blocks = [*self.positions, *([self.pair] if self.pair else [])]
            shown = {e.approval for b in blocks for e in b.elements if isinstance(e, CommentaryCard)}
            if any(set(s.approvals) - shown for s in self.overview.statements):
                raise ValueError("a statement rests only on sentences this answer shows")
            for s in self.overview.statements:
                if s.form in forms.WORDING:
                    _derived(s, self)
        for block in self.positions:
            for i, e in enumerate(block.elements):
                if isinstance(e, CommentaryCard) and e.list_text is not None:
                    above = block.elements[i - 1] if i else None
                    if not isinstance(above, TextCard) or (above.column, above.to_text) != (e.list_text.column, e.list_text.text):
                        raise ValueError("a sentence with an official text stands under the card of that text")
        return self


def _derived(statement: Statement, answer: EvidenceAnswer) -> None:
    """Refuse a statement of an approved form that the cards of its own answer do not give: another form, another item, a
    condition left out, a note that stands apart from it."""
    (position,) = statement.positions
    (block,) = [b for b in answer.positions if b.position == position]
    cards = [e for b in (*answer.positions, *([answer.pair] if answer.pair else [])) for e in b.elements if isinstance(e, CommentaryCard)]
    shown = {k: v for k in ("text", "heading", "before", "after") if (v := getattr(statement, k)) is not None}
    if statement.form == "new_position_columns":
        ok = any(isinstance(e, NewCard) for e in block.elements) and statement.heading == forms.WORDING[statement.form].get(statement.column or "")
    elif statement.form == "percent_of_commentary":
        value = next((e for e in block.elements if isinstance(e, ValueCard)), None)
        rows = [c.table.row for c in block.elements if isinstance(c, CommentaryCard) and c.table is not None and c.approval in statement.approvals]
        ok = value is not None and [forms.percent_said(value.from_value, value.to_value, r[2]) for r in rows] == [statement.text]
    else:
        card = next((e for e in block.elements if isinstance(e, TextCard) and e.column == statement.column), None)
        ok = card is not None and shown in _of_text(card, cards, answer.question, statement.form)
    if statement.note is not None:
        ok = ok and not any(isinstance(e, Notice) and e.code == statement.note.code for e in block.elements)
    if not ok:
        raise ValueError("a statement of a form is the one the cards of its answer give")


def _of_text(card: TextCard, cards: Sequence[CommentaryCard], question: Question, form: str) -> list[dict[str, str]]:
    """What a form says of a text change, dated by the approved sentence of that change."""
    date = _in_force(cards, card.change)
    dates = {"day": date[0] if date else None, "start": long_date(question.from_edition), "end": long_date(question.to_edition)}
    found = forms.text_forms(card.column, card.from_text, card.to_text, card.position)
    return [told for kind, slots in found if kind == form and (told := forms.said(kind, slots, **dates)) is not None]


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


class Originals(Protocol):
    """The official files of one request, each only while its bytes hold the SHA-256 the manifest names."""

    def document(self, kind: str, edition: str) -> tuple[str, str | None] | None:
        """The SHA-256 and the address of the edition's one file of this kind, or None."""

    def words(self, document_sha256: str, page: int) -> Sequence[str] | None:
        """The words of one PDF page in reading order, or None when it cannot be read."""

    def lacks(self, document_sha256: str, position: str) -> bool:
        """The whole file was read and holds the position nowhere; False where it could not be read."""


def new_card(payload: dict, start: str, end: str, files: Originals | None) -> NewCard | Notice:
    """The card of a position that is new in the later edition, or the fixed notice.

    Its tax points are those of its one frozen record; the amendment and the later list each confirm them,
    and the number stands neither in the earlier workbook nor in the earlier list, both read whole."""
    item = payload["item"]
    position = item["bag_code"]
    records = [r for r in payload.get("records", []) if r.get("edition") in (start, end)]
    value = _dec(records[0].get("tax_points")) if len(records) == 1 and records[0]["edition"] == end else None
    steps = [c for c in item.get("changes", []) if c.get("field") == "tax_points"]
    refused = notice("value_unconfirmed", position=position)
    if value is None or files is None or [(c.get("from_value"), _dec(c.get("to_value"))) for c in steps] != [(None, value)]:
        return refused
    sources = []
    for source in ("official_amendment", "list_pdf_to"):
        check, anchor = _check(payload, source, end), _anchor(payload, source, end)
        if check is None or anchor is None or check.get("status") != "confirmed":
            return refused
        if _dec(check.get("stated")) != value or _dec(anchor.get("stated")) != value:
            return refused
        sources.append(_row_source(anchor, position))
    for kind in ("full_list_xlsx", "full_list_pdf"):
        earlier = files.document(kind, start)
        if earlier is None or not files.lacks(earlier[0], position):
            return refused
    return NewCard(
        position=position,
        change=ChangeId(position=position, field="added", from_edition=start, to_edition=end),
        value=records[0]["tax_points"],
        from_edition=start,
        to_edition=end,
        frozen=_frozen(payload, start, end),
        sources=sources,
    )


def _row_cells(payload: dict, end: str, rows: RowReader) -> dict[str, RowCell]:
    """Every filled cell of the position's row in the later workbook, by its column header, in the row's order."""
    position, anchor = payload["item"]["bag_code"], _anchor(payload, "workbook", end)
    held = (rows(anchor["document_sha256"], position) if anchor else None) or {}
    return {
        column: RowCell(column=column, cell=cell, text=text, source=_cell_source(anchor, position, cell))
        for column, (cell, text) in held.items()
        if text is not None and text.strip()
    }


# a reader of one workbook row: (document SHA-256, position) -> {column: (cell, text)} or None. An empty text
# is a cell the file holds without a value; None a cell it does not hold: that one confirms nothing
RowReader = Callable[[str, str], Mapping[str, tuple[str, str | None]] | None]
# a reader of one PDF page's lines of words (pdftotext on the checked bytes): (document SHA-256,
# page) -> the lines in reading order, or None when the page cannot be read
PageLines = Callable[[str, int], Sequence[Sequence[str]] | None]


def _sides(payload: dict, change: dict, start: str, end: str, rows: RowReader) -> list[tuple[dict, str, str]]:
    """The two cells of a text change as the workbooks hold them, each with its anchor, or [] where one is
    not confirmed. A cell is empty only where the workbook holds it without a value and the brief says so too."""
    column, sides = change.get("column") or "", []
    if not {"from_text", "to_text"} <= set(change):
        return []  # a brief that does not say what stood there says nothing of an empty cell
    for edition, cell, said in (
        (start, change.get("from_cell"), change.get("from_text")),
        (end, change.get("to_cell"), change.get("to_text")),
    ):
        anchor = _anchor(payload, "workbook", edition)
        row = rows(anchor["document_sha256"], payload["item"]["bag_code"]) if anchor else None
        held = (row or {}).get(column)
        if anchor is None or held is None or held[0] != cell or held[1] is None:
            return []
        if bool(held[1].strip()) != bool((said or "").strip()):
            return []
        sides.append((anchor, cell, held[1]))
    return sides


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
        sides = _sides(payload, change, start, end, rows)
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
                item=item_of(sides[0][2], sides[1][2]),
                sources=[*printed, *(_cell_source(a, position, c) for a, c, _ in sides)],
            )
        )
    return out


def _cell_source(anchor: dict, position: str, cell: str) -> SourceRef:
    return SourceRef(
        kind="full_list_xlsx",
        label=SOURCE_LABELS["full_list_xlsx"],
        edition=anchor["edition"],
        document_sha256=anchor["document_sha256"],
        mode="cells",
        position=position,
        cells=[cell],
        bag_url=anchor.get("bag_url"),
    )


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
    """The changes an approval can be bound to: its admission for a position new in the later edition, else
    the tax points the brief steps, each text change."""
    item = payload["item"]
    position = item["bag_code"]
    if item.get("status") == "added":
        return [ChangeId(position=position, field="added", from_edition=start, to_edition=end)]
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
# Two approvals files: the prepared positions' and the one of every other changed position
# --------------------------------------------------------------------------- #

# the one thing the second file may change in the first (Erhan's answer N8 of 24 December 2026): these two rows
# stand as a description, not as a reason
REPLACEABLE = frozenset({"Z26", "Z28"})
_SAME = ("comparison_key", "target", "text_sha256", "segments", "changes", "bridges")
# all that such a row holds: a field beside these could keep the sentence away, which is more than its role
_REPLACING = frozenset({*_SAME, "row_id", "sheet", "question", "status", "role", "bound", "replaces"})


def second_problem(first: Mapping, second: object) -> str | None:
    """Why the second file grants nothing, or None. It may name no position of the first file in a row, a
    fixed notice, a target or a form, except for the two rows that replace Z26 and Z28: both or none, each equal to
    the row it replaces in everything but the role. And each of its rows and notices is bound to the content of
    exactly the changes it names; a row of the role ``redaktionell`` alone names no change and is bound to the lines of
    the table of contents instead. A form is approved at most once."""
    if not isinstance(second, dict) or second.get("schema") != APPROVALS_SCHEMA:
        return "not an approvals file"
    if second.get("comparison_key") != first.get("comparison_key"):
        return "another comparison than the first file's"
    entries = [second.get("rows"), second.get("notices") or [], second.get("forms") or [], second.get("targets") or []]
    if not all(isinstance(e, list) for e in entries) or not all(isinstance(r, dict) for e in entries[:3] for r in e):
        return "rows, notices, forms and targets are lists"
    rows, notices, named_forms, targets = entries
    old = {r["row_id"]: r for r in first.get("rows") or []}
    prepared = {p for t in [*(first.get("targets") or []), *(r.get("target") or [] for r in old.values())] for p in t}
    ids = [r.get("row_id") for r in [*rows, *notices]]
    if not all(isinstance(i, str) and i for i in ids) or len(set(ids)) != len(ids) or set(ids) & set(old):
        return "every row has an ID of its own"
    if any(set(t) & prepared for t in [*targets, (second.get("picker_note") or {}).get("target") or []]):
        return "a target names a position of the first file"
    if any(set(f.get("positions") or []) & prepared for f in named_forms):
        return "a form names a position of the first file"
    form_ids, yes = [f.get("form_id") for f in named_forms], [f.get("form") for f in named_forms if f.get("status") == "approved"]
    if len(set(form_ids)) != len(form_ids) or len(set(yes)) != len(yes) or not set(yes) <= set(forms.WORDING):
        return "a form has an ID of its own and is approved once"
    for r in [*rows, *notices]:
        fields = [c.get("field") for c in r.get("changes") or []]
        if r.get("role") == "redaktionell":
            if fields or r.get("bound") or r.get("form") != "contents_only" or not r.get("contents"):
                return f"{r['row_id']} is not bound to the lines of the table of contents alone"
        elif not fields or fields != [b.get("field") for b in r.get("bound") or []] or "contents" in r:
            return f"{r['row_id']} is not bound to the change it names"

    def positions(r: dict) -> set:
        return {*(r.get("target") or []), *(x.get("position") for x in [*(r.get("changes") or []), *(r.get("bridges") or [])])}

    replaced = {}
    for r in rows:
        if "replaces" not in r:
            if positions(r) & prepared:
                return f"{r['row_id']} names a position of the first file"
            continue
        was = old.get(r["replaces"])
        if r["replaces"] not in REPLACEABLE or was is None or r["replaces"] in replaced:
            return f"{r['row_id']} replaces a row that may not be replaced"
        if (was.get("status"), was.get("role"), r.get("status"), r.get("role")) != ("approved", "grund", "approved", "beschreibung"):
            return f"{r['row_id']} changes more than a reason into a description"
        if set(r) != _REPLACING or any(r.get(k) != was.get(k) for k in _SAME):
            return f"{r['row_id']} differs from the row it replaces in more than its role"
        replaced[r["replaces"]] = r["row_id"]
    if replaced and set(replaced) != REPLACEABLE:
        return "one of the two replaced rows is missing"
    beside = {tuple(old[z]["target"]): i for z, i in replaced.items()}
    for n in notices:
        row_id = beside.get(tuple(n.get("target") or []))
        own = positions(n) == set(n.get("target") or []) and n.get("code") == "described_only" and n.get("needs") == [row_id]
        if positions(n) & prepared and (row_id is None or not own):
            return f"{n['row_id']} names a position of the first file"
    return None


def merged(first: Mapping, second: object) -> Mapping:
    """The approvals of both files: the first's rows, the two the second replaces in their place, then the
    second's own. Without a valid second file the withdrawn reasons stay undecided."""
    if second is None or second_problem(first, second) is not None:
        return {
            **first,
            "rows": [
                {**r, "status": "undecided"}
                if r.get("row_id") in REPLACEABLE and r.get("role") == "grund" and r.get("status") == "approved"
                else r
                for r in first["rows"]
            ],
        }
    instead = {r["replaces"]: r for r in second["rows"] if "replaces" in r}
    return {
        **first,
        "targets": [*(first.get("targets") or []), *(second.get("targets") or [])],
        "rows": [*(instead.get(r["row_id"], r) for r in first["rows"]), *(r for r in second["rows"] if "replaces" not in r)],
        "notices": list(second.get("notices") or []),
        "forms": list(second.get("forms") or []),
        "picker_note": second.get("picker_note"),
        "top_group": second.get("top_group"),
    }


def granted(approvals: Mapping, form: str, position: str, key: str) -> dict | None:
    """The approval of a form for this position, or None: approved for this comparison, for exactly the wording that
    ``evidence_forms`` holds, and with the position in its own list."""
    for entry in approvals.get("forms") or []:
        if (entry.get("form"), entry.get("status"), entry.get("comparison_key")) != (form, "approved", key):
            continue
        if position in (entry.get("positions") or []) and entry.get("wording") == forms.WORDING.get(form):
            return entry
    return None


# --------------------------------------------------------------------------- #
# Approvals: read from the approvals file, valid only while every bound value still holds
# --------------------------------------------------------------------------- #


class Evidence(NamedTuple):
    """What the rows of the second file are checked against besides the passages: the printed pages, the
    official files, and per change of the asked positions its two sides as both sources hold them."""

    lines: PageLines | None = None
    files: Originals | None = None
    states: Mapping[str, tuple[str | None, str | None]] = {}
    cells: Mapping[str, tuple[SourceRef, ...]] = {}


def evidence_of(  # noqa: PLR0913 - the briefs and the readers of one answer
    payloads: Sequence[dict], start: str, end: str, rows: RowReader, lines: PageLines | None, files: Originals | None
) -> Evidence:
    """The current state of every change of these positions: the confirmed values, or the two texts where the
    brief and the workbooks hold the same ones (None for an empty cell). A change that is not confirmed has
    no state, so nothing bound to it holds."""
    states: dict[str, tuple[str | None, str | None]] = {}
    cells: dict[str, tuple[SourceRef, ...]] = {}
    for payload in payloads:
        position = payload["item"]["bag_code"]
        texts = {f"text:{t.get('column')}": t for t in payload["item"].get("text_changes", [])}
        for change in changes(payload, start, end):
            if change.field == "added":
                card = new_card(payload, start, end, files)
                if isinstance(card, NewCard):
                    states[change.key] = (None, card.value)
            elif change.field == "tax_points":
                card = value_card(payload, start, end)
                if isinstance(card, ValueCard):
                    states[change.key] = (card.from_value, card.to_value)
            else:
                said = texts[change.field]
                sides = _sides(payload, said, start, end, rows)
                if sides and [t or None for *_, t in sides] == [said.get("from_text") or None, said.get("to_text") or None]:
                    states[change.key] = (sides[0][2] or None, sides[1][2] or None)
                    cells[change.key] = tuple(_cell_source(a, position, c) for a, c, _ in sides)
    return Evidence(lines, files, states, cells)


def _digest(text: str | None) -> str | None:
    return None if text is None else hashlib.sha256(text.encode("utf-8")).hexdigest()


def _bound_holds(entry: dict, evidence: Evidence) -> bool:
    """Every change the entry names is still the one it was approved for: the same values, or texts of the
    same SHA-256."""
    bound = {b.get("field"): b for b in entry.get("bound") or []}
    named = [ChangeId(**c) for c in entry.get("changes") or []]
    if not named or len(named) != len(bound) or {c.field for c in named} != set(bound):
        return False
    for change in named:
        state, was = evidence.states.get(change.key), bound[change.field]
        if state is None:
            return False
        if change.field.startswith("text:"):
            if set(was) != {"field", "before_sha256", "after_sha256"}:
                return False
            if [_digest(t) for t in state] != [was["before_sha256"], was["after_sha256"]]:
                return False
        elif set(was) != {"field", "before", "after"} or [_dec(v) for v in state] != [_dec(was["before"]), _dec(was["after"])]:
            return False
    return True


def _contents_hold(row: dict, evidence: Evidence, rows: RowReader) -> list[SourceRef] | None:
    """The places a row about the table of contents rests on, or None: the two lists the manifest serves print the
    position's line on the named page, each its own and not the other's, and both workbooks hold the same designation."""
    bound, (position,) = row.get("contents") or {}, row["target"]
    lines, cells, files = bound.get("lines") or [], bound.get("designation") or [], evidence.files
    if files is None or len(lines) != 2 or len(cells) != 2 or _norm(lines[0].get("prints") or "") == _norm(lines[1].get("prints") or ""):
        return None
    out = []
    for one, other in (lines, lines[::-1]):
        served = files.document("full_list_pdf", one.get("edition") or "")
        words = files.words(served[0], one["page"]) if served and served[0] == one.get("document_sha256") else None
        if words is None or list(words).count(position) != 1 or len(evidence_cut.spelled(list(words), one["prints"])) != 1:
            return None
        if evidence_cut.spelled(list(words), other["prints"]):
            return None
        out.append(_page_source(one, served[1], one["prints"], 0))
    texts = []
    for one in cells:
        served = files.document("full_list_xlsx", one.get("edition") or "")
        held = (rows(served[0], position) or {}).get("Bezeichnung") if served and served[0] == one.get("document_sha256") else None
        if held is None or held[0] != one.get("cell") or _digest(held[1]) != one.get("text_sha256"):
            return None
        texts.append(held[1])
        out.append(_cell_source({"edition": one["edition"], "document_sha256": served[0], "bag_url": served[1]}, position, held[0]))
    return out if texts[0] == texts[1] and lines[0]["edition"] < lines[1]["edition"] else None


def _page_source(one: dict, url: str | None, text: str, occurrence: int) -> SourceRef:
    """A place on a page of the list."""
    return SourceRef(
        kind="full_list_pdf", label=SOURCE_LABELS["full_list_pdf"], edition=one["edition"], document_sha256=one["document_sha256"],
        mode="text", page=one["page"], find=[text], occurrence=occurrence, bag_url=f"{url}#page={one['page']}" if url else None,
    )


def _link_on_page(bridge: dict, records: Mapping[str, dict], lines: PageLines | None) -> bool:
    """The pages still spell what the link of a second-file row rests on: the section's title and the other
    sentence. (The number a footnote lists is looked up by its own rule, _footnote_bridge_holds.)"""
    parts = [*(bridge.get("heading") or []), *((bridge.get("segments") or []) if bridge.get("kind") != "f" else [])]
    return all(_segment_holds(s, records) and _on_page(s, records, lines) for s in parts)


def _on_page(seg: dict, records: Mapping[str, dict], lines: PageLines | None) -> bool:
    """The page still spells the part, at the occurrence the approval names."""
    page = lines(seg["document_sha256"], seg["page"]) if lines else None
    if page is None:
        return False
    text = records[seg["passage_id"]]["text"][seg["start"] : seg["end"]]
    return len(evidence_cut.spelled([w for line in page for w in line], text)) > seg["occurrence"]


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


def _left_out(segments: Sequence[dict], records: Mapping[str, dict]) -> list[bool] | None:
    """Of parts that stand on lines of their own (a table's introduction, header and row): before each but the
    first, whether text between it and the one before is left out. None where they are not of one passage in
    its order."""
    out = []
    for left, right in zip(segments, segments[1:], strict=False):
        if left["passage_id"] != right["passage_id"] or left["end"] > right["start"]:
            return None
        out.append(bool(records[left["passage_id"]]["text"][left["end"] : right["start"]].strip()))
    return out


def _corrects(sentence: str, change: ChangeId | None, evidence: Evidence) -> bool:
    """Bridge g: the sentence names the missing digit and the corrected reference, and the position's own text
    change is exactly that correction, one run of words, read from the two workbooks."""
    before, after = evidence.states.get(change.key, (None, None)) if change else (None, None)
    if before is None or after is None or not all(part in sentence for part in _CORRECTION):
        return False
    return word_difference(before, after).runs == [WordRun(before=OLD_ACT, after=NEW_ACT)]


def _text_change(row: dict) -> ChangeId | None:
    """The one text change a row is approved for, or None."""
    named = [ChangeId(**c) for c in row.get("changes") or []]
    return named[0] if len(named) == 1 and named[0].field.startswith("text:") else None


def _carries(
    bridge: dict, text: str, rows: RowReader, row: dict | None = None, evidence: Evidence = Evidence()
) -> bool:
    """The other sentence of a bridge d or e still carries the position: its number (a), the
    designation the workbook row holds now in the bound cell (c), or the correction that is the
    position's own change (g, of a section bridge only)."""
    position = bridge.get("position")
    if bridge.get("carries") == "a":
        return position in text
    if bridge.get("carries") == "g" and bridge.get("kind") == "e":
        change = _text_change(row or {})
        return change is not None and change.position == position and _corrects(text, change, evidence)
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


def _chapter_before(title: dict, records: Mapping[str, dict], lines: PageLines | None) -> bool:
    """Before the section's title its passage holds the title of the chapter and nothing else: on the page,
    whole lines right above the line that begins with the section's number spell exactly that text, which
    begins with the chapter's number."""
    before = records[title["passage_id"]]["text"][: title["start"]].split()
    section = title["section"]
    page = lines(title["document_sha256"], title["page"]) if lines else None
    if not page or len(before) < 2 or before[0] != f"{section.split('.')[0]}.":
        return False
    for at in (i for i, line in enumerate(page) if line and line[0] == section):
        above: list[str] = []
        for line in reversed(page[:at]):
            above = [*line, *above]
            if len(above) >= len(before):
                break
        if above == before:
            return True
    return False


def _heading_of(
    title: Sequence[dict], beside: Sequence[dict], section: str, records: Mapping[str, dict], lines: PageLines | None
) -> str | None:
    """The section's title, where the segments are exactly the one its passages record, at the start of a
    passage or right behind the chapter's title; else None."""
    heading = _text(title, records)
    named = {_norm(f"{section} {records[s['passage_id']].get('section_title') or ''}") for s in (*title, *beside)}
    if named != {_norm(heading)}:
        return None
    if title[0]["start"] != 0 and not (len(title) == 1 and _chapter_before(title[0], records, lines)):
        return None
    return heading


def _section_bridge_holds(
    bridge: dict, row: dict, records: Mapping[str, dict], rows: RowReader, evidence: Evidence = Evidence()
) -> bool:
    """Bridge e or h still holds: the bridge sentence and the section's title hold (span and hash), both
    lie in the approved sentence's own document and section, the title is that section's title as
    its passages record it, the bridge sentence is another sentence than the approved one, and it
    still carries the position. Of e the title names no position, and the number, the designation the
    workbook row holds now or the position's own correction carries it; of h the title names another
    position, never this one, and the number carries it."""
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
    heading = _heading_of(title, [*segs, *row["segments"]], section, records, evidence.lines)
    if heading is None or (bridge.get("lines") and _left_out(segs, records) is None):
        return False
    others = POSITION_NUMBER.findall(heading)
    if bridge.get("kind") == "h":
        return bool(others) and bridge.get("position") not in others and bridge.get("carries") == "a" and (
            _carries(bridge, _text(segs, records), rows)
        )
    return not others and _carries(bridge, _text(segs, records), rows, row, evidence)


def _footnote_bridge_holds(bridge: dict, row: dict, records: Mapping[str, dict], evidence: Evidence) -> bool:
    """Bridge f still holds: the title of the sentence's own section carries, on its page, the verified call of
    a footnote, and that footnote, printed on the same page and stored with the section, lists the position."""
    title, listed = bridge.get("heading") or [], bridge.get("segments") or []
    if len(title) != 1 or len(listed) != 1 or not all(_segment_holds(s, records) for s in (*title, *listed)):
        return False
    own = {(s.get("document_sha256"), s.get("section")) for s in row["segments"]}
    if own != {(title[0]["document_sha256"], title[0]["section"])} or own != {(listed[0]["document_sha256"], listed[0]["section"])}:
        return False
    if _heading_of(title, row["segments"], title[0]["section"], records, evidence.lines) is None:
        return False
    page = evidence.lines(title[0]["document_sha256"], title[0]["page"]) if evidence.lines else None
    words = [w for line in page or [] for w in line]
    calls = evidence_cut.calls_in(words, _text(title, records))
    if str(bridge.get("call")) not in calls or listed[0]["page"] != title[0]["page"]:
        return False
    if listed[0]["passage_id"].rsplit("/", 1)[-1] != f"fn{bridge['call']}":
        return False
    position = bridge.get("position")
    return (
        _text(listed, records) == position
        and position in POSITION_NUMBER.findall(records[listed[0]["passage_id"]]["text"])
        and _on_page(listed[0], records, lambda sha, at: [[w.rstrip(".,") for w in words]])
    )


def _bridge_holds(
    bridge: dict, row: dict, records: Mapping[str, dict], rows: RowReader, evidence: Evidence = Evidence()
) -> bool:
    """A bridge still shows its link: the number in the sentence (a), a heading that names the
    position (b), the workbook row's designation in the sentence (c), the adjacent sentence that
    carries a or c (d), another sentence of a section whose title names no position that
    carries the position (e), a footnote of the section's title that lists it (f), the correction the
    sentence names and the position's text shows (g), or another sentence that names it in a section
    whose title names another position (h, only where the approval says so: no rule offers it)."""
    position = bridge.get("position")
    sentence = _text(row["segments"], records)
    kind = bridge.get("kind")
    if kind in ("e", "h"):
        return _section_bridge_holds(bridge, row, records, rows, evidence)
    if kind == "f":
        return _footnote_bridge_holds(bridge, row, records, evidence)
    if kind == "g":
        change = _text_change(row)
        return change is not None and change.position == position and _corrects(sentence, change, evidence)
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


def _later_rule(row: dict) -> bool:
    """The row needs a rule that came with the second file (a description, a link of f, g or h, a section
    title behind its chapter's): such a row must be bound to the content of its change."""
    bridges = row.get("bridges") or []
    return (
        row.get("role") in ("beschreibung", "redaktionell")
        or "lines" in row
        or any(b.get("kind") in ("f", "g", "h") or b.get("carries") == "g" or "lines" in b for b in bridges)
        or any(s.get("start") != 0 for b in bridges for s in (b.get("heading") or [])[:1])
    )


def valid(  # noqa: PLR0913 - the row and what it is bound to, one refusal per rule
    row: dict, *, key: str, records: Mapping[str, dict], rows: RowReader, asked: list[str],
          current_changes: Mapping[str, ChangeId], evidence: Evidence = Evidence()) -> bool:
    """Whether an approved row may stand in this answer: its comparison, its target (the asked
    single position or exactly the asked pair), its role (``Zusammenhang`` only for a pair, a pair
    only ``Zusammenhang`` or ``Vorgeschichte``), every bound change still a change of the brief,
    every segment's span and hash, the hash of the whole sentence they make, and one holding
    bridge per position. A row of the second file is bound to more: the values or texts of its changes,
    and the page that spells it."""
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
    if "bound" in row or _later_rule(row):
        # an editorial note of the commentary belongs to no compared change: the lines of the contents bind it instead
        holds = _contents_hold(row, evidence, rows) is not None if row["role"] == "redaktionell" else _bound_holds(row, evidence)
        if not holds or not all(_on_page(s, records, evidence.lines) for s in segments):
            return False
        if "lines" in row and _left_out(segments, records) is None:
            return False
        if row.get("form") == "list_text_below" and not _official_text(row, evidence):
            return False
        if not all(_link_on_page(b, records, evidence.lines) for b in row.get("bridges") or []):
            return False
    bridges = row.get("bridges") or []
    if sorted(b.get("position") for b in bridges) != target:
        return False  # one bridge per position of the target
    return all(_bridge_holds(b, row, records, rows, evidence) for b in bridges)


def printed_act(words: Sequence[str], position: str) -> str | None:
    """The reference to the act on medical professions that the sheet of a position prints on this page, or
    None: the page's first position number is this position's, and it prints one reference, once."""
    first = next((w for w in words if POSITION_NUMBER.fullmatch(w)), None)
    found = _REFERENCE.findall(" ".join(words))
    return found[0] if first == position and len(found) == 1 else None


def file_sources(
    entry: dict, start: str, end: str, rows: RowReader, files: Originals | None
) -> list[SourceRef]:
    """The places of a note about the files of the BAG, or [] where one of them no longer says it: the note
    names exactly the files of its code, each is the one the manifest serves, and each prints the reference
    the note claims, read again on its page or in its cell."""
    proof, named = FILE_PROOFS.get(entry.get("code") or "", ()), entry.get("files") or []
    if files is None or not proof or len(named) != len(proof):
        return []
    (position,) = entry["target"]
    out = []
    for (kind, side, act), one in zip(proof, named, strict=True):
        edition = start if side == "from" else end
        served = files.document(kind, edition)
        if (one.get("kind"), one.get("edition"), one.get("prints")) != (kind, edition, act):
            return []
        if served is None or served[0] != one.get("document_sha256"):
            return []
        sha, url = served
        if kind == "full_list_xlsx":
            held = (rows(sha, position) or {}).get("Limitationen")
            if held is None or held[0] != one.get("cell") or _REFERENCE.findall(_norm(held[1] or "")) != [act]:
                return []
            out.append(_cell_source({"edition": edition, "document_sha256": sha, "bag_url": url}, position, held[0]))
            continue
        page = one.get("page")
        words = files.words(sha, page) if isinstance(page, int) else None
        if words is None or printed_act(words, position) != act:
            return []
        out.append(
            SourceRef(
                kind=kind,
                label=SOURCE_LABELS[kind],
                edition=edition,
                document_sha256=sha,
                mode="text",
                page=page,
                find=[f"MedBG, SR {act}"],
                occurrence=0,
                bag_url=f"{url}#page={page}" if url else None,
            )
        )
    return out


_COLUMN_OF_TITLES = re.compile(
    r"Grundversorgung Ärzte oder Ärztinnen mit bestimmten Weiterbildungstiteln Hausbesuch Schnelle Analysen "
    r"(?:Ja|Nein) (?P<titles>(?:(?!Ja |Nein ).)+) (?:Ja|Nein) (?:Ja|Nein) Analyse verordnet durch Hebammen"
)


def title_in_column(words: Sequence[str], title: str) -> int | None:
    """Which printing of the title on the page, counted from 0, stands in the column of the specialists who may do the
    analysis in their practice, or None. The limitation above may hold the same words: that one does not count."""
    page = " ".join(words)
    found = _COLUMN_OF_TITLES.search(page)
    if found is None or title not in found["titles"]:
        return None
    return page[: found.start("titles")].count(title)


def form_sources(entry: dict, position: str, start: str, end: str, files: Originals | None) -> list[SourceRef]:
    """The pages a statement about the list's PDF rests on, or [] where one no longer prints what it says: the January
    list the right spelling at this position and nowhere the wrong one, or both lists the title in its column."""
    named, spelling = (entry.get("files") or {}).get(position) or [], entry["form"] == "spelling_workbook_only"
    if files is None or [one.get("edition") for one in named] != ([start] if spelling else [start, end]):
        return []
    out = []
    for one in named:
        served = files.document("full_list_pdf", one["edition"])
        words = files.words(served[0], one["page"]) if served and served[0] == one.get("document_sha256") else None
        if words is None or next((w for w in words if POSITION_NUMBER.fullmatch(w)), None) != position:
            return []
        if spelling:
            text = f"mittels {forms.RIGHT_SPELLING}"
            occurrence = 0 if evidence_cut.spelled(list(words), text) and not any(forms.WRONG_SPELLING in w for w in _joined(words)) else None
        else:
            text = "Gynäkologie und Geburtshilfe"
            occurrence = title_in_column(words, text)
        if occurrence is None:
            return []
        out.append(_page_source(one, served[1], text, occurrence))
    return out


def _joined(words: Sequence[str]) -> list[str]:
    """The words of a page, and each that ends with a hyphen also with the next one."""
    return [*words, *(a + b for a, b in zip(words, words[1:], strict=False) if a.endswith("-"))]


def _fixed_holds(  # noqa: PLR0913 - the notice and what it is bound to, one refusal per rule
    entry: dict, *, question: Question, records: Mapping[str, dict], rows: RowReader,
    current_changes: Mapping[str, ChangeId], evidence: Evidence,
) -> list[SourceRef] | None:
    """The places of a fixed notice where its approval still holds, or None. What it says is proven again: a
    commentary that only describes has the section that treats the position, one that does not name it holds
    its number in no passage, and a note about the files has each file printing what it claims."""
    code, target = entry.get("code"), entry.get("target") or []
    if entry.get("status") != "approved" or entry.get("comparison_key") != question.comparison_key:
        return None
    if code not in FIXED or len(target) != 1 or entry.get("text_sha256") != _digest(NOTICES[code]):
        return None
    named = [ChangeId(**c) for c in entry.get("changes") or []]
    if any(c.key not in current_changes or c.position != target[0] for c in named) or not _bound_holds(entry, evidence):
        return None
    if code == "not_named":
        absent = entry.get("absent_from") or {}
        there = [r for r in records.values() if r.get("document_sha256") == absent.get("document_sha256")]
        if not there or absent.get("edition") != question.to_edition or {r["edition"] for r in there} != {question.to_edition}:
            return None
        return None if any(target[0] in r["text"] for r in there) else []
    if code == "described_only":
        place, bridges = entry.get("segments") or [], entry.get("bridges") or []
        if not place or not all(_segment_holds(s, records) and _on_page(s, records, evidence.lines) for s in place):
            return None
        if [b.get("position") for b in bridges] != target or not all(
            _bridge_holds(b, entry, records, rows, evidence) and _link_on_page(b, records, evidence.lines) for b in bridges
        ):
            return None
        return [_commentary_source(s, records, _text([s], records)) for s in place]
    return file_sources(entry, question.from_edition, question.to_edition, rows, evidence.files) or None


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


def _places(segments: Sequence[dict], records: Mapping[str, dict]) -> list[SourceRef]:
    return [_commentary_source(s, records, _text([s], records)) for s in segments]


def _bridge(
    bridge: dict, records: Mapping[str, dict], lines: PageLines | None, row: dict | None = None, evidence: Evidence = Evidence()
) -> Bridge:
    """The bridge as the reader sees it: its heading or its neighbouring sentence stands as the page
    prints it, like the sentence of the card (_printed); each source finds its place by the stored text."""
    position, kind = bridge["position"], bridge["kind"]
    if kind == "f":
        title, listed = bridge["heading"], bridge["segments"]
        return Bridge(
            kind="f",
            position=position,
            label=(
                f"Der Satz steht in Abschnitt {title[0]['section']} des Kommentars, und die Fussnote {bridge['call']} im Titel "
                f"dieses Abschnitts zählt unten auf Seite {listed[0]['page']} Positionen auf, darunter {position}."
            ),
            text=_printed(title, records, lines),
            sources=_places([*title, *listed], records),
        )
    if kind == "g":
        change = _text_change(row or {})
        return Bridge(
            kind="g",
            position=position,
            label=(
                f"Der Satz nennt die fehlende {_CORRECTION[0]} und {_CORRECTION[1]}, und genau das ist die Änderung in der "
                f"Spalte «{change.field.removeprefix('text:')}» von {position}: «{OLD_ACT}» wurde zu «{NEW_ACT}»."
            ),
            sources=list(evidence.cells[change.key]),
        )
    if kind == "h":
        title, segs = bridge["heading"], bridge["segments"]
        others = " und ".join(dict.fromkeys(POSITION_NUMBER.findall(_text(title, records))))
        return Bridge(
            kind="h",
            position=position,
            label=(
                f"Der Titel von Abschnitt {title[0]['section']} nennt eine andere Position, {others}, aber ein anderer Satz "
                f"dieses Abschnitts nennt {position} mit der Nummer."
            ),
            text=_printed(segs, records, lines),
            sources=_places([*segs, *title], records),
        )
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
        carried = f"{'Eine Tabelle' if bridge.get('lines') else 'Ein anderer Satz'} dieses Abschnitts nennt {position}{how}."
        if bridge.get("carries") == "g":
            change = _text_change(row or {})
            workbook = list(evidence.cells[change.key])
            carried = (
                f"Ein anderer Satz dieses Abschnitts nennt die Korrektur, die bei {position} in der Spalte "
                f"«{change.field.removeprefix('text:')}» steht: «{OLD_ACT}» wurde zu «{NEW_ACT}»."
            )
        return Bridge(
            kind="e",
            position=position,
            label=(
                f"Abschnittsbrücke: Der Titel von Abschnitt {section} «{heading[len(section) + 1 :]}» "
                f"nennt keine Position. {carried} "
                f"{SECTION_BRIDGE_LIMIT}"
            ),
            text=_printed(segs, records, lines, "lines" in bridge),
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


def _printed(segs: Sequence[dict], records: Mapping[str, dict], lines: PageLines | None, on_lines: bool = False) -> str:
    """The approved sentence, or a bridge's heading or neighbouring sentence, as its pages print it
    (evidence_cut.printed: a hyphen the stored passages lost at a line break before a capital stands
    again); the stored text where a page cannot be read. The approval stays bound to the stored text
    and its hash. ``on_lines``: the parts of a table each on a line of its own, with «…» between two where
    rows are left out."""
    parts = []
    for s in segs:
        stored = records[s["passage_id"]]["text"][s["start"] : s["end"]]
        page = lines(s["document_sha256"], s["page"]) if lines else None
        parts.append(evidence_cut.printed(page, stored, s.get("occurrence") or 0) if page else stored)
    if on_lines:
        cut = _left_out(segs, records) or []
        return parts[0] + "".join(f"\n…\n{part}" if gap else f"\n{part}" for gap, part in zip(cut, parts[1:], strict=True))
    return " ".join(parts)


def _table(row: dict, records: Mapping[str, dict]) -> TableRow | None:
    """The position's row of a quoted table in its columns, where the parts are its introduction, its head and the row."""
    parts = [_text([s], records) for s in row["segments"]]
    if len(parts) != 3 or parts[1] != " ".join(forms.TABLE_HEAD) or len(row["target"]) != 1:
        return None
    cells, cut = forms.table_row(parts[2], row["target"][0]), _left_out(row["segments"], records)
    return TableRow(head=list(forms.TABLE_HEAD), row=list(cells), left_out=cut[1]) if cells and cut else None


def _official_text(row: dict, evidence: Evidence) -> str:
    """The later text of the one column a sentence is approved together with; "" where that cell is empty or not confirmed."""
    change = _text_change(row)
    return ((evidence.states.get(change.key) or (None, None))[1] or "") if change else ""


def _beside(row: dict, evidence: Evidence, rows: RowReader) -> dict[str, Any]:
    """What a row's sentence was approved together with, and may not stand without."""
    if row.get("form") == "list_text_below":
        change, lead = _text_change(row), forms.WORDING["list_text_below"]["lead"]
        column, cell = change.field.removeprefix("text:"), evidence.cells[change.key][1]
        return {"list_text": ListText(lead=lead, column=column, text=_official_text(row, evidence), source=cell)}
    if row.get("form") == "contents_only":
        places = _contents_hold(row, evidence, rows) or []
        return {"note": FileNote(code="contents_only", text=forms.WORDING["contents_only"]["note"], sources=places)}
    return {}


def _card(  # noqa: PLR0913 - the row and what its display is read from
    row: dict, records: Mapping[str, dict], search: SearchInfo, evidence: Evidence, several: bool = False,
    rows: RowReader = lambda sha, position: None, columns: bool = False,
) -> CommentaryCard:
    """``several``: the position has more than one change, so the card says which one it belongs to. ``columns``: a row of
    the commentary's table is approved to stand in its columns."""
    segs, lines = row["segments"], evidence.lines
    named = [ChangeId(**c) for c in row.get("changes") or []]
    return CommentaryCard(
        role=row["role"],
        role_heading=ROLE_HEADINGS[row["role"]],
        positions=sorted(row["target"]),
        changes=named,
        text=_printed(segs, records, lines, "lines" in row),
        segments=[SegmentRef(**{k: s[k] for k in SegmentRef.model_fields}) for s in segs],
        bridges=[_bridge(b, records, lines, row, evidence) for b in sorted(row["bridges"], key=lambda b: b["position"])],
        sources=[
            _commentary_source(s, records, records[s["passage_id"]]["text"][s["start"] : s["end"]])
            for s in segs
        ],
        approval=f"{row.get('sheet')}:{row['row_id']}",
        found=_found(row, search),
        about=about_of(named) if several and named else None,
        form=row.get("form"),
        table=_table(row, records) if columns and row.get("lines") else None,
        **_beside(row, evidence, rows),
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


def _asked_again(row: Mapping, rows: Sequence[Mapping]) -> bool:
    """A later question about the same target put this row's sentence again (``superseded_by``): only the later row is in
    effect, whatever it says, and this one is neither shown nor counted."""
    later = set(row.get("superseded_by") or [])
    return bool(later) and any(r.get("question") in later and sorted(r.get("target") or []) == sorted(row.get("target") or []) for r in rows)


def _target_check(target: Sequence[str], approvals: Mapping, held: Callable[[dict], bool]) -> Check:
    """The state of the check of one target, from the rows the approvals file keeps for it. The
    sheet searched a target that its file names (``targets``) or that has a row there (a file
    written before ``targets`` names none); any other target is not checked, never "nothing
    found". The counts are of sentences: a row that a later question put again (``superseded_by``)
    is counted with that question's row, not beside it. A refusal whose row says ``counted: false`` is decided, which
    evidence_coverage.py reads, and stands in no count of the page."""
    wanted = sorted(target)
    mine = [r for r in approvals.get("rows") or [] if sorted(r.get("target") or []) == wanted]
    mine = [r for r in mine if not _asked_again(r, mine) and not (r.get("status") == "nicht zeigen" and r.get("counted") is False)]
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


# --------------------------------------------------------------------------- #
# The overview: the result first, derived from the cards of the same answer
# --------------------------------------------------------------------------- #

# a reader of the current brief of a position that was not asked: None where it is stale or missing
BriefReader = Callable[[str], dict | None]

# the sentences the overview reads. Each pattern is matched against the whole sentence, so that no
# "nicht", condition or exception can stand inside it unread; a sentence worded otherwise gives no statement.
# The one insertion the date's sentence may hold is BAG's own, word for word, as in brief_confirmation.AFFIRMED_ENTRY
_CODE = r"\d{4}\.\d{2}"
_IN_FORCE = re.compile(
    r"(?:Diese Änderung(?:en)?(?:, bei denen es sich um im Verhältnis zu transAL-2 vorgezogene Massnahmen handelt,)? "
    rf"(?:tritt|treten)|Die Änderungen treten) per (?P<day>{_DAY}) in Kraft\."
)
_OFFSET = re.compile(
    rf"Basierend auf dem per {_DAY} in Kraft getretenen (?:plausibilisierten )?Tarif von (?P<a>{_TP}) TP für die Position "
    rf"(?P<up>{_CODE}) sowie dem ursprünglichen Tarif von (?P<c>{_TP}) TP für (?P<down>{_CODE}), wird die gesamte Vergütung "
    r"für das [A-ZÄÖÜ][\w-]*(?: [A-ZÄÖÜ][\w-]*)* beibehalten, indem der Tarif für die Position (?P=up) von (?P=a) TP auf "
    rf"(?P<b>{_TP}) TP erhöht wird, da die (?P<name>\w+) um (?P<step>{_TP}) TP von (?P=c) TP auf (?P<d>{_TP}) TP reduziert wird\."
)
_TOTAL = re.compile(
    rf"Das (?:[\w-]+ )?Labor kann pro Auftrag je einmal die Position (?P<up>{_CODE}) zu (?P<a>{_TP}) TP sowie die Position "
    rf"(?P<down>{_CODE}) «(?P<name>[^»]+)» zu (?P<c>{_TP}) TP zulasten der OKP verrechnen, was einer totalen Vergütung von "
    r"CHF (?P<francs>\d+)\.[-–] pro Analyse entspricht\."
)
_EVALUATION = re.compile(
    rf"Der Tarif der Position (?P<position>{_CODE}) bleibt bis (?P<day>{_DAY}) in Evaluation und muss im Rahmen der "
    r"Tarifrevision der Analysenliste \(transAL-2\) (?:basierend auf dem neuen Tarifmodell )?neu berechnet werden\."
)
_NAMED = re.compile(rf"\bPosition ({_CODE}) «([^»]+)»")


def _own_step_first(cards: list[CommentaryCard], value: ValueCard | NewCard | Notice) -> list[CommentaryCard]:
    """The reasons of a changed value begin with the sentence that names the position and both its values.
    The sentences after it follow in the order of the commentary, then those before it, so that none is
    parted from the one it goes on from. Without such a sentence the order of the commentary stands."""
    if not isinstance(value, ValueCard) or value.state != "geändert":
        return cards
    step = (value.position, f"von {value.from_value} TP auf {value.to_value} TP")
    at = next((i for i, c in enumerate(cards) if all(part in _norm(c.text) for part in step)), 0)
    return cards[at:] + cards[:at]


def _name(value: ValueCard | NewCard, payload: dict, cards: Sequence[CommentaryCard], rows: RowReader) -> PositionName | None:
    """The designation of the later workbook, or the name a shown sentence prints beside the number, where
    the designation begins with it."""
    anchor = _anchor(payload, "workbook", value.to_edition)
    cell = (rows(anchor["document_sha256"], value.position) or {}).get("Bezeichnung") if anchor else None
    if cell is None or not cell[1]:
        return None
    whole = _norm(cell[1])
    printed = {name for c in cards for code, name in _NAMED.findall(c.text) if code == value.position}
    short = [name for name in printed if f"{whole} ".startswith(f"{name} ")]
    return PositionName(
        position=value.position,
        text=short[0] if len(short) == 1 else whole,
        sources=[
            SourceRef(
                kind="full_list_xlsx",
                label=SOURCE_LABELS["full_list_xlsx"],
                edition=anchor["edition"],
                document_sha256=anchor["document_sha256"],
                mode="cells",
                position=value.position,
                cells=[cell[0]],
                bag_url=anchor.get("bag_url"),
            )
        ],
    )


def _in_force(cards: Sequence[CommentaryCard], change: ChangeId) -> tuple[str, CommentaryCard] | None:
    """The one date that the approved sentences bound to this change give it, or none."""
    found = {}
    for c in cards:
        hit = _IN_FORCE.fullmatch(_norm(c.text)) if c.role == "inkrafttreten" else None
        if hit and change.key in {x.key for x in c.changes}:
            found.setdefault(hit["day"], c)
    return next(iter(found.items())) if len(found) == 1 else None


def _changed(card: ValueCard | NewCard | TextCard, cards: Sequence[CommentaryCard]) -> Statement:
    """How one position's tax points or one of its texts changed, or that it is new in the list, with the date
    where a sentence gives it."""
    date = _in_force(cards, card.change)
    since = f"Ab dem {date[0]}" if date else None
    if isinstance(card, NewCard):
        return Statement(
            form="value_new",
            positions=[card.position],
            text=f"{f'{since} steht die Position' if since else 'Die Position steht'} neu in der Analysenliste, mit {card.value} Taxpunkten.",
            approvals=[date[1].approval] if date else [],
            sources=[*(date[1].sources if date else []), *card.sources],
        )
    if isinstance(card, ValueCard):
        step = Decimal(card.to_value) - Decimal(card.from_value)
        verb = "steigt" if step > 0 else "sinkt"
        start = f"{since} {verb} der Tarif" if since else f"Der Tarif {verb}"
        text = f"{start} um {abs(step)} Taxpunkte, von {card.from_value} auf {card.to_value}."
    else:
        start = f"{since} ändert sich der Text" if since else "Der Text ändert sich"
        run = card.difference.runs[0] if len(card.difference.runs) == 1 else None
        # one replaced run of words is named; anything else is only said to have changed, its card shows how
        named = run and run.before and run.after and not re.search("[«»]", run.before + run.after)
        text = f"{start} in der Spalte «{card.column}»" + (
            f": «{run.before}» wird durch «{run.after}» ersetzt." if named else "."
        )
    return Statement(
        form="value_changed" if isinstance(card, ValueCard) else "text_changed",
        positions=[card.position],
        text=text,
        label="berechnet",
        approvals=[date[1].approval] if date else [],
        sources=[*(date[1].sources if date else []), *card.sources],
    )


class _Forms(NamedTuple):
    """What a statement of an approved form is given out by: the approvals, the question and the official files."""

    approvals: Mapping
    question: Question
    files: Originals | None

    def entry(self, form: str, position: str) -> dict | None:
        """The approval of the form at this position."""
        return granted(self.approvals, form, position, self.question.comparison_key)


def _named(form: str, position: str, entry: dict, **said: Any) -> Statement:
    """A statement of an approved form, with that approval."""
    label = "berechnet" if form in COMPUTED_FORMS and "heading" not in said else None
    return Statement(form=form, positions=[position], label=label, form_approval=f"{entry['sheet']}:{entry['form_id']}", **said)


def _of_change(card: TextCard, cards: Sequence[CommentaryCard], block: PositionBlock, can: _Forms) -> list[Statement]:
    """What the top says of one text change: a statement for each form it is and is approved for, else the general
    sentence. That one stays as well where only a corrected spelling beside another change is named."""
    dates = {"start": long_date(can.question.from_edition), "end": long_date(can.question.to_edition)}
    date, found = _in_force(cards, card.change), forms.text_forms(card.column, card.from_text, card.to_text, card.position)
    out = []
    for form, slots in found:
        entry = can.entry(form, card.position)
        told = forms.said(form, slots, day=date[0] if date else None, **dates) if entry else None
        if entry is None or told is None:
            continue
        files, dated = "files" in entry, form not in ("spelling_workbook_only", "language_workbook_only")
        printed = form_sources(entry, card.position, can.question.from_edition, can.question.to_edition, can.files) if not dated else []
        if not dated and not (files and printed):
            continue
        notes = [n for n in block.elements if form == "sr_number" and isinstance(n, Notice) and n.code in FILE_PROOFS and n.column in (None, card.column)]
        note = FileNote(code=notes[0].code, text=notes[0].text, sources=notes[0].sources) if notes else None
        out.append(_named(
            form, card.position, entry, **told, column=card.column, note=note,
            approvals=[date[1].approval] if dated else [], sources=[*(date[1].sources if dated else []), *card.sources, *printed],
        ))
    beside = {form for form, _ in found} > {"spelling_workbook_only"}
    whole = [s for s in out if not (beside and s.form == "spelling_workbook_only")]
    return out if whole else [_changed(card, cards), *out]


def _percent(card: ValueCard, block: PositionBlock, can: _Forms) -> list[Statement]:
    """Behind the sentence on a reduction: the percentage the commentary's own table gives for this position and what it
    comes to, only where that is the published value."""
    entry = can.entry("percent_of_commentary", card.position)
    for c in block.elements if entry else ():
        if isinstance(c, CommentaryCard) and c.table is not None and (text := forms.percent_said(card.from_value, card.to_value, c.table.row[2])):
            return [_named("percent_of_commentary", card.position, entry, text=text, approvals=[c.approval], sources=[*c.sources, *card.sources])]
    return []


def _conditions(card: NewCard, payload: dict, end: str, rows: RowReader, can: _Forms) -> list[Statement]:
    """What a new position comes with: its limitation, its exclusions and its remarks verbatim, each only where its cell is
    filled."""
    entry, held = can.entry("new_position_columns", card.position), _row_cells(payload, end, rows)
    return [
        _named("new_position_columns", card.position, entry, heading=heading, text=held[column].text, column=column, sources=[held[column].source])
        for column, heading in forms.WORDING["new_position_columns"].items()
        if entry and column in held
    ]


def _kept(
    cards: Sequence[CommentaryCard], asked: Sequence[str], value_of: Callable[[str], ValueCard | None]
) -> list[Statement]:
    """That an asked position's increase offsets another's reduction, and what the laboratory receives in
    total: only where one approved sentence states both steps and all its numbers are the official ones. Two
    asked positions have to be these two; beside one asked alone the other's brief is read. The total rests
    on two sentences, the one that states it before the change and the one that keeps it."""
    for card in cards:
        said = _OFFSET.fullmatch(_norm(card.text)) if card.role != "vorgeschichte" else None
        if said is None or said["up"] not in asked or (len(asked) > 1 and said["down"] not in asked):
            continue
        up, down = value_of(said["up"]), value_of(said["down"])
        if up is None or down is None:
            continue
        a, b, c, d = (Decimal(x) for x in (up.from_value, up.to_value, down.from_value, down.to_value))
        if [Decimal(said[k]) for k in "abcd"] != [a, b, c, d] or b - a != Decimal(said["step"]) or a + c != b + d:
            continue
        both = sorted((up.position, down.position))
        alone = down.position not in asked  # its values stand nowhere else in this answer
        beside = f" (Position {down.position}, von {down.from_value} auf {down.to_value} Taxpunkte)" if alone else ""
        offset = Statement(
            form="offset",
            positions=both,
            text=f"Die Erhöhung gleicht die tiefere {said['name']} aus{beside}.",
            approvals=[card.approval],
            sources=[*card.sources, *(down.sources if alone else [])],
            frozen=down.frozen if alone else [],
        )
        for other in cards:
            sums = _TOTAL.fullmatch(_norm(other.text))
            if (
                sums is None
                or any(sums[k] != said[k] for k in ("up", "down", "name"))
                or [Decimal(sums[k]) for k in ("a", "c", "francs")] != [a, c, a + c]
            ):
                continue
            total = Statement(
                form="total",
                positions=both,
                text=(
                    f"Verrechnet das Labor pro Auftrag beide Positionen je einmal, bleibt die Vergütung bei CHF {sums['francs']} "
                    f"pro Analyse: vorher {up.from_value} + {down.from_value}, neu {up.to_value} + {down.to_value} Taxpunkte."
                ),
                label="berechnet",
                approvals=[other.approval, card.approval],
                sources=[*other.sources, *card.sources],
            )
            return [offset, total]
        return [offset]
    return []


def _evaluations(cards: Sequence[CommentaryCard], values: Mapping[str, ValueCard | NewCard]) -> list[Statement]:
    """What is still to come for a position with a confirmed value, as an approved sentence says it."""
    out = []
    for c in cards:
        said = _EVALUATION.fullmatch(_norm(c.text)) if c.role == "folge" else None
        if said and c.positions == [said["position"]] and said["position"] in values:
            out.append(
                Statement(
                    form="evaluation",
                    positions=c.positions,
                    text=f"Der Tarif bleibt bis {said['day']} in Evaluation und muss im Rahmen der Tarifrevision transAL-2 neu berechnet werden.",
                    approvals=[c.approval],
                    sources=c.sources,
                )
            )
    return out


def _overview(  # noqa: PLR0913 - the blocks and what their names and the companion are read from
    question: Question,
    blocks: Sequence[PositionBlock],
    pair: PairBlock | None,
    briefs: Mapping[str, dict | None],
    companion: BriefReader | None,
    rows: RowReader,
    can: _Forms | None = None,
) -> Overview | None:
    """The overview of an answer, from its own cards: per position with a confirmed value its name and what
    changed, then what an approved sentence says of two steps together, then what is still to come. Of one position the
    tariff stands first, then what changes in substance, then corrections and what concerns the workbook alone."""
    values = {e.position: e for b in blocks for e in b.elements if isinstance(e, ValueCard | NewCard)}
    if not values:
        return None
    can = can or _Forms({}, question, None)  # no form is approved
    # the pair's own sentences first: they are approved for both positions
    cards = [e for b in ([pair] if pair else []) + list(blocks) for e in b.elements if isinstance(e, CommentaryCard)]

    def value_of(position: str) -> ValueCard | None:
        if position in question.positions:
            own = values.get(position)
            return own if isinstance(own, ValueCard) else None
        brief = companion(position) if companion else None
        card = value_card(brief, question.from_edition, question.to_edition) if brief else None
        return card if isinstance(card, ValueCard) else None

    changed = []
    for b in (b for b in blocks if b.position in values):
        own: list[Statement] = []
        for e in b.elements:
            if isinstance(e, ValueCard) and e.state == "unverändert":
                text = f"Der Tarif bleibt bei {e.to_value} Taxpunkten."
                own.append(Statement(form="value_unchanged", positions=[e.position], text=text, sources=e.sources))
            elif isinstance(e, ValueCard):
                own += [_changed(e, cards), *_percent(e, b, can)]
            elif isinstance(e, NewCard):
                own += [_changed(e, cards), *_conditions(e, briefs[b.position], question.to_edition, rows, can)]
            elif isinstance(e, TextCard):
                own += _of_change(e, cards, b, can)
        changed += sorted(own, key=lambda s: forms.EDITORIAL.get(s.form, 0))
    names = (_name(value, briefs[p], cards, rows) for p, value in values.items())
    return Overview(
        names=[n for n in names if n],
        statements=[*changed, *_kept(cards, question.positions, value_of), *_evaluations(cards, values)],
    )


def _without_moved(blocks: list[PositionBlock], overview: Overview | None) -> list[PositionBlock]:
    """The blocks without a note about the files that a statement at the top holds: it is shown once, there."""
    moved = {(s.positions[0], s.note.code) for s in overview.statements if s.note} if overview else set()
    return [
        b.model_copy(update={"elements": [e for e in b.elements if not (isinstance(e, Notice) and (b.position, e.code) in moved)]})
        if any(p == b.position for p, _ in moved) else b
        for b in blocks
    ]


def _names(entry: dict, change: ChangeId) -> bool:
    """The row or notice is approved for this change."""
    return change.key in {ChangeId(**c).key for c in entry.get("changes") or []}


def _notice(entry: dict, sources: list[SourceRef] | None, column: str | None) -> Notice:
    """An approved fixed notice as it stands in the answer, under its heading and with its places."""
    code = entry["code"]
    return notice(code, position=entry["target"][0], column=column, heading=FIXED[code], sources=sources or [])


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
    companion: BriefReader | None = None,
    files: Originals | None = None,
) -> EvidenceAnswer:
    """The answer to ``question``: every eligible element in the fixed order, nothing else.
    ``lines`` reads the commentary pages, so that a sentence is shown as printed (_printed);
    ``companion`` the brief of a position not asked that a shown sentence sets against an asked one;
    ``files`` the official files, for what a position new in the list and a note about the files rest on."""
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
    current = [briefs[p] for p in asked if p not in withheld and briefs.get(p) is not None]
    current_changes = {c.key: c for payload in current for c in changes(payload, start, end)}
    every = approvals.get("rows") or []
    approved = [r for r in every if r.get("status") == "approved" and not _asked_again(r, every)]
    fixed = [n for n in (approvals.get("notices") or []) if n.get("status") == "approved"]
    evidence, can = Evidence(lines), _Forms(approvals, question, files)
    if any("bound" in r and set(r.get("target") or []) & set(asked) for r in [*approved, *fixed]):
        evidence = evidence_of(current, start, end, rows, lines, files)
    by_id = {e.get("row_id"): e for e in [*approved, *fixed]}

    def quotes_approved(row: dict) -> bool:
        """A link that shows another sentence shows only one that stands approved at the same position itself, by a
        link that needs no other sentence: what he refused, what no longer holds, or what he approved only together
        with something else is quoted nowhere."""
        others = [b.get("segments") for b in row.get("bridges") or [] if b.get("kind") in ("d", "e", "h")]
        return "bound" not in row or all(
            any(r.get("segments") == segs and r.get("target") == row.get("target") and not r.get("form")
                and all(b.get("kind") in ("a", "b", "f", "g") for b in r.get("bridges") or []) and itself(r) for r in approved)
            for segs in others
        )

    def alone(row: dict) -> bool:
        return itself(row) and quotes_approved(row)

    def itself(row: dict) -> bool:
        if "code" in row:
            return places(row) is not None
        if row.get("form") and not all(can.entry(row["form"], p) for p in row.get("target") or [None]):
            return False  # approved only together with something else, in that form
        return valid(
            row,
            key=question.comparison_key,
            records=records,
            rows=rows,
            asked=asked,
            current_changes=current_changes,
            evidence=evidence,
        )

    def places(entry: dict) -> list[SourceRef] | None:
        return _fixed_holds(
            entry, question=question, records=records, rows=rows, current_changes=current_changes, evidence=evidence
        )

    def held(row: dict) -> bool:
        """The row or notice holds, and so does everything it may not stand without (``needs``)."""
        return alone(row) and all(n in by_id and alone(by_id[n]) for n in row.get("needs") or [])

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
        added = payload["item"].get("status") == "added"
        first = new_card(payload, start, end, files) if added else value_card(payload, start, end)
        if isinstance(first, NewCard) and can.entry("new_position_columns", position):
            others = [c for column, c in _row_cells(payload, end, rows).items() if column not in forms.TOP_COLUMNS]
            first = first.model_copy(update={"cells": others})
        elements: list = [first, *text_cards(payload, start, end, rows)]
        own = [r for r in approved if sorted(r.get("target") or []) == [position]]
        notes = [n for n in fixed if n.get("target") == [position]]
        check = _target_check([position], approvals, held)
        void = any(not held(r) for r in [*own, *notes])
        its = changes(payload, start, end)
        several = len(its) > 1  # then every sentence and notice says which change it belongs to
        columns = can.entry("percent_of_commentary", position) is not None
        for r in (r for r in own if r.get("form") == "list_text_below" and held(r)):
            # approved only with the official text directly visible: it stands under the card of that text
            card = _card(r, records, search, evidence, several, rows)
            at = next(i for i, e in enumerate(elements) if isinstance(e, TextCard) and e.change == card.changes[0])
            elements.insert(at + 1, card)
        for role in ("grund", "beschreibung", "redaktionell", "inkrafttreten", "folge", "vorgeschichte"):
            good = sorted((r for r in own if r.get("role") == role and r.get("form") != "list_text_below" and held(r)), key=_place)
            shown = [_card(r, records, search, evidence, several, rows, columns) for r in good]
            if role == "grund":
                elements += _own_step_first(shown, elements[0])
                for change in its or [None]:
                    if good if not several else any(_names(r, change) for r in good):
                        continue
                    column = change.field.removeprefix("text:") if several else None
                    instead = [_notice(n, places(n), column) for n in notes if FIXED[n["code"]] == ROLE_HEADINGS["grund"]
                               and change is not None and _names(n, change) and held(n)]
                    elements += instead or [notice("no_reason", check.state, position=position, column=column)]
            elif role == "inkrafttreten":
                # a note about the files stands between the reasons and the date
                elements += [_notice(n, places(n), change.field.removeprefix("text:") if several else None)
                             for change in its for n in notes if n["code"] in FILE_PROOFS and _names(n, change) and held(n)]
                elements += [c for r, c in zip(good, shown, strict=True) if any(_names(r, x) for x in its)]
                elements += [
                    notice(
                        "no_in_force",
                        check.state,
                        position=position,
                        column=change.field.removeprefix("text:") if several else None,
                        reference=f"Fassung vom {long_date(end)}",
                    )
                    for change in its
                    if not any(_names(r, change) for r in good)
                ]
            elif shown:
                elements += shown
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
                elements += [_card(r, records, search, evidence) for r in good] or [
                    notice(_ROLE_NOTICE[role], check.state)
                ]
            if void:
                elements.append(notice("approval_void"))
            pair = PairBlock(positions=asked, elements=elements, check=check)
    notices = [] if search.state != "nicht ermittelt" else [notice("search_unavailable")]
    overview = _overview(question, blocks, pair, briefs, companion, rows, can)
    return EvidenceAnswer(
        answer_id=answer_id,
        revision=revision,
        created_at=created_at,
        mode=mode,
        question=question,
        search=search,
        overview=overview,
        positions=_without_moved(blocks, overview),
        pair=pair,
        notices=notices,
    )
