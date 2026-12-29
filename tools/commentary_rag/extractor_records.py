"""The records for the next data version of the Z3 change extractor, with the causes of wrong labels
corrected (issue #257).

V1 and V2 keep their build: the vendored scripts of ``probe_records/``, the frozen split, the marks and
every file ``extractor_v2_freeze.json`` pins stay as they are. This module reads the same 53 pinned
documents and corrects the four causes, and it filters by role first:

* **Sentences** (:func:`sentences`). A commentary is read as one text. The printed page number and the
  footnote marks and links at the foot of a page are taken out, so a sentence that runs over a page break
  is whole. A numbered heading ends the sentence before it, also when only its number stands on the line.
* **Languages** (:func:`changes`). Two full lists are compared in the sheets Deutsch, Français and
  Italiano. A record says in which of them the text changed (``sprachen``), the report which language a
  list does not print. An amendment document is German and prints no change of another language alone.
* **Amendment sheets** (:func:`sheet_rows`). Column heads may stand between "Pos. Nr." and the code.
* **Reasons** (:func:`reason`). A reason beside a date before the edition explains an earlier decision
  and is no reason of this change. "Nicht korrekt" or "konnte nicht ... werden und" is a reason too.
* **Roles** (:class:`Withheld`). A section of a test family is dropped before a sentence is cut from it,
  with the sections behind it whose headings the build of the split missed.

New sentences need a split version and marks of their own before anything is trained on them. So this
output is no data version yet: the records go to a folder outside every git work tree, and only numbers
are printed.

    scripts/analyst python tools/commentary_rag/extractor_records.py build --raw <dir> --out <dir>

``--raw`` is the folder ``probe_records/build_records.py fetch`` wrote.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import takewhile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "probe_records"))

import build_records as br
import change_extractor as ce
import extractor_dataset as ds
import extractor_rules_v2 as rules
import extractor_sheet_check as lists
from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
ROWS_FILE = HERE / "extractor_v2_rows.json"
GERMAN = lists.SHEETS[0]

# The amendment documents of each commentary, and the commentaries that share a pair of full lists: as in
# probe_records/count_records.py, which runs as a script and cannot be imported (a test compares them).
AMENDMENTS = {"2022-01-01": ("2022-01-01", "2022-02-01")}  # every other edition has its own alone
SHARED = {
    "2022-07-01": ("2022-08-01",),
    "2023-01-01": ("2023-01-01-urgent",),
    "2023-01-01-urgent": ("2023-01-01",),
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
_FOOTER = re.compile(r"(?:Seite )?(\d{1,2})(?: ?(?:von|/) ?\d{1,2})?")
_FOOTNOTE = re.compile(r"\d{1,2}|.*(?:https?://|www\.| > ).*")
_LEADERS = re.compile(r"\.{5,}")
_HEADING = re.compile(
    r"^(\d(?:\.\d{1,2})?)\.?(?:[ \n]+(?!(?:"
    + "|".join(_MONTHS)
    + r")\b)(?=[A-ZÄÖÜ«„\"]|\d{4}[.:]\d\d))",
    re.M,
)
_CONTENTS = re.compile(  # "2.1", "2." or "2 Tarife"; "3" alone may be a page, "1. Juli" is a date
    r"^\s*(\d(?:\.\d{1,2}(?=\.?(?:\s|$))|(?=\.(?:\s|$))|(?= +[A-ZÄÖÜ«„])))(?!\.? +(?:"
    + "|".join(_MONTHS)
    + r")\b)",
    re.M,
)
_CHAPTER = re.compile(
    r"^(\d)\.?[ \n]+(?!(?:" + "|".join(_MONTHS) + r")\b)([A-ZÄÖÜ«„][^\n]*)", re.M
)
_JOINED = re.compile(  # the footer of a page or the number of a heading behind the first words of a sentence
    r"\S\s+(?:Seite \d{1,2} (?:von|/) \d{1,2}\b"
    r"|\d\.\d{1,2}\.?\s+(?!TP\b|Taxpunkt|Prozent|CHF\b|Franken\b|Mio)(?=[A-ZÄÖÜ«„\"]|\d{4}[.:]\d\d)"
    r"|(?P<chapter>\d)\.?\s+(?P<title>[A-ZÄÖÜ«„].*))"
)
_COLON = re.compile(r"(?<![\d.:])(\d{4}):(\d\d)(?!\d)")  # "3093:00", as one commentary prints 3093.00
_NUMBER_ALONE = re.compile(r"\d\.\d{1,2}\.?")
_POSITION_TITLE = re.compile(r"Position(?:en)? \d{4}[.:]\d\d\b")
_ENDS = re.compile(r"[.!?:][»“\")]?\s*$")
_HEADS = "Bezeichnung|Fachbereich|FB|AG|TP|Limitationen"
_SHEET = re.compile(rf"Pos\. ?Nr\.((?: (?:{_HEADS}))*) (\d{{4}}\.\d{{2}})( TP)?(?= )")
_VALUE = re.compile(r"\d[\d.,']*")
_DATE = re.compile(
    r"(?<![\d.])(?:(?:(\d{1,2})\. ?)?(\d{1,2})\. ?|(?:(\d{1,2})\. )?("
    + "|".join(_MONTHS)
    + r") )?(20\d\d)(?!\.?\d)"
)
_NOW = re.compile(r"\b(?:wird|werden|tritt|treten)\b")
# Reasons without a causal word: the old text is wrong, or something could not be done and a decision follows.
_WRONG = re.compile(r"\bnicht (?:mehr )?(?:gebräuchlich|korrekt)\b")
_FAILED = re.compile(r"\bkonnten?\b[^;:]*\bnicht\b[^;:]*\bwerden\b(?= und\b)")
_AFTER_TITLE = re.compile(
    r"(?<=[^\s.:;,])\s+(?=(?:Die|Der|Das|Den|Dem|Diese[mnrs]?|Eine?[mnrs]?|In de[mnr])\s)"
)
FRONT = "0"  # the text before the first heading
_BREAK = "\f"  # stands for a page that is left out: no sentence runs over it


def norm(text: str) -> str:
    """Text as every record holds it: NFC, one space between words."""

    return " ".join(unicodedata.normalize("NFC", text).split())


def codes_of(sentence: str) -> list[str]:
    """The positions a sentence names, each once and in order."""

    return sorted({code for code, _, _ in ce.mentions(_COLON.sub(r"\1.\2", sentence))})


def joined(sentence: str, chapters: Iterable[tuple[str, str]] = ()) -> bool:
    """Whether the footer of a page or the number of a heading stands inside a sentence. The number of a
    chapter counts with its title alone (:func:`_chapters`): "2 Positionen" is no heading."""

    at = 0
    while found := _JOINED.search(sentence, at):
        if not found["chapter"] or any(
            found["chapter"] == number and found["title"].startswith(title)
            for number, title in chapters
        ):
            return True
        at = found.start("chapter")
    return False


@dataclass(frozen=True)
class Sentence:
    """One sentence of a commentary, with the page and the section it begins in."""

    page: int
    section: str
    text: str
    joined: bool = False  # a footer or a heading stands inside, see the function of that name


@dataclass(frozen=True)
class Withheld:
    """What the frozen split gives to a test family in one commentary: the numbers of its sections, and
    its positions, the second line of defence. No other family names one of them in the same edition.
    ``others`` are the sections the split gives to the other families."""

    sections: frozenset[str] = frozenset()
    codes: frozenset[str] = frozenset()
    source: str = ""
    others: frozenset[str] = frozenset()

    @classmethod
    def of(cls, source: str, split: Mapping) -> Withheld:
        """The test families' share of the commentary ``source``."""

        families = [f for f in split["families"] if f["role"] == "test"]

        def named(some: Iterable[Mapping]) -> frozenset[str]:
            sections = [s.split("|", 1) for f in some for s in f["sections"]]
            return frozenset(title.split()[0] for edition, title in sections if edition == source)

        return cls(
            named(families),
            frozenset(
                c
                for f in families
                for p in f["pages"]
                if p.split(" p.")[0] == source
                for c in f["codes"]
            ),
            source,
            named(f for f in split["families"] if f["role"] != "test"),
        )

    def reach(self, numbers: Sequence[str]) -> list[bool]:
        """Which of a commentary's sections, in reading order, hold text of a test section. The build
        behind the split missed a heading longer than a line and kept its text under the section
        before it. So a test section reaches to the next one the split names for another family, or to
        the next chapter."""

        out, chapter = [], None
        for number in numbers:
            whole = number.split(".")[0]
            if number in self.sections:
                chapter = whole
            elif whole != chapter or number in self.others:
                chapter = None
            out.append(chapter is not None)
        return out


