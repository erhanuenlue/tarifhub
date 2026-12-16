"""The number guard of an answer (issues #182, #186 and #189): a statement is shown only when every
number in it, dates and position numbers included, is printed where the user is sent to read it.

The judges are told that exact figures are checked by other means, and the checks of
``product_evidence`` read only tax-point steps, values and dates of the selected positions. So a
changed amount in CHF, a percentage or a count had no reader. ``missing`` names the numbers of a
statement that have no evidence. Evidence is the text of a passage the statement cites, and, only
for a statement the code itself confirmed (``brief_confirmation``), the official line it confirmed.

The header of a passage is none: edition, document title, page, section and table header say where
the text stands, not what it says. The judges read them with the text and took the title's date for
the passage's own ("per 1. Juli 2026 ... in der Passage direkt genannt", six live runs of 15 December
2026). A number the judges' word alone would release must therefore stand in the cited text, even
when the official line has it too.

One number is an address and no value: the commentary section a statement names ("Abschnitt 2.4",
#189). It is checked against the cited passages' records, never against their text: the sections
named must be exactly those of the cited passages, and a sentence that names another document beside
it ("Ziffer 2.4 der Analysenliste") has no such address. In return no section number, of a reference
or of a heading, is evidence for a value. The other fields of the header stay refused, because a
statement passes one off as what the passage says: the title's date as the date of the change, the
edition as the day a tariff starts ("gilt ab der neuen Ausgabe 2026-07-01"), the page as any small
number. So a page and an edition must be printed in a cited text like every number, and besides be
the page of every cited passage and the edition of one. Where a statement names a passage by its ID,
its numbers must stand in that passage, not in another one cited beside it, and the ID must be
written as cited.

The guard never confirms anything. It finds a number that is not there; it does not see two numbers
of the same passage swapped, which only the judges can.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

import brief_confirmation
import product_evidence as pe

VERSION = "number-guard/5"

_MONTH = "|".join(pe.MONTHS)
# a day with or without its year, a numeric date, an ISO date, a month with its year
DATE = re.compile(
    rf"(?<![\d.])(\d{{1,2}})\.\s*({_MONTH})\b(?:\s+(\d{{4}})\b)?"
    r"|(?<![\d.])(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})(?![\d.]\d|\d)"
    r"|(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)"
    rf"|\b({_MONTH})\s+(\d{{4}})\b",
    re.IGNORECASE,
)
_GROUP = "['’ʼ\N{THIN SPACE}\N{NARROW NO-BREAK SPACE}\N{NO-BREAK SPACE}]"
NUMBER = re.compile(rf"\d{{1,3}}(?:{_GROUP}\d{{3}})+(?:[.,]\d+)?(?!\d)|\d+(?:[.,]\d+)?")
CODE = re.compile(rf"{pe.CODE.pattern}(?!\d)")
_MONEY_BEFORE = re.compile(r"(?:CHF|Fr\.|Franken)\s*$")
# a minus before the number or its currency: attached, spaced or spelled, also right after a currency,
# a unit, a word or a bracket ("CHF−5"); a plain hyphen after another word joins ("Rund-20-"). "8-10",
# "2.4/3-5" and "10.–" are none. A spaced dash may be another mark: it is held back as a minus
_MINUS_BEFORE = re.compile(
    r"(?:(?:(?<![\w.%)])|(?<=CHF)|(?<=Fr\.)|(?<=Franken)|(?<=TP))[-\N{HYPHEN}\N{NON-BREAKING HYPHEN}−–]"
    r"|(?:(?<=[^\W\d_])|(?<=\)))[−–]|\bminus\b)\s*(?:(?:CHF|Fr\.|Franken)\s*)?$",
    re.IGNORECASE,
)
_LIST_DASH = re.compile(r"[-–]\s+")  # "- 4700.00 Auftragstaxe": a mark of a list, no minus
_UNIT_AFTER = re.compile(rf"\s*(?:{pe.UNIT}|CHF|Franken|%|Prozent)\b|\s*%", re.IGNORECASE)

Day = tuple[int | None, int, int | None]  # year, month, day; None where the text gives none

# --- addresses: where a statement says something stands -------------------------------------------

# A section of the commentary as a statement names it: "Abschnitt 2.4", "Abschnitte 2.4 und 2.5".
# No amount follows ("Abschnitt 2.4 TP", "2.4 Millionen"). ``_named_sections`` takes out what only
# looks like one.
_OTHER_DOCUMENT = (
    r"(?:(?:AL|AS|SR|KLV|KVG|KVV|GUMV|MedBG)\b|(?i:Anh\.|\w*anh(?:a|ä)ng(?:e|es|en|s)?\b"
    r"|\w*verordnung(?:en)?\b|\w*gesetz(?:e|es|en|buch\w*)?\b|\w*reglements?\b|\w*listen?\b"
    r"|\w+dokument(?:e|es|en|s)?\b|briefe?s?\b|\w*handbuch(?:e?s)?\b|\w*mitteilung(?:en)?\b"
    r"|\w*sammlung\b|\w*erlass(?:es)?\b|\w*bericht(?:e?s)?\b|\w*botschaft\b))"
)
_NO_MORE = r"(?![\d.,]*\d)"
_NO_AMOUNT = (
    rf"(?!\.\s*(?i:{_MONTH})\b"
    rf"|\s*(?i:(?:{pe.UNIT}|CHF|Franken|Prozent|Mio|Mrd|Millionen?|Milliarden?|Mal|fach)\b|%))"
)
_MARK = r"[\s:(«»„“”\"]*"  # between a label and its number: "Seite: 5", "Ausgabe «2025-07-01»"
_AND = r"\s*(?:,|/|-|–|\b(?:und|sowie|bis|oder)\b)\s*"
SECTION = re.compile(
    r"(?<!\w)(?i:(?:unter)?abschnitt(?:e?s|en?)?|abschn\.|kapitel[ns]?|kap\.|ziffern?|ziff\.)"
    rf"{_MARK}(\d{{1,2}}(?:\.\d{{1,2}})*{_NO_MORE}(?:{_AND}\d\.\d{{1,2}}{_NO_MORE})*){_NO_AMOUNT}"
)
PAGE = re.compile(
    rf"(?<!\w)(?:S\.|(?i:seiten?)\b){_MARK}(\d{{1,3}}(?!\d)(?:{_AND}\d{{1,3}}(?![\d.,]*\d))*)"
)
_LABEL = re.compile(  # "Ausgabe 2026-01-01", "Kommentar der Ausgabe vom 1. Juli 2026": up to its date
    r"(?<!\w)(?:(?:[\w-]*ausgaben?|fassung(?:en)?|edition)"
    r"(?:\s+(?:des|vom|von|per|zum|zur|jahres))*|(?:BAG-)?kommentare?s?(?:\s+vom)?)[\s(:,«»„“”\"]+$",
    re.IGNORECASE,
)
_YEAR = re.compile(r"(?<![\d.,'’-])(\d{4})(?![\d-]|[.,'’]\d)")
PASSAGE = re.compile(
    r"(?<![\w/-])(?:(\d{4}-\d{2}-\d{2})/)?(p\d+/s[^\s/]+/(?:fn)?\d+)(?![\w/])", re.IGNORECASE
)
# "Abschnitt 2.4 des Kommentars" (of no other commentary: "... zur Verordnung")
_OF = re.compile(r"\s+(?:des|der|dieses|dieser|desselben|derselben|von|vom)\s+(?:[a-zäöüß][\w-]*\s+)*")
_COMMENTARY = re.compile(r"(?:BAG-)?Kommentars?\b(?!\s+(?:zu|zur|zum|über)\b)")
_IN_COMMENTARY = re.compile(r"Kommentars?[\s,(]+(?:(?:in|im|unter|dem|den)\s+)*$")
_OWN = re.compile(r"(?:Dokuments?|Ausgabe|Fassung)\b")
# "Ziffer 2.4 KLV", "(Abschnitt 2.4) von transAL-2"; and before: "von transAL-2, Abschnitt 2.4"
_BESIDE = re.compile(rf"[\s)]*(?:{_OTHER_DOCUMENT}|(?:von|aus)\s+transAL)")
_OF_PROJECT = re.compile(r"(?:von|aus)\s+transAL(?:-\d)?[\s,(]+$")
_TIED_BEFORE = re.compile(rf"(?<!\w)(?:{_OTHER_DOCUMENT}(?:\s+\d+)?|Kommentars?)[\s,(]+$")
_THIS = re.compile(r"\b(?:dies|jen)\w*\s+$", re.IGNORECASE)
_CLAUSE_END = re.compile(rf"(?<!\bAnh\.)(?:{pe.SENTENCE_END.pattern})|;")


@dataclass(frozen=True)
class Place:
    """An address in a statement that is not where its cited passages stand: the ``kind``
    ("section", "page", "edition", "passage", or "other_document" for a section of one), what the
    statement ``named`` and what the passages ``cited`` have."""

    kind: str
    named: tuple[str, ...]
    cited: tuple[str, ...]


@dataclass(frozen=True)
class Check:
    """What the guard holds against a statement, each number as written and in its order: printed
    in no cited text (``missing``), an address the cited passages do not have (``misplaced``), or
    given to a passage named in the statement that does not print it (``misattributed``). True
    when there is anything."""

    missing: tuple[str, ...] = ()
    misplaced: tuple[Place, ...] = ()
    misattributed: tuple[str, ...] = ()

    def __bool__(self) -> bool:
        return bool(self.missing or self.misplaced or self.misattributed)

    @property
    def numbers(self) -> tuple[str, ...]:
        """Everything held against the statement, as written; empty when there is nothing."""
        places = [n for p in self.misplaced for n in p.named]
        return tuple(dict.fromkeys([*self.missing, *places, *self.misattributed]))


@dataclass(frozen=True)
class Numbers:
    """The numbers of a text: its dates, its position numbers and its other numbers, each with
    how it is written."""

    dates: dict[Day, str] = field(default_factory=dict)
    codes: dict[str, str] = field(default_factory=dict)
    values: dict[Decimal, str] = field(default_factory=dict)


def _day(m: re.Match) -> Day:
    if m[1]:
        return (int(m[3]) if m[3] else None, pe.MONTHS.index(m[2].lower()) + 1, int(m[1]))
    if m[4]:
        year = int(m[6])
        return (year + 2000 if year < 100 else year, int(m[5]), int(m[4]))
    if m[7]:
        return (int(m[7]), int(m[8]), int(m[9]))
    return (int(m[11]), pe.MONTHS.index(m[10].lower()) + 1, None)


def numbers(text: str) -> Numbers:
    """Every number of ``text``. "42,5" is 42.5, "86'000" is 86000, "10.-" is 10 and "−5" is -5;
    four digits, a point and two digits are a position number unless a unit, a currency or a minus
    makes them an amount."""
    found = Numbers()

    def take(m: re.Match) -> str:
        found.dates.setdefault(_day(m), m[0])
        return " " * len(m[0])

    rest = DATE.sub(take, text)
    for m in NUMBER.finditer(rest):
        minus = _MINUS_BEFORE.search(rest[: m.start()])
        start = minus.start() if minus else m.start()
        amount = (
            _MONEY_BEFORE.search(rest[: m.start()])
            or _MONEY_BEFORE.search(rest[:start])
            or _UNIT_AFTER.match(rest, m.end())
            or (minus and not _LIST_DASH.fullmatch(minus[0]))
        )
        if CODE.fullmatch(m[0]) and not amount:
            found.codes.setdefault(m[0], m[0])
        else:
            value = Decimal(re.sub(_GROUP, "", m[0]).replace(",", ".")).normalize()
            found.values.setdefault(-value if minus else value, text[start : m.end()])
    return found


def _blank(m: re.Match) -> str:
    return " " * len(m[0])


def _named_sections(text: str) -> list[re.Match]:
    """The sections ``text`` names. The commentary numbers them 1, 2.1, 2.2 ..., so a figure
    without a point is also a number like any other: after "Ziffer", unless a document stands beside
    it ("Ziff. 5 der KLV", not "die Ziffer 8 in den Verweisen"), and where it counts what "dieser
    Abschnitt" holds ("in diesem Abschnitt 10 Positionen")."""

    def is_one(m: re.Match) -> bool:
        before, after = text[: m.start()], text[m.end() :]
        if "." in m[1]:
            return True
        if m[0].lower().startswith("ziff"):
            of = _OF.match(after)
            owner = after[of.end() :] if of else ""
            return bool(
                _BESIDE.match(after)
                or re.match(_OTHER_DOCUMENT, owner)
                or _COMMENTARY.match(owner)
                or _TIED_BEFORE.search(before)
            )
        return not (_THIS.search(before) and re.match(r"\s+[A-ZÄÖÜ]", after))

    return [m for m in SECTION.finditer(text) if is_one(m)]


