"""The number guard of an answer (issues #182 and #186): a statement is shown only when every number
in it, dates and position numbers included, is printed where the user is sent to read it.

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

VERSION = "number-guard/4"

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


def _known(cited: Sequence[Mapping], positions: Sequence[Mapping]) -> Numbers:
    """What a statement's numbers may be: those of the texts it cites and of the verified facts of
    the ``positions`` the code confirmed it for."""
    known = Numbers()
    for passage in cited:
        read = numbers(passage["text"])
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


def missing(
    text: str,
    cited: Sequence[Mapping],
    positions: Sequence[Mapping],
    *,
    confirmed: Collection[str] = (),
    names: Sequence[str] = (),
) -> tuple[str, ...]:
    """The numbers of ``text`` without evidence, as written and in their order. ``cited`` are the
    records of its cited passages, ``positions`` the brief's selected ones; of these only those the
    code confirmed the statement for count (``confirmed``, empty for a statement left to the
    judges). ``names`` are the designations the code matched in it ("Vitamin B12"): their own
    numbers are the brief's."""
    for name in names:
        text = text.replace(name, " " * len(name), 1)
    for passage in cited:  # the ID of a cited passage names that passage, nothing else
        text = re.sub(rf"(?<!\w){re.escape(passage['passage_id'])}(?![\w/])", " ", text)
    known = _known(
        cited,
        [
            p
            for p in positions
            if p["bag_code"] in confirmed and brief_confirmation.officially_confirmed(p)
        ],
    )
    years = {Decimal(day[0]).normalize() for day in known.dates if day[0]}
    read = numbers(text)
    lost = [written for day, written in read.dates.items() if not _dated(day, known)]
    lost += [code for code in read.codes if code not in known.codes]
    lost += [w for v, w in read.values.items() if v not in known.values and v not in years]
    return tuple(sorted(lost, key=text.index))