def _body(number: int, page: str) -> str:
    """A page without its printed number, footnote marks and links; empty for a table of contents."""

    page = "\n".join(norm(line) for line in page.split("\n")).strip()
    if page.startswith("Inhaltsverzeichnis") or len(_LEADERS.findall(page)) > 1:
        return ""
    blocks = [b for b in re.split(r"\n{2,}", page) if b]
    lines = blocks[-1].split("\n") if blocks else []
    footer = _FOOTER.fullmatch(lines[-1]) if lines else None
    if footer and int(footer[1]) == number:
        blocks[-1:] = ["\n".join(lines[:-1])] if lines[1:] else []
    while blocks and _FOOTNOTE.fullmatch(blocks[-1].replace("\n", " ")):
        blocks.pop()
    for k in range(1, len(blocks)):
        # A title of a position whose number is read after it: the number goes first.
        title = blocks[k - 1]
        if (
            _NUMBER_ALONE.fullmatch(blocks[k])
            and _POSITION_TITLE.match(title)
            and not _ENDS.search(title)
            and not (k > 1 and _NUMBER_ALONE.fullmatch(blocks[k - 2]))
        ):
            blocks[k - 1 : k + 1] = [blocks[k], title]
    return "\n\n".join(blocks)


def _sections(text: str, chapters: Iterable[tuple[str, str]] = ()) -> list[tuple[str, int, int]]:
    """The numbered sections of a commentary: number, start and end. A heading begins a line after a
    blank line, another heading or the end of a sentence, and its number goes on with the count, with
    room for one or two that were missed. So "2 Positionen" inside a sentence is none. The item of a list
    can look like a chapter; where the contents page names ``chapters``, a chapter has its title there."""

    out = [(FRONT, 0, 0)]
    chapter, last = 0, (0, 0)  # the last heading without and with a part number
    behind = 0  # the end of the last heading's own line
    for found in _HEADING.finditer(text):
        whole, _, part = found[1].partition(".")
        title = text[found.end() :].split("\n", 1)[0]
        if chapters and not part and (whole, _title(title)) not in chapters:
            continue
        before = text[: found.start()]
        now = (int(whole), int(part or 0))
        apart = not before or before.endswith("\n\n") or _ENDS.search(before[-200:])
        if part:
            goes_on = 0 < now[1] - (last[1] if now[0] == last[0] else 0) <= 3 and now[0] >= last[0]
        else:
            goes_on = 0 < now[0] - max(chapter, last[0]) <= 2
        if not goes_on or not (apart or behind == found.start() - 1):
            continue
        if part:
            last = now
        else:
            chapter = now[0]
        out.append((found[1], found.start(), 0))
        behind = text.find("\n", found.end())
    ends = [start for _, start, _ in out[1:]] + [len(text)]
    return [(number, start, end) for (number, start, _), end in zip(out, ends, strict=True)]