def _without(text: str, found: Sequence[re.Match]) -> str:
    """``text`` with blanks where ``found`` stands."""
    for m in found:
        text = text[: m.start()] + _blank(m) + text[m.end() :]
    return text


def _body(passage: Mapping) -> str:
    """The text of a passage without its section numbers: a reference to a section ("siehe Abschnitt
    2.4") and the number of its own heading are addresses, no values."""
    text, section = passage["text"], passage.get("section") or ""
    title = (passage.get("section_title") or "")[:20]
    if title:
        text = re.sub(rf"(?<![\d.,]){re.escape(section)}\.?\s+(?={re.escape(title)})", _blank, text)
    chapter, dot, _ = section.partition(".")
    if dot:  # "2. Inhaltliche Änderungen ... 2.1 Positionen ...": the chapter's heading before it
        text = re.sub(rf"^\s*{re.escape(chapter)}\.\s+(?=[A-ZÄÖÜ])", _blank, text)
    return _without(text, _named_sections(text))


def _known(cited: Sequence[Mapping], positions: Sequence[Mapping]) -> Numbers:
    """What a statement's numbers may be: those of the texts it cites and of the verified facts of
    the ``positions`` the code confirmed it for."""
    known = Numbers()
    for passage in cited:
        read = numbers(_body(passage))
        known.dates.update(read.dates)
        known.codes.update(read.codes)
        known.values.update(read.values)
        # "−20 %" in a passage also carries "20 % weniger"; the judges read the direction
        known.values.update({abs(v): w for v, w in read.values.items()})
    for position in positions:
        known.codes[position["bag_code"]] = position["bag_code"]
        for a, b, edition in pe._edition_steps(position):
            ends = [v for v in (pe._decimal(a), pe._decimal(b)) if v is not None]
            known.values.update({v: str(v) for v in ends})
            if len(ends) == 2:
                change = (ends[1] - ends[0]).normalize()
                known.values.update({change: "difference", abs(change): "difference"})
            if edition:
                known.dates.update(numbers(edition).dates)
        for check in position.get("checks") or []:
            if check.get("source") == "commentary":
                continue
            known.values.update(numbers(f"{check.get('expected') or ''} TP").values)
            if check["source"] == "official_amendment" and check.get("page"):
                known.values[Decimal(check["page"]).normalize()] = "page"
                known.dates.update(numbers(check.get("edition") or "").dates)
    return known


