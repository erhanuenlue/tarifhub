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

One number needs no print: the commentary section in the one form "Abschnitt 2.4" (#189). It is
checked against the cited passages' records: the sections so named must be exactly those of the cited
passages. And the statement must begin with one of three fixed sentences (``_OWN_FORMS``) that follow
those of recorded answers, and behind it only words of those answers may follow (``MAY_FOLLOW``), no
number, date or address among them. In a freer text another source, an amount or a second section can
stand beside the number: five reviews of #189 found one each time. Nothing else releases a number version 4 of this guard held back,
because ``check`` first reads the statement as that version did, with only these section numbers
taken out. Any other form ("Kapitel 2.4", "Abschnitt «2.4»") is a number like every other.

A second reading only holds back. No section number, of a reference or of a heading, is evidence for
a value. A section in any form must be one of the cited passages and not one of another document
("Ziffer 2.4 der Analysenliste"). The other fields of the header stay refused, because a statement
passes one off as what the passage says: the title's date as the date of the change, the edition as
the day a tariff starts ("gilt ab der neuen Ausgabe 2026-07-01"), the page as any small number. So a
page and an edition must be printed in a cited text like every number, and besides be the page of
every cited passage and the edition of one. Where a statement names a passage by its ID, its numbers
must stand in that passage, not in another one cited beside it, and the ID must be written as cited.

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

# --- the exception: "Abschnitt 2.4", the section of the cited passages ----------------------------

_SECTION = r"Abschnitt (\d\.\d{1,2})"
_OF_IT = r"(?: des(?:selben)? Kommentars)?"
_AMOUNT = r"\d+(?:[.,]\d+)?"
_OWN_FORMS = [  # whole sentences: the section stands once, and every other number has its unit
    re.compile(rf"{form}(?:\.(?=\s+[A-ZÄÖÜ])|\.?\s*$)")
    for form in (
        rf"(?:Gültigkeit: )?Die Änderungen (?:aus|nach|in|gemäss) {_SECTION}{_OF_IT} treten per "
        rf"\d{{1,2}}\. (?:{'|'.join(m.capitalize() for m in pe.MONTHS)}) \d{{4}} in Kraft",
        rf"(?:Der )?{_SECTION}{_OF_IT} beschreibt die Kürzung der Auftragstaxe (?:als|um) {_AMOUNT} TP"
        rf"(?: und die Kürzung der \d+ umsatzstärksten Analysepositionen (?:als|um) {_AMOUNT}"
        rf"(?: bzw\. {_AMOUNT})? %)?",
        rf"Die Änderung der Position {pe.CODE.pattern} ist Teil einer umsatzstärksten "
        rf"Analysepositionen-Kürzung um {_AMOUNT} %, wie in der Tabelle im {_SECTION}{_OF_IT} beschrieben",
    )
]
# The words that may follow it, those of the two recorded answers that say more (b47d621e, bce9b6ab).
# A list of what may not follow, such as number words, is never complete
MAY_FOLLOW = frozenset(
    "Sie sie sind gegenüber transAL-2 vorgezogene vorgezogen Massnahmen Das Projekt das alle Positionen "
    "ausser den Schnellen Analysen neu tarifiert läuft planmässig parallel weiter und Der Kommentar "
    "bezeichnet als die werden Die Einsparungen Kosteneinsparungen künftig sollen überwacht".split()
)

# --- addresses a statement gives wrongly: what is only held back ----------------------------------

# A section as a statement may name it: "Abschnitt 2.4", "Abschnitte 2.4 und 2.5", "Ziff. 2.4". No
# amount follows ("Abschnitt 2.4 TP", "2.4 Millionen"). ``_named_sections`` takes out what only looks
# like one.
_NO_MORE = r"(?![\d.,]*\d)"
_NO_AMOUNT = (
    rf"(?!\.\s*(?i:{_MONTH})\b"
    rf"|\s*(?i:(?:{pe.UNIT}|CHF|Fr|Franken|Rappen|Punkten?|Prozent|Mio|Mrd|Millionen?|Milliarden?"
    r"|Mal|fach)\b|%))"
)
_MARK = r"[\s:(«»„“”\"]*"  # between a label and its number: "Abschnitt: 2.4", "Seite «5»"
_AND = r"\s*(?:,|/|-|–|\b(?:und|sowie|bis|oder)\b)\s*"
SECTION = re.compile(
    r"(?<!\w)(?i:(?:unter)?abschnitt(?:e?s|en?)?|abschn\.|kapitel[ns]?|kap\.|ziffern?|ziff\.)"
    rf"{_MARK}(\d{{1,2}}(?:\.\d{{1,2}})*{_NO_MORE}(?:{_AND}\d\.\d{{1,2}}{_NO_MORE})*){_NO_AMOUNT}"
)
# "Seite 5"; after a mark nothing may follow that counts or explains an amount ("laut dieser Seite:
# 59.4 TP", "Seite: 5 Analysen", "Seite: 5 (von 21.6 auf 16.6 TP)")
PAGE = re.compile(
    r"(?<!\w)(?:S\.|(?i:seiten?)\b)(?P<mark>[\s:(«»„“”\"]*)"
    rf"(\d{{1,3}}(?!\d|[.,]\d)(?:{_AND}\d{{1,3}}(?![\d.,]*\d))*){_NO_AMOUNT}"
)
_LABEL = re.compile(  # "Ausgabe 2026-01-01", "Kommentar der Ausgabe vom 1. Juli 2026": up to its date
    r"(?<!\w)(?:(?:[\w-]*ausgaben?|fassung(?:en)?|edition)"
    r"(?:\s+(?:des|vom|von|per|zum|zur|jahres))*[\s(:,«»„“”\"]+"
    r"|(?:BAG-)?kommentare?s?(?:\s+vom[\s(:,«»„“”\"]+|[\s(:,]+))$",
    re.IGNORECASE,
)
_YEAR = re.compile(r"(?<![\d.,'’-])(\d{4})(?![\d-]|[.,'’]\d)")
_MONTH_OF = re.compile(rf"\b({_MONTH})-?ausgabe\s+$", re.IGNORECASE)
PASSAGE = re.compile(
    r"(?<![\w/-])(?:(\d{4}-\d{2}-\d{2})/)?(p\d+/s[^\s/]+/(?:fn)?\d+)(?![\w/])", re.IGNORECASE
)
# The document of a section. Behind it: "Ziffer 2.4 KLV", "(Ziff. 2.4 im Anhang der KLV)",
# "(Abschnitt 2.4) von transAL-2", "Abschnitt 2.4 des Kommentars" (of no other one: "zur KLV")
_OTHER_DOCUMENT = (
    r"(?:(?:AL|AS|SR|KLV|KVG|KVV|GUMV|MedBG)\b(?!-(?!Fassung))|transAL(?:-\d)?|(?i:Anh\.|(?:\w+-)*(?:"
    r"\w*anh(?:a|ä)ng(?:e|es|en|s)?|\w*verordnung(?:en)?|\w*gesetz(?:e|es|en|buch\w*)?|\w*reglements?"
    r"|\w*(?<!spezia)listen?|\w+dokument(?:e|es|en|s)?|briefe?s?|\w*handbuch(?:e?s)?"
    r"|\w*mitteilung(?:en)?|\w*sammlung|\w*erlass(?:es)?|\w*bericht(?:e?s)?|\w*botschaft"
    r"|\w*programms?|\w*vertrag(?:e?s)?)\b))"
)
_ADJECTIVES = r"(?:[a-zäöüß]+e[nrms]?\s+)*"
_BESIDE = re.compile(  # not "in Abschnitt 3.2 die KLV", the object of the sentence
    r"[\s)»“”\",]*(?:(?:(?:des|der|dieses|dieser|von|vom|im|in|aus|zu|zur|zum|gemäss|laut|nach)\s+)+"
    rf"{_ADJECTIVES}(?:Artikels?\s+\d+\w*\s+(?:der|des)\s+)?)?{_OTHER_DOCUMENT}"
)
_OF = re.compile(
    r"[»“”\"]?\s+(?:des|der|dieses|dieser|desselben|derselben|von|vom)\s+(?:[a-zäöüß][\w-]*\s+)*"
)
_COMMENTARY = re.compile(r"(?:BAG-)?Kommentars?\b(?!\s+(?:zu|zur|zum|über)\b)")
_OWN = re.compile(r"(?:Dokuments?|\w*(?i:ausgabe|fassung)|BAG)\b(?!-)")
# Before it: "KLV, Ziffer 2.4", "der AL vom 1. Juli 2026, Ziffer 2.4", "transAL-2 (Abschnitt 2.4)",
# "in der KLV unter Abschnitt 3.2"; or at the head of the sentence: "Die KLV sieht in Abschnitt 3.2
# ... vor", but not "Die KLV wird in Abschnitt 3.2 erwähnt"
_DIRECTLY_BEFORE = re.compile(
    rf"(?<!\w){_OTHER_DOCUMENT}(?:\s+\d+)?(?:\s+vom\s+[\d.]+\s*\w*\s*\d{{4}})?(?:\s*[,(«]\s*|\s+)$"
)
_UNDER = re.compile(
    rf"\b(?i:in|aus|laut|gemäss|nach)\s+(?:der|dem|den)\s+{_ADJECTIVES}{_OTHER_DOCUMENT}\s+unter\s+$"
)
_HEAD = re.compile(
    rf"\s*(?i:(?:(?:in|im|laut|gemäss|nach|aus|die|der|das|dem|den)\s+){{0,2}}){_ADJECTIVES}{_OTHER_DOCUMENT}"
)
_MENTIONED = re.compile(r"\s*(?:[a-zäöüß]+\s+)?(?:erwähnt|genannt|zitiert|aufgeführt|beschrieben|erläutert)\b")
_CLAUSE_END = re.compile(rf"(?<!\bAnh\.)(?:{pe.SENTENCE_END.pattern})|;\s*")
_KOMMENTAR_BEFORE = re.compile(r"(?<!\w)Kommentars?[\s,(]+$")
_IN_IT = re.compile(r"\b(?:dies|jen|selb|gleich)\w*\s+$", re.IGNORECASE)  # "im selben Abschnitt"
_ARTICLE = re.compile(r"\b(?:im|der|dem|den)\s+$", re.IGNORECASE)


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


def _own_section(text: str, cited: Sequence[Mapping]) -> list[re.Match]:
    """Where ``text``, as the model wrote it, names the section of its cited passages in a form that
    needs no print; empty unless it begins with such a sentence, only words that may follow it do, and
    all of them stand in that section."""
    sentence = next(filter(None, (form.match(text) for form in _OWN_FORMS)), None)
    if not sentence or not MAY_FOLLOW.issuperset(re.findall(r"[^\s.,]+", text[sentence.end() :])):
        return []
    found = re.search(_SECTION, text)
    return [found] if {found[1]} == {str(p.get("section")) for p in cited} else []


def _document(text: str, m: re.Match) -> str | None:
    """The document its sentence gives the section at ``m`` to: "commentary", "other", or None. What
    stands behind the number comes first: "Laut Kommentar (Abschnitt 3.2 des Tarifvertrags)"."""
    starts = [e.end() for e in _CLAUSE_END.finditer(text, 0, m.start())]
    before, after = text[max([0, *starts]) : m.start()], text[m.end() :]
    of = _OF.match(after)
    owner = after[of.end() :] if of else ""
    if _COMMENTARY.match(owner):
        return "commentary"
    if _BESIDE.match(after):
        return "other"
    own = _OWN.match(owner)  # "der Originalfassung der KLV" is no version of the commentary
    if own and _BESIDE.match(owner, own.end()):
        return "other"
    if "." in m[1] and owner[:1].isupper() and not own:  # an owner no list has
        return "other"
    if _DIRECTLY_BEFORE.search(before) or _UNDER.search(before):
        return "other"
    if _HEAD.match(before) and "Kommentar" not in before and not _MENTIONED.match(after):
        return "other"
    return "commentary" if _KOMMENTAR_BEFORE.search(before) else None


def _named_sections(text: str) -> list[re.Match]:
    """The sections ``text`` names in any form. The commentary numbers them 1, 2.1, 2.2 ..., so a
    figure without a point is also a number like any other, unless its sentence gives it to a document
    ("Ziff. 5 der KLV"): after "Ziffer" ("die Ziffer 8 in den Verweisen"), and where it counts what
    the section holds ("im selben Abschnitt 10 Positionen", not "in Abschnitt 5 Gründe")."""

    def is_one(m: re.Match) -> bool:
        before = text[: m.start()]
        counts = re.match(r"\s+[A-ZÄÖÜ]", text[m.end() :])
        if "." in m[1]:
            return not (counts and _IN_IT.search(before))
        if _document(text, m):
            return True
        if m[0].lower().startswith("ziff"):
            return False
        return not (_IN_IT.search(before) or counts and _ARTICLE.search(before))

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


def _known(texts: Sequence[str], positions: Sequence[Mapping]) -> Numbers:
    """What a statement's numbers may be: those of the cited ``texts`` and of the verified facts of
    the ``positions`` the code confirmed it for."""
    known = Numbers()
    for text in texts:
        read = numbers(text)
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


def _sections(text: str, found: Sequence[re.Match], cited: Sequence[Mapping]) -> list[Place]:
    """The sections ``found`` in ``text`` that are another document's or not the cited passages'."""
    have = tuple(sorted({str(p.get("section")) for p in cited}))
    foreign = tuple(m[1] for m in found if _document(text, m) == "other")
    if foreign:
        return [Place("other_document", foreign, have)]
    named = tuple(dict.fromkeys(n for m in found for n in re.findall(r"\d+(?:\.\d+)*", m[1])))
    return [Place("section", named, have)] if named and set(named) != set(have) else []


def _pages(text: str, cited: Sequence[Mapping]) -> list[Place]:
    """The pages the text names that are not the page of every cited passage."""
    have = sorted({p["page"] for p in cited})
    named = [
        n
        for m in PAGE.finditer(text)
        if not m["mark"].strip() or re.match(r"\s*(?:[).,;»“”\"]|\((?![^)]*(?:\d[.,]\d|TP|CHF|%))|$)", text[m.end() :])
        for n in re.findall(r"\d+", m[2])
    ]
    wrong = [n for n in dict.fromkeys(named) if have != [int(n)]]
    return [Place("page", tuple(wrong), tuple(map(str, have)))] if wrong else []


def _editions(text: str, editions: Collection[str]) -> list[Place]:
    """The editions the text names by their date, or their year, that are none of ``editions``."""
    days = [_day(m) for e in editions if (m := DATE.fullmatch(e))]
    wrong, end = [], None
    found = [(m, _day(m)) for m in DATE.finditer(text)]
    for m in _YEAR.finditer(DATE.sub(_blank, text)):
        month = _MONTH_OF.search(text[: m.start()])  # "Januarausgabe 2026"
        found.append((m, (int(m[1]), month and pe.MONTHS.index(month[1].lower()) + 1, None)))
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
    official = [
        p
        for p in positions
        if p["bag_code"] in confirmed and brief_confirmation.officially_confirmed(p)
    ]
    editions = {p["edition"] for p in cited}
    editions |= {e for p in official for *_, e in pe._edition_steps(p) if e}
    # as number-guard/4: every number of the statement, the one exception taken out
    own = numbers(_without(text, _own_section(written, cited)))
    lost = _unknown(own, _known([p["text"] for p in cited], official))
    # what only holds back: no section number, named or printed, is evidence for a value
    sections = _named_sections(text)
    read = numbers(_without(text, sections))
    lost += _unknown(read, _known([_body(p) for p in cited], official))
    said = _unknown(read, _known([_body(p) for p in named], official)) if named else []

    def ordered(found: Sequence[str]) -> tuple[str, ...]:
        return tuple(sorted(dict.fromkeys(found), key=written.find))

    places = [*unknown, *_sections(text, sections, cited), *_pages(text, cited)]
    return Check(
        ordered(lost),
        tuple([*places, *_editions(text, editions)]),
        ordered([n for n in said if n not in lost]),
    )


def missing(text: str, cited: Sequence[Mapping], positions: Sequence[Mapping], **by) -> tuple:
    """Every number ``check`` holds against the statement, as written; empty when there is none."""
    return check(text, cited, positions, **by).numbers