def _read(pages: Sequence[str]) -> tuple[str, list[int], list[tuple[str, int, int]]]:
    """A commentary as one text, where each page begins in it, and its sections."""

    text, starts = "", []
    for number, page in enumerate(pages, 1):
        starts.append(len(text))
        # One line break after a page: its last sentence may go on, with a number at the top of the next.
        body = _body(number, page)
        text += body + "\n" if body else f"{_BREAK}\n\n"
    return text, starts, _sections(text, _chapters(pages))


def _contents(pages: Sequence[str]) -> set[str]:
    """The numbers of the headings the contents page names; empty where a commentary has none."""

    return {n for page in pages if not _body(0, page) for n in _CONTENTS.findall(page)}


def _title(line: str) -> str:
    """The first characters of a title, without the dots and the page number of a contents page: enough to
    know it again, however the line is broken."""

    return re.sub(r"[ .]*\.{3}.*$|\s+\d{1,2}$", "", norm(line))[:20].rstrip()


def _chapters(pages: Sequence[str]) -> frozenset[tuple[str, str]]:
    """The number and the title of every chapter on the contents page."""

    contents = (page for page in pages if not _body(0, page))
    lines = "\n\n".join("\n".join(map(norm, page.split("\n"))) for page in contents)
    return frozenset((number, _title(title)) for number, title in _CHAPTER.findall(lines))