def _dated(day: Day, known: Numbers) -> bool:
    """A known date agrees with ``day`` in every part it gives."""
    return any(
        all(want in (None, have) for want, have in zip(day, other, strict=True))
        for other in known.dates
    )


def _unknown(read: Numbers, known: Numbers) -> list[str]:
    """The numbers of ``read`` that ``known`` does not have, as written."""
    years = {Decimal(day[0]).normalize() for day in known.dates if day[0]}
    lost = [written for day, written in read.dates.items() if not _dated(day, known)]
    lost += [code for code in read.codes if code not in known.codes]
    return lost + [w for v, w in read.values.items() if v not in known.values and v not in years]


def _of_another_document(text: str, m: re.Match) -> bool:
    """Whether the section at ``m`` is, by the words of its sentence, one of another document. What
    stands right behind it decides first ("der Analysenliste", "des Kommentars"); else the name of
    another document anywhere in the sentence is enough, also where the section stands right behind
    "Kommentar" and the name behind both ("Kommentar (Ziff. 2.4 im Anhang der KLV)"). Only what
    stands before "Kommentar" does not count then."""
    ends = [e.end() for e in _CLAUSE_END.finditer(text)]
    before = text[max([0, *(e for e in ends if e <= m.start())]) : m.start()]
    after = text[m.end() : min([len(text), *(e for e in ends if e > m.end())])].lstrip("»“”\"")
    if _BESIDE.match(after) or _OF_PROJECT.search(before):
        return True
    if of := _OF.match(after):
        owner = after[of.end() :]
        if _COMMENTARY.match(owner):
            return False
        if owner[:1].isupper() and not _OWN.match(owner):
            return True
    if _IN_COMMENTARY.search(before):
        before = ""
    return bool(re.search(rf"(?<!\w){_OTHER_DOCUMENT}", f"{before} | {after}"))


