"""The 66 changes and 42 sections, and what code can say about them without a model."""

import hashlib
import json
import re
from functools import cache

from . import config

MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]


@cache
def load() -> dict:
    raw = config.CASES.read_bytes()
    if hashlib.sha256(raw).hexdigest() != config.CASES_SHA256:
        raise SystemExit("STOP: data/cases.json is not the prepared file")
    return json.loads(raw)


@cache
def changes() -> dict[str, dict]:
    return {change["id"]: change for change in load()["changes"]}


@cache
def sections() -> dict[tuple[str, str], dict]:
    return {(section["edition"], section["section"]): section for section in load()["sections"]}


def section_of(change_id: str) -> dict:
    change = changes()[change_id]
    return sections()[change["edition"], change["section"]]


def sids(change_id: str) -> list[str]:
    return [sentence["sid"] for sentence in section_of(change_id)["sentences"]]


def date(edition: str) -> str:
    year, month, day = edition.split("-")
    return f"{int(day)}. {MONTHS[int(month) - 1]} {year}"


def plain(text: str) -> str:
    return re.sub(r"\W+", "", text).lower()


@cache
def _sentences_by_group() -> dict[str, set[str]]:
    """The sentences of at least 30 letters that stand in the sections of one group only."""
    found: dict[str, set[str]] = {"learn": set(), "select": set(), "untouched": set()}
    for change in changes().values():
        found[change["group"]] |= {
            text for s in section_of(change["id"])["sentences"] if len(text := plain(s["text"])) >= 30
        }
    return {
        group: texts - set().union(*(other for name, other in found.items() if name != group))
        for group, texts in found.items()
    }


def groups_in(text: str) -> set[str]:
    """The groups whose sentences stand in a text, whoever wrote it: the guard looks at the words themselves."""
    flat = plain(text)
    return {group for group, texts in _sentences_by_group().items() if any(t in flat for t in texts)}


_NUMBER = r"(?<![\d.])\d{4}(?:\.\d{2})?(?![\d]|\.\d)"
_RANGE = re.compile(rf"({_NUMBER})\s*(?:-|–|bis)\s*({_NUMBER})")


def positions_named(text: str) -> list[str]:
    """The positions a text names, by number or range. Four digits without a decimal part count only beside the word
    «Position» and never as a year."""
    beside = "osition" in text

    def is_position(number: str) -> bool:
        return "." in number or (beside and not 1900 <= int(number) <= 2099)

    named = {}
    ranges = [m for m in _RANGE.finditer(text) if is_position(m[1]) and is_position(m[2])]
    for m in ranges:
        named[m.start()] = f"{m[1]} bis {m[2]}"
    for m in re.finditer(_NUMBER, text):
        if is_position(m[0]) and not any(r.start() <= m.start() < r.end() for r in ranges):
            named[m.start()] = m[0]
    return list(dict.fromkeys(named[start] for start in sorted(named)))


def table(change_id: str) -> dict[str, list[str]]:
    """Per sentence of the section the positions it names: built by code, no model asked."""
    return {s["sid"]: positions_named(s["text"]) for s in section_of(change_id)["sentences"]}