def unlike(pages: Sequence[str], numbers: Sequence[str]) -> tuple[list[str], list[str]]:
    """The headings of a commentary that were not seen, by its contents page and by the count of
    ``numbers``, and those its contents page does not name."""

    contents = _contents(pages)
    missing, chapter, part = contents.difference(numbers), 0, 0
    for number in numbers[1:]:
        whole, _, own = number.partition(".")
        part = part if int(whole) == chapter else 0
        missing |= {str(n) for n in range(chapter + 1, int(whole))}
        missing |= {f"{whole}.{n}" for n in range(part + 1, int(own or 0))}
        chapter, part = int(whole), int(own or 0)
    return sorted(missing), sorted(set(numbers[1:]) - contents) if contents else []


def sentences(pages: Sequence[str], test: Withheld = Withheld()) -> tuple[list[Sentence], int]:
    """The sentences of a commentary in reading order, without a section of a test family, and how many
    more were left out because they name a position of a test family of this edition. Where a commentary
    holds a numbered test section, nothing is cut unless the headings are those of its contents page: else
    it is not certain where that section ends."""

    text, starts, parts = _read(pages)
    found = [number for number, _, _ in parts]
    if missing := test.sections.difference(found):
        raise ds.RoleRefused(
            f"{test.source}: no heading for the test sections {sorted(missing)} among {found}"
        )
    if test.sections - {FRONT} and (contents := _contents(pages)) != set(found[1:]):
        raise ds.RoleRefused(
            f"{test.source}: the headings {found[1:]} are not those of its contents page {sorted(contents)}"
        )
    out, left, chapters = [], 0, _chapters(pages)
    for (section, start, end), held in zip(parts, test.reach(found), strict=True):
        for piece in () if held else re.finditer(rf"[^{_BREAK}]+", text[start:end]):
            at = start + piece.start()
            for a, b in ce.split_sentences(piece[0].replace("\n", " ")):
                page = bisect_right(starts, at + a)
                whole = norm(text[at + a : at + b])
                sentence = Sentence(page, section, whole, joined(whole, chapters))
                if not test.codes.isdisjoint(codes_of(sentence.text)):
                    left += 1
                    continue
                out.append(sentence)
    return out, left


def sheet_rows(pages: Iterable[str]) -> dict[str, list[str]]:
    """The positions an amendment document prints as a sheet, each with the numbers behind its code."""

    out: dict[str, list[str]] = {}
    for page in map(norm, pages):
        for found in _SHEET.finditer(page) if "Limitationen" in page else ():
            if found[3] or "TP" in found[1].split():
                values = takewhile(_VALUE.fullmatch, page[found.end() :].split())
                out.setdefault(found[2], list(values))
    return out


_KINDS = {
    "TP": "tp_change",
    "Bezeichnung": "text_bezeichnung",
    "Limitationen": "text_limitationen",
} | dict.fromkeys(
    (
        "Analysentechnik",
        "Probenmaterial",
        "Resultat",
        "Anwendungen pro Primärprobe",
        "Bemerkungen",
        "Kumulierbarkeit",
    ),
    "text_other",
)


def read_list(path: Path) -> dict[str, dict]:
    """A full list by language sheet. A language it does not print is an empty sheet, in which no change
    can be seen: the list of 1 January 2021 is German alone."""

    book = load_workbook(path, read_only=True)
    printed = [GERMAN, *(s for s in lists.SHEETS if s != GERMAN and s in book.sheetnames)]
    book.close()
    empty = {s: {"header": [], "rows": {}} for s in lists.SHEETS}
    return empty | lists.read_workbook(path, printed)


def changes(old: Mapping, new: Mapping, code: str) -> tuple[list[list], dict[str, list[str]]]:
    """What changed for ``code`` between two full lists (:func:`read_list`): the labels, and per text
    label the language sheets that changed. A code a list prints twice has no label. The three sheets
    have the same columns in the same order, so the German head names them all."""

    rows = [book[GERMAN]["rows"].get(code, []) for book in (old, new)]
    if max(map(len, rows)) > 1 or not any(rows):
        return [], {}
    points = [
        _points(book[GERMAN]["header"], row) for book, row in zip((old, new), rows, strict=True)
    ]
    if not all(rows):
        return [
            ["new_position", None, points[1]] if rows[1] else ["removed_position", None, None]
        ], {}
    labels = [["tp_change", *points]] if points[0] != points[1] else []
    languages: dict[str, list[str]] = defaultdict(list)
    for sheet, columns in lists.compare(old, new, code).items():
        german = dict(zip(new[sheet]["header"], new[GERMAN]["header"], strict=False))
        for kind in {_KINDS.get(german[c], "other_columns") for c in columns if c in german} - {
            "tp_change"
        }:
            languages[kind].append(sheet)
    labels += [[kind, None, None] for kind in sorted(languages)]
    return labels, dict(languages)