def _sections(text: str, cited: Sequence[Mapping]) -> tuple[str, list[Place]]:
    """The text without the sections it names, and those that are not the cited passages'."""
    found = _named_sections(text)
    if not found:
        return text, []
    named = [n for m in found for n in re.findall(r"\d+(?:\.\d+)*", m[1])]
    have = sorted({str(p.get("section")) for p in cited})
    foreign = [m for m in found if _of_another_document(text, m)]
    wrong = []
    if foreign:
        wrong = [Place("other_document", tuple(m[1] for m in foreign), tuple(have))]
    elif set(named) != set(have):
        wrong = [Place("section", tuple(dict.fromkeys(named)), tuple(have))]
    return _without(text, found), wrong


def _pages(text: str, cited: Sequence[Mapping]) -> list[Place]:
    """The pages the text names that are not the page of every cited passage."""
    have = sorted({p["page"] for p in cited})
    named = [n for m in PAGE.finditer(text) for n in re.findall(r"\d+", m[1])]
    wrong = [n for n in dict.fromkeys(named) if have != [int(n)]]
    return [Place("page", tuple(wrong), tuple(map(str, have)))] if wrong else []


def _editions(text: str, editions: Collection[str]) -> list[Place]:
    """The editions the text names by their date, or their year, that are none of ``editions``."""
    days = [_day(m) for e in editions if (m := DATE.fullmatch(e))]
    wrong, end = [], None
    found = [(m, _day(m)) for m in DATE.finditer(text)]
    found += [(m, (int(m[1]), None, None)) for m in _YEAR.finditer(DATE.sub(_blank, text))]
    for m, day in sorted(found, key=lambda f: f[0].start()):
        # labelled itself, or listed after one that is ("Ausgaben 2026-01-01 und 2026-07-01")
        listed = end is not None and re.fullmatch(_AND, text[end : m.start()])
        if not listed and not _LABEL.search(text[: m.start()]):
            continue
        end = m.end()
        if not any(
            all(a in (None, b) for a, b in zip(day, other, strict=True)) for other in days
        ):
            wrong.append(m[0])
    return [Place("edition", tuple(wrong), tuple(sorted(editions)))] if wrong else []


