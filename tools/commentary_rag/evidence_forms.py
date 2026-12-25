"""The short statements about one change: which form a change is, and the wording Erhan approved for it.

Pure rules over the two cells of a text change, the two values of a tariff and one row of the commentary's table.
Nothing here reads a file, an approval or a page, and nothing is written freely: ``WORDING`` holds every form's text as
Erhan approved it on 25 December 2026 (docs/evidence/2026-12-25-short-answers), with named slots, and code fills a slot
only with what the cells hold. An approval names the wording it was given for, so a text changed here loses it
(``evidence_answer.granted``).

A form fits a change exactly or not at all: every pattern is matched against the whole numbered item, and the rest of the
cell has to be unchanged. Another wording gives no form, and the general sentence stays.

Position numbers are a set (``position_sets``): two lists are compared by what is new, unchanged and removed, never by
their words, and no changed run of words that holds a number is ever set against another one.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

WORDING: dict[str, dict[str, str]] = {
    "new_position_columns": {"Limitationen": "Limitation", "Kumulierbarkeit": "Kumulierbarkeit", "Bemerkungen": "Bemerkungen"},
    "list_text_below": {"lead": "Genauer steht es in der Analysenliste, Spalte «Limitationen»:"},
    "position_set": {
        "limitation": "Neue Limitation ab dem {day}",
        "added": "Ab dem {day} neu nicht kumulierbar mit {added}.",
        "kept": "Unverändert nicht kumulierbar mit {kept}.",
        "empty": "Vorher stand in der Spalte «Kumulierbarkeit» nichts.",
        "card": "Nicht kumulierbar mit",
    },
    "contents_only": {
        "note": "Diese Anpassung betrifft nur das Inhaltsverzeichnis im PDF der Liste. Der Vergleich der Excel-Dateien zeigt sie darum nicht.",
    },
    "reference_edition": {
        "general": "Geänderter Verweis auf die «Bonnes Pratiques» ab dem {day} ({place})",
        "conditional": "Geänderter Verweis auf die «Bonnes Pratiques» für die Hochdurchsatz-Sequenzierung ab dem {day} ({place})",
        "item": "Bemerkungen, Ziffer {item}",
        "no_item": "Bemerkungen",
        "before": "Dezember 2014",
        "after": "Version 2 vom Januar 2026, Kapitel 4 bis 8",
    },
    "sr_number": {
        "text": "Redaktionelle Korrektur: Ab dem {day} steht in Ziffer {item} der Limitationen die richtige Nummer des "
        "Medizinalberufegesetzes, SR 811.11 statt SR 11.11.",
    },
    "double_word": {
        "text": "Redaktionelle Korrektur: Ab dem {day} ist in Ziffer {item} der Limitationen das doppelte «und» entfernt.",
    },
    "spelling_workbook_only": {
        "text": "Der Schreibfehler in Ziffer {item} der Bemerkungen wurde nur in der Excel-Datei korrigiert. Dort steht neu "
        "«Hochdurchsatz-Sequenzierung» statt «Hochdurchsatz-sSequenzierung». Im PDF per {start} stand es schon richtig.",
    },
    "language_workbook_only": {
        "text": "In der Excel-Spalte «Gynäkologie und Geburtshilfe» steht ab {end} «Ja» statt «Oui». Die Bedeutung bleibt gleich. "
        "Im PDF ist das Fachgebiet in beiden Fassungen aufgeführt.",
    },
    "percent_of_commentary": {
        "exact": "Der BAG-Kommentar nennt eine Kürzung um {percent} %. Das ergibt {exact} Taxpunkte.",
        "rounded": "Der BAG-Kommentar nennt eine Kürzung um {percent} %. Das ergibt {exact} Taxpunkte, auf eine Dezimalstelle gerundet {rounded}.",
    },
    "cumulation_limit": {
        "text": "Ab dem {day} ist {position} mit {other} noch bis maximal {after} Taxpunkte pro Tag kumulierbar, bisher bis maximal {before}.",
    },
}
# the columns of a new position that stand at the top, in the order of the approved sheet
TOP_COLUMNS = tuple(WORDING["new_position_columns"])
WRONG_SPELLING, RIGHT_SPELLING = "Hochdurchsatz-sSequenzierung", "Hochdurchsatz-Sequenzierung"
# where a corrected or purely editorial statement stands, behind what changes in substance: 1 a correction, 2 what
# concerns the workbook alone; every other form 0
EDITORIAL = {"sr_number": 1, "double_word": 1, "spelling_workbook_only": 2, "language_workbook_only": 2}

_TP = r"\d+(?:\.\d+)?"
_DAY = r"\d{1,2}\. [A-Za-zä]+ \d{4}"
_NUMBER = r"\d{4}\.\d{2}"
_NUMBERS = rf"{_NUMBER}(?:, {_NUMBER})*(?: und {_NUMBER})?"
_SLOTS = {
    "day": _DAY, "start": _DAY, "end": _DAY, "item": r"\d{1,2}", "added": _NUMBERS, "kept": _NUMBERS, "position": _NUMBER,
    "other": _NUMBER, "before": r"\d+", "after": r"\d+", "percent": _TP, "exact": _TP, "rounded": _TP,
}


def _pattern(template: str, **own: str) -> str:
    """A wording as a pattern: its words exactly, each slot by what may stand there."""
    parts = re.split(r"\{(\w+)\}", template)
    return "".join(({**_SLOTS, **own})[p] if i % 2 else re.sub(r"\\([ -])", r"\1", re.escape(p)) for i, p in enumerate(parts))


def _forms() -> tuple[dict[str, str], dict[str, str]]:
    w = {form: {name: _pattern(text) for name, text in named.items() if "{place}" not in text} for form, named in WORDING.items()}
    place = rf"(?:{w['reference_edition']['item']}|{w['reference_edition']['no_item']})"
    edition = [_pattern(WORDING["reference_edition"][k], place=place) for k in ("general", "conditional")]
    texts = {
        "reference_edition": "|".join(edition),
        "position_set": rf"{w['position_set']['added']} (?:{w['position_set']['kept']}|{w['position_set']['empty']})",
        "percent_of_commentary": f"{w['percent_of_commentary']['exact']}|{w['percent_of_commentary']['rounded']}",
        **{f: w[f]["text"] for f in ("sr_number", "double_word", "spelling_workbook_only", "language_workbook_only", "cumulation_limit")},
        "new_position_columns": r"[\s\S]*\S[\s\S]*",
    }
    headings = {"position_set": w["position_set"]["limitation"], "new_position_columns": "|".join(w["new_position_columns"].values())}
    return texts, headings


# the whole text of a statement of each form; a form of HEADINGS shows an official text verbatim under this heading
TEXTS, HEADINGS = _forms()


# --- the cells ---------------------------------------------------------------------------------------


def norm(text: str) -> str:
    """The words with single spaces: a line break or other spacing is no difference."""
    return " ".join(text.split())


_ITEM = re.compile(r"^[ \t]*(\d{1,2})\.(?!\d)", re.MULTILINE)


def numbered_items(text: str) -> dict[str, str] | None:
    """The numbered items of a cell, each as the cell spells it, by number: 1, 2, 3 ... from its first line on. None
    where the cell does not consist of such items."""
    starts: list[int] = []
    for m in _ITEM.finditer(text):
        if int(m[1]) == len(starts) + 1:
            starts.append(m.start())
    if not starts or text[: starts[0]].strip():
        return None
    return {str(n): text[a:b].strip() for n, (a, b) in enumerate(zip(starts, [*starts[1:], len(text)], strict=True), 1)}


def changed_item(before: str, after: str) -> tuple[str, str, str] | None:
    """The one numbered item that differs, where both cells have the same items: its number and both wordings."""
    old, new = numbered_items(before), numbered_items(after)
    if old is None or new is None or list(old) != list(new):
        return None
    differ = [n for n in old if norm(old[n]) != norm(new[n])]
    return (differ[0], old[differ[0]], new[differ[0]]) if len(differ) == 1 else None


# a list that is nothing but its fixed words and position numbers
_AND = r"(?:\s*[,;]\s*(?:und\s+)?|\s+und\s+)"
_LIST = re.compile(rf"\s*[Nn]icht\s+kumulierbar\s+mit\s+({_NUMBER}(?:{_AND}{_NUMBER})*)\s*\.?\s*")
# a position number however it is written: with one or two decimals, or bare where it cannot be a year
_ANY_NUMBER = re.compile(r"(?<!\d)(?:\d{4}\.\d|(?!19|20)\d{4}(?![\d.,]*\d))")


def holds_position(text: str) -> bool:
    """Whether words of a cell hold what may be a position number. Rather one too many: such words are only not named."""
    return _ANY_NUMBER.search(text) is not None


def position_list(text: str) -> list[str] | None:
    """The numbers of a cell that is nothing but «Nicht kumulierbar mit» and numbers, in its order; [] for an empty cell,
    None for any other text."""
    if not text.strip():
        return []
    found = _LIST.fullmatch(text)
    return list(dict.fromkeys(re.findall(_NUMBER, found[1]))) if found else None


def position_sets(before: str, after: str) -> tuple[list[str], list[str], list[str]] | None:
    """What is new, unchanged and removed between two such lists, one of which may be empty. None where one of the two
    cells says anything else: no set is claimed there."""
    old, new = position_list(before), position_list(after)
    if old is None or new is None or not (old or new):
        return None
    return [n for n in new if n not in old], [n for n in new if n in old], [n for n in old if n not in new]


def listed(numbers: list[str]) -> str:
    """«1525.00, 1526.00 und 1779.00»."""
    return numbers[0] if len(numbers) == 1 else f"{', '.join(numbers[:-1])} und {numbers[-1]}"


# --- which form a text change is ---------------------------------------------------------------------

Slots = dict[str, str]

_SEQUENCING = r"Hochdurchsatz(?:sequenzierung|-Sequenzierung|-sSequenzierung)"
_HEAD = (
    rf"(?:Die Analysen müssen|Bei Durchführung der Analysen mittels (?P<a>{_SEQUENCING}) müssen sie|"
    rf"Bei Durchführung mittels (?P<b>{_SEQUENCING}) müssen die Analysen)"
)
_SOCIETY = r"der Schweizerischen Gesellschaft für Medizinische Genetik \(SGMG\)"
_WHERE = r"(?P<end>Das Dokument ist einsehbar unter:? www\.bag\.admin\.ch/ref\.?)"
_NUMBERED = r"(?:\d{1,2}\. )?"
# the cells hold seven slightly different wordings of each: this is all in which they differ
_EDITION_BEFORE = re.compile(
    rf"{_NUMBERED}(?P<head>{_HEAD}) gemäss den „Bonnes Pratiques“ (?:vom|von) Dezember 2014 {_SOCIETY} durchgeführt werden\. {_WHERE}"
)
_EDITION_AFTER = re.compile(
    rf"{_NUMBERED}(?P<head>{_HEAD}) gemäss den Kapiteln 4 bis 8 der „Bonnes Pratiques“,? {_SOCIETY}, Version 2 vom Januar 2026, "
    rf"durchgeführt werden\. {_WHERE}"
)


def _place(before: str, after: str) -> tuple[str | None, str, str] | None:
    """What has to be exactly the form: the one changed item, or the whole of two cells without numbered items."""
    if item := changed_item(before, after):
        return item[0], norm(item[1]), norm(item[2])
    if numbered_items(before) is None and numbered_items(after) is None and before.strip() and after.strip():
        return None, norm(before), norm(after)
    return None


def _reference_edition(column: str, before: str, after: str, position: str) -> Slots | None:
    """The one item that names the «Bonnes Pratiques» changes from their edition of 2014 to chapters 4 to 8 of version 2,
    and nothing else but the corrected spelling. With the condition where the item has one."""
    place = _place(before, after) if column == "Bemerkungen" else None
    old = _EDITION_BEFORE.fullmatch(place[1]) if place else None
    new = _EDITION_AFTER.fullmatch(place[2]) if place else None
    if old is None or new is None or old["end"] != new["end"]:
        return None
    if old["head"].replace(WRONG_SPELLING, RIGHT_SPELLING) != new["head"] or WRONG_SPELLING in new["head"]:
        return None
    return {"kind": "conditional" if old["a"] or old["b"] else "general", **({"item": place[0]} if place[0] else {})}


def _one_exchange(before: str, after: str, old: str, new: str) -> bool:
    """The text holds ``old`` once, and with ``new`` in its place it is the later text."""
    return before.count(old) == 1 and before.replace(old, new) == after


def _sr_number(column: str, before: str, after: str, position: str) -> Slots | None:
    item = changed_item(before, after) if column == "Limitationen" else None
    fits = item and _one_exchange(norm(item[1]), norm(item[2]), "MedBG, SR 11.11)", "MedBG, SR 811.11)")
    return {"item": item[0]} if fits else None


def _double_word(column: str, before: str, after: str, position: str) -> Slots | None:
    item = changed_item(before, after) if column == "Limitationen" else None
    return {"item": item[0]} if item and _one_exchange(norm(item[1]), norm(item[2]), " und und ", " und ") else None


def _spelling(column: str, before: str, after: str, position: str) -> Slots | None:
    """The spelling of one item is corrected; beside it that item may change by the form of the new edition alone."""
    item = changed_item(before, after) if column == "Bemerkungen" else None
    if item is None or norm(item[1]).count(WRONG_SPELLING) != 1 or norm(item[2]).count(RIGHT_SPELLING) != 1 or WRONG_SPELLING in item[2]:
        return None
    alone = _one_exchange(norm(item[1]), norm(item[2]), WRONG_SPELLING, RIGHT_SPELLING)
    return {"item": item[0]} if alone or _reference_edition(column, before, after, position) else None


def _language(column: str, before: str, after: str, position: str) -> Slots | None:
    return {} if (column, before.strip(), after.strip()) == ("Gynäkologie und Geburtshilfe", "Oui", "Ja") else None


def _limit(column: str, before: str, after: str, position: str) -> Slots | None:
    """The same other position, a lower limit per day, and nothing else."""
    said = re.compile(rf"Kumulierbar mit ({_NUMBER}) bis maximal (\d+) Taxpunkte pro Tag")
    old, new = (said.fullmatch(norm(t)) if column == "Kumulierbarkeit" else None for t in (before, after))
    if not old or not new or old[1] != new[1] or old[1] == position or int(new[2]) >= int(old[2]):
        return None
    return {"position": position, "other": old[1], "before": old[2], "after": new[2]}


def _position_set(column: str, before: str, after: str, position: str) -> Slots | None:
    """Exclusions that are only added. For a removed one no sentence is approved."""
    sets = position_sets(before, after) if column == "Kumulierbarkeit" else None
    if sets is None or not sets[0] or sets[2]:
        return None
    return {"added": listed(sets[0]), **({"kept": listed(sets[1])} if sets[1] else {})}


def _new_limitation(column: str, before: str, after: str, position: str) -> Slots | None:
    """A limitation where there was none: shown verbatim."""
    return {"limitation": after} if column == "Limitationen" and not before.strip() and after.strip() else None


_RULES: list[tuple[str, Callable[[str, str, str, str], Slots | None]]] = [
    ("reference_edition", _reference_edition), ("position_set", _new_limitation), ("position_set", _position_set),
    ("cumulation_limit", _limit), ("sr_number", _sr_number), ("double_word", _double_word),
    ("spelling_workbook_only", _spelling), ("language_workbook_only", _language),
]


def text_forms(column: str, before: str, after: str, position: str) -> list[tuple[str, Slots]]:
    """The forms one text change is, each with what fills its wording; [] where it is none of them."""
    return [(form, slots) for form, rule in _RULES if (slots := rule(column, before, after, position)) is not None]


def said(form: str, slots: Slots, *, day: str | None, start: str, end: str) -> dict[str, str] | None:
    """The statement of a form with its slots filled: ``text``, and where the form has them ``heading`` (over an official
    text shown verbatim), ``before`` and ``after``. ``day`` is the approved date of this change, ``start`` and ``end`` the
    validity dates of the two lists. None where the wording needs the approved date and there is none."""
    w = WORDING[form]
    dates = {"start": start, "end": end}
    if form in ("spelling_workbook_only", "language_workbook_only"):
        return {"text": w["text"].format(**dates, **slots)}
    if day is None:
        return None
    if form == "reference_edition":
        place = w["item"].format(item=slots["item"]) if "item" in slots else w["no_item"]
        return {"text": w[slots["kind"]].format(day=day, place=place), "before": w["before"], "after": w["after"]}
    if form == "position_set":
        if "limitation" in slots:
            return {"heading": w["limitation"].format(day=day), "text": slots["limitation"]}
        kept = w["kept"].format(kept=slots["kept"]) if "kept" in slots else w["empty"]
        return {"text": f"{w['added'].format(day=day, added=slots['added'])} {kept}"}
    return {"text": w["text"].format(day=day, **slots)}


# --- the percentage of the commentary ------------------------------------------------------------------

TABLE_HEAD = ("Bezeichnung", "Pos.-Nr.", "Kürzung um (in %)")


def table_row(row: str, position: str) -> tuple[str, str, str] | None:
    """The row of the commentary's table in its three columns, split at the position number and the last number."""
    found = re.fullmatch(rf"(\S.*?) ({re.escape(position)}) ({_TP})", row)
    return (found[1], found[2], found[3]) if found else None


def percent_said(before: str, after: str, percent: str) -> str | None:
    """What the percentage of the commentary's table gives, computed exactly, or None where the published value is not
    that result rounded half up to one decimal. The percentage is never taken from the two tariffs."""
    try:
        old, new, p = Decimal(before), Decimal(after), Decimal(percent)
    except InvalidOperation:
        return None
    if not 0 < p < 100:
        return None
    exact = old * (100 - p) / 100
    if exact.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP) != new:
        return None
    plain = f"{exact.normalize():f}"
    w = WORDING["percent_of_commentary"]
    return w["exact"].format(percent=percent, exact=plain) if exact == new else w["rounded"].format(percent=percent, exact=plain, rounded=after)