def _points(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str | None:
    cell = rows[0][header.index("TP")] if rows else ""
    number = ce._decimal(cell) if _VALUE.fullmatch(cell) else None
    return format(number.normalize(), "f") if number is not None else None


def reason(sentence: str, edition: str) -> tuple[tuple[int, int] | None, bool]:
    """The reason's span with the check of the edition, and whether one was set aside. The date the
    statement names last before the reason decides, without one the first behind it. A date before the
    edition means an earlier decision, unless the statement goes on in the present ("wird angepasst")."""

    found = _reason(sentence)
    if found is None:
        return None, False
    span, cue = found
    dates = [(m, _iso(m)) for m in _DATE.finditer(sentence)]
    before = [d for d in dates if d[0].end() <= cue]
    named = before[-1:] or [d for d in dates if d[0].start() >= span[1]][:1]
    if not named or not _earlier(named[0][1], edition):
        return span, False
    if before and _NOW.search(sentence, before[-1][0].end(), cue):
        return span, False
    return None, True


def _earlier(date: str, edition: str) -> bool:
    return date < edition[: len(date)]


def _reason(sentence: str) -> tuple[tuple[int, int], int] | None:
    """Rule R, or a reason without a causal word: its span and where its cue stands."""

    if span := rules.reason_span(sentence):
        return span, ds._REASON_CUE.search(sentence).start()
    if cue := _FAILED.search(sentence):
        return (rules._unit_of(sentence, cue.start())[0], cue.end()), cue.start()
    if cue := _WRONG.search(sentence):
        start, end = rules._unit_of(sentence, cue.start())
        behind = [m.end() for m in _AFTER_TITLE.finditer(sentence, start, cue.start())]
        titled = _HEADING.match(sentence) and behind
        return (behind[0] if titled else start, end), cue.start()
    return None


def _iso(found: re.Match[str]) -> str:
    """A written date as far as it goes: 2023, 2023-07 or 2023-07-01."""

    day, month, other_day, name, year = found.groups()
    if name:
        day, month = other_day, _MONTHS.index(name) + 1
    parts = [year, *(f"{int(p):02d}" for p in (month, day) if p)]
    return "-".join(parts)


def records(
    source: str,
    pair: tuple[str, str],
    whole: Sequence[Sentence],
    books: Mapping,
    sheets: Mapping,
) -> tuple[list[dict], Counter]:
    """One record per sentence and position it names, in the shape of ``records.json``, and the labels
    left out, counted. An amendment document is German, so a text that changed in another language alone
    needs none; without one it cannot be told between two editions of one pair whose it is. ``grund`` is the span of
    the reason; ``grund_frueher`` says that :func:`reason` set one aside, which the author's mark confirms
    or takes back."""

    out, left_out = [], Counter()
    own = [sheets.get(e, {}) for e in AMENDMENTS.get(source, (source,))]
    shared = [sheets.get(e, {}) for e in SHARED.get(source, ())]
    one_pair = source in SHARED or any(source in others for others in SHARED.values())
    for number, sentence in enumerate(whole, 1):
        codes = codes_of(sentence.text)
        why, earlier = reason(sentence.text, source[:10])
        for code in codes:
            found, languages = changes(*(books[e] for e in pair), code)
            printed = [doc[code] for doc in own if code in doc]
            labels = []
            for label in found:
                if label[0] != "removed_position":
                    foreign = GERMAN not in languages.get(label[0], (GERMAN,))
                    if not (printed or foreign):
                        left_out["ohne_aenderungsblatt"] += 1
                        continue
                    if (
                        source == "2022-07-01"
                        and label[0] == "tp_change"
                        and _same(printed[0], label[1])
                    ):
                        left_out["tarif_vom_1_august_2022"] += 1
                        continue
                    if any(code in doc for doc in shared) or (one_pair and not printed):
                        label = [*label, "nicht trennbar"]
                labels.append(label)
            kinds = {label[0] for label in labels}
            out.append(
                {
                    "source": source,
                    "pair": "->".join(pair),
                    "page": sentence.page,
                    "section": sentence.section,
                    "code": code,
                    "codes_in_sentence": len(codes),
                    "labels": labels,
                    "own_sheet": bool(printed),
                    "sprachen": {k: v for k, v in languages.items() if k in kinds},
                    "sentence_id": f"{source}/p{sentence.page}/s{number}",
                    "sentence": sentence.text,
                    "sentence_chars": len(sentence.text),
                    "verbunden": sentence.joined,
                    "grund": why,
                    "grund_frueher": earlier,
                }
            )
    return out, left_out


def _same(values: Sequence[str], old: str | None) -> bool:
    return len(values) == 1 and old is not None and ce._decimal(values[0]) == ce._decimal(old)


def against_v2(rows: Sequence[Mapping], built: Sequence[Mapping]) -> dict:
    """The records beside the author's judgements of the training and development rows
    (``extractor_v2_rows.json``): counts and the numbers of the rows that differ, never a sentence. A row
    belongs to the record with the same sentence and position. If the sentence is cut in another way now,
    it belongs to the only other record of the position on that page; to the one in the same place, where
    there are as many records as rows; or to the last one of the page before, whose sentence runs on.
    Rows that are one sentence now are judged together. ``satz_verbunden`` names the rows whose sentence
    still holds a footer or a heading inside (:func:`joined`)."""

    same = {(_sha(r["sentence"]), r["code"]): r for r in built}
    known = {(row["satz_sha256"], row["position"]) for row in rows}
    other, changed = defaultdict(list), defaultdict(list)
    for key, r in same.items():
        if key not in known:
            other[r["source"], r["page"], r["code"]].append(r)
    for row in rows:
        if (row["satz_sha256"], row["position"]) not in same:
            source, page, _ = row["satz_id"].split("/")
            changed[source, int(page[1:]), row["position"]].append(row["zeile"])
    out: dict = {key: [] for key in ("satz_anders_geschnitten", "satz_nicht_gefunden", "satz_verbunden")}
    out |= {key: [] for key in ("verworfener_satz_noch_da", "aenderung_anders", "grund_fehlt")}
    out |= {key: [] for key in ("grund_zu_viel", "grund_zurueckgestellt")}
    now: dict[int, dict] = {}
    for (source, page, code), numbers in changed.items():
        near = other[source, page, code] or other[source, page - 1, code][-1:]
        near = near * len(numbers) if len(near) == 1 else near
        if len(near) == len(numbers):
            now |= zip(numbers, near, strict=True)
        out["satz_anders_geschnitten" if len(near) == len(numbers) else "satz_nicht_gefunden"] += (
            numbers
        )
    judged = defaultdict(list)
    for row in rows:
        new = same.get((row["satz_sha256"], row["position"]))
        if new and row["v2"] is None:
            out["verworfener_satz_noch_da"].append(row["zeile"])
        new = new or now.get(row["zeile"])
        if new and new["verbunden"]:
            out["satz_verbunden"].append(row["zeile"])
        if new and row["v2"]:
            judged[_sha(new["sentence"]), new["code"]].append(row)
    for key, group in judged.items():
        new, his = same[key], [row["v2"] for row in group]
        numbers = [row["zeile"] for row in group]
        if {ds.art_of(label[0]) for label in new["labels"]} != {
            a for h in his for a in h["art"] or ()
        }:
            out["aenderung_anders"] += numbers
        if not any(h["geaendert"] for h in his):
            continue
        if any(h["begruendung"] for h in his) != bool(new["grund"]):
            out["grund_zu_viel" if new["grund"] else "grund_fehlt"] += numbers
        if new["grund_frueher"]:
            out["grund_zurueckgestellt"] += numbers
    out = {key: sorted(numbers) for key, numbers in out.items()}
    return {"zeilen": len(rows)} | out


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def pages_of(path: Path) -> list[str]:
    """The text of a PDF page by page, read as the vendored scripts read it."""

    done = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", str(path), "-"], capture_output=True, check=True
    )
    pages = done.stdout.decode("utf-8").split("\f")
    return pages[:-1] if not pages[-1].strip() else pages