def _named_passages(text: str, cited: Sequence[Mapping]) -> tuple[str, list[Mapping], list[Place]]:
    """The text without the IDs it names, the cited passages so named (also without the edition or
    in another letter case), and the IDs that are not written as the statement cites them."""
    named, unknown = [], []

    def take(m: re.Match) -> str:
        written = m[0].lower()
        fits = [
            p for p in cited
            if written == (pid := p["passage_id"].lower()) or not m[1] and pid.endswith("/" + written)
        ]  # fmt: skip
        named.extend(fits)
        if [p["passage_id"] for p in fits] != [m[0]]:
            unknown.append(m[0])
        return _blank(m)

    text = PASSAGE.sub(take, text)
    places = [Place("passage", tuple(unknown), tuple(p["passage_id"] for p in cited))]
    return text, named, places if unknown else []


def check(
    text: str,
    cited: Sequence[Mapping],
    positions: Sequence[Mapping],
    *,
    confirmed: Collection[str] = (),
    names: Sequence[str] = (),
) -> Check:
    """What ``text`` says without evidence. ``cited`` are the records of its cited passages,
    ``positions`` the brief's selected ones; of these only those the code confirmed the statement
    for count (``confirmed``, empty for a statement left to the judges). ``names`` are the
    designations the code matched in it ("Vitamin B12"): their own numbers are the brief's."""
    written = text
    for name in names:
        text = text.replace(name, " " * len(name), 1)
    text, named, unknown = _named_passages(text, cited)
    text, misplaced = _sections(text, cited)
    official = [
        p
        for p in positions
        if p["bag_code"] in confirmed and brief_confirmation.officially_confirmed(p)
    ]
    editions = {p["edition"] for p in cited}
    editions |= {e for p in official for *_, e in pe._edition_steps(p) if e}
    read = numbers(text)
    lost = _unknown(read, _known(cited, official))
    said = [n for n in _unknown(read, _known(named, official)) if n not in lost] if named else []

    def ordered(found: Sequence[str]) -> tuple[str, ...]:
        return tuple(sorted(dict.fromkeys(found), key=written.find))

    return Check(
        ordered(lost),
        tuple([*unknown, *misplaced, *_pages(text, cited), *_editions(text, editions)]),
        ordered(said),
    )


def missing(text: str, cited: Sequence[Mapping], positions: Sequence[Mapping], **by) -> tuple:
    """Every number ``check`` holds against the statement, as written; empty when there is none."""
    return check(text, cited, positions, **by).numbers