def build(
    plan: Mapping, raw: Sequence[Path], split: Mapping, rows: Sequence[Mapping], out: Path
) -> dict:
    """Read the plan's documents, write ``records.json`` and ``report.json`` to ``out`` and return the
    report. Refuses what :func:`build_records.build` refuses: a document of 2027, an output folder in a
    git work tree and an input whose bytes are not its pin."""

    entries = br._entries(plan)
    out = br._refuse_work_tree(Path(out))
    if out.exists() and any(out.iterdir()):
        raise br.OutputInsideRepository(f"{out} is not empty")
    paths = {
        (e["edition"], e["name"]): p
        for e, p in zip(entries, br._resolve(entries, raw), strict=True)
    }
    order = [e["edition"] for e in plan["full_lists"]]
    books = {
        e["edition"]: read_list(paths[e["edition"], e["name"]]) for e in plan["full_lists"]
    }
    sheets: dict[str, dict] = {}
    for e in plan["amendments"]:
        printed = sheet_rows(pages_of(paths[e["edition"], e["name"]]))
        sheets[e["edition"]] = printed | sheets.get(e["edition"], {})
    built: list[dict] = []
    left_out: Counter = Counter()
    unseen: dict[str, list[str]] = {}
    missed, surplus, held_back = [], [], []
    for e in plan["commentaries"]:
        source, to = e["edition"], e["pair_to"]
        pair = (order[order.index(to) - 1], to)
        pages, test = pages_of(paths[source, e["name"]]), Withheld.of(source, split)
        whole, held = sentences(pages, test)
        numbers = [number for number, _, _ in _read(pages)[2]]
        for names, unseen_or_new in zip((missed, surplus), unlike(pages, numbers), strict=True):
            names += [f"{source} {n}" for n in unseen_or_new]
        held_back += [
            f"{source} {n}" for n, h in zip(numbers, test.reach(numbers), strict=True) if h
        ]
        made, left = records(source, pair, whole, books, sheets)
        built += made
        if absent := [s for s in lists.SHEETS if not all(books[b][s]["header"] for b in pair)]:
            unseen["->".join(pair)] = absent
        left_out += left + Counter(satz_einer_testfamilie=held)
    named = {(r["source"], r["section"]) for r in built}
    known = [
        s.split("|", 1) for f in split["families"] if f["role"] != "test" for s in f["sections"]
    ]
    foreign = [
        r for r in built if r["sprachen"] and not any(GERMAN in s for s in r["sprachen"].values())
    ]
    beside = {
        r["sentence_id"]
        for r in built
        if r["grund"]
        and any(_earlier(_iso(m), r["source"]) for m in _DATE.finditer(r["sentence"]))
    }
    report = {
        "format": "tarifhub-z3-records/1",
        "saetze": len({r["sentence_id"] for r in built}),
        "eintraege": len(built),
        "mit_aenderung": sum(bool(r["labels"]) for r in built),
        "text_nur_in_anderer_sprache": len(foreign),
        "sprachen_nicht_verglichen": unseen,
        "grund_eines_frueheren_entscheids": len(
            {r["sentence_id"] for r in built if r["grund_frueher"]}
        ),
        "grund_neben_frueherem_datum": len(beside),
        "ausgelassen": dict(sorted(left_out.items())),
        "zurueckgehaltene_abschnitte": held_back,
        "ueberschriften_nicht_gefunden": missed,
        "ueberschriften_nicht_im_inhaltsverzeichnis": surplus,
        "verbundene_saetze": sorted({r["sentence_id"] for r in built if r["verbunden"]}),
        "abschnitte_des_splits_ohne_eintrag": sorted(
            {f"{e} {title.split()[0]}" for e, title in known} - {f"{e} {n}" for e, n in named}
        ),
        "gegen_v2": against_v2(rows, built),
    }
    out.mkdir(parents=True, exist_ok=True)
    for name, data in (("records.json", built), ("report.json", report)):
        (out / name).write_text(
            json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    return report


def main(argv: Sequence[str] | None = None) -> int:
    """CLI: ``build`` writes the records outside the repository and prints the report."""

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    make = parser.add_subparsers(dest="command", required=True).add_parser("build")
    make.add_argument("--raw", type=Path, action="append", required=True)
    make.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    rows = json.loads(ROWS_FILE.read_text(encoding="utf-8"))["zeilen"]
    report = build(br.load_plan(), args.raw, ds.load_split(), rows, args.out)
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
