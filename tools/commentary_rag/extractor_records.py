"""The records for the next data version of the Z3 change extractor, with the causes of wrong labels
corrected (issue #257).

V1 and V2 keep their build: the vendored scripts of ``probe_records/``, the frozen split, the marks and
every file ``extractor_v2_freeze.json`` pins stay as they are. This module reads the same 53 pinned
documents and corrects the four causes, and it filters by role first:

* **Sentences** (:func:`sentences`). A commentary is read as one text. The printed page number and the
  footnote marks and links at the foot of a page are taken out, so a sentence that runs over a page break
  is whole. A numbered heading ends the sentence before it, also when only its number stands on the line.
* **Languages** (:func:`changes`). Two full lists are compared in the sheets Deutsch, Français and
  Italiano. A record says in which of them the text changed (``sprachen``).
* **Amendment sheets** (:func:`sheet_rows`). Column heads may stand between "Pos. Nr." and the code.
* **Reasons** (:func:`reason`). A reason beside a date before the edition explains an earlier decision
  and is no reason of this change.
* **Roles** (:class:`Withheld`). A section of a test family is dropped before a sentence is cut from it.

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
    + r")\b)(?=[A-ZÄÖÜ«„\"]|\d{4}\.\d\d))",
    re.M,
)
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
FRONT = "0"  # the text before the first heading


def norm(text: str) -> str:
    """Text as every record holds it: NFC, one space between words."""

    return " ".join(unicodedata.normalize("NFC", text).split())


@dataclass(frozen=True)
class Sentence:
    """One sentence of a commentary, with the page and the section it begins in."""

    page: int
    section: str
    text: str


@dataclass(frozen=True)
class Withheld:
    """What the frozen split gives to a test family in one commentary: the numbers of its sections, and
    its positions, the second line of defence. No other family names one of them in the same edition."""

    sections: frozenset[str] = frozenset()
    codes: frozenset[str] = frozenset()
    source: str = ""

    @classmethod
    def of(cls, source: str, split: Mapping) -> Withheld:
        """The test families' share of the commentary ``source``."""

        families = [f for f in split["families"] if f["role"] == "test"]
        sections = [s.split("|", 1) for f in families for s in f["sections"]]
        return cls(
            frozenset(title.split()[0] for edition, title in sections if edition == source),
            frozenset(
                c
                for f in families
                for p in f["pages"]
                if p.split(" p.")[0] == source
                for c in f["codes"]
            ),
            source,
        )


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
    return "\n\n".join(blocks)


def _sections(text: str) -> list[tuple[str, int, int]]:
    """The numbered sections of a commentary: number, start and end. A heading begins a line after a
    blank line, another heading or the end of a sentence, and its number goes on with the count, with
    room for one or two that were missed. So "2 Positionen" inside a sentence is none."""

    out = [(FRONT, 0, 0)]
    chapter, last = 0, (0, 0)  # the last heading without and with a part number
    behind = 0  # the end of the last heading's own line
    for found in _HEADING.finditer(text):
        whole, _, part = found[1].partition(".")
        before = text[: found.start()]
        apart = not before or before.endswith("\n\n") or _ENDS.search(before[-200:])
        now = (int(whole), int(part or 0))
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


def sentences(pages: Sequence[str], test: Withheld = Withheld()) -> tuple[list[Sentence], int]:
    """The sentences of a commentary in reading order, without a section of a test family, and how many
    more were left out because they name a position of a test family of this edition."""

    text, starts = "", []
    for number, page in enumerate(pages, 1):
        starts.append(len(text))
        # One line break after a page: its last sentence may go on, with a number at the top of the next.
        text += _body(number, page) + "\n"
    parts = _sections(text)
    found = [number for number, _, _ in parts]
    if missing := test.sections.difference(found):
        raise ds.RoleRefused(
            f"{test.source}: no heading for the test sections {sorted(missing)} among {found}"
        )
    out, left = [], 0
    for section, start, end in parts:
        if section in test.sections:
            continue
        for a, b in ce.split_sentences(text[start:end].replace("\n", " ")):
            page = bisect_right(starts, start + a)
            sentence = Sentence(page, section, norm(text[start + a : start + b]))
            if any(code in test.codes for code, _, _ in ce.mentions(sentence.text)):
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


def changes(old: Mapping, new: Mapping, code: str) -> tuple[list[list], dict[str, list[str]]]:
    """What changed for ``code`` between two full lists (:func:`extractor_sheet_check.read_workbook`):
    the labels, and per text label the language sheets that changed. A code a list prints twice has no
    label. The three sheets have the same columns in the same order, so the German head names them all."""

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
    """Rule R with the check of the edition: the reason's span, and whether one was set aside. The date
    the statement names last before the reason decides, without one the first behind it. A date before the
    edition means an earlier decision, unless the statement goes on in the present ("wird angepasst")."""

    span = rules.reason_span(sentence)
    if span is None:
        return None, False
    cue = ds._REASON_CUE.search(sentence).start()
    dates = [(m, _iso(m)) for m in _DATE.finditer(sentence)]
    before = [d for d in dates if d[0].end() <= cue]
    named = before[-1:] or [d for d in dates if d[0].start() >= span[1]][:1]
    if not named or named[0][1] >= edition[: len(named[0][1])]:
        return span, False
    if before and _NOW.search(sentence, before[-1][0].end(), cue):
        return span, False
    return None, True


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
    left out, counted. ``grund`` is the span of the reason; ``grund_frueher`` says that :func:`reason`
    set one aside, which the author's mark confirms or takes back."""

    out, left_out = [], Counter()
    own = [sheets.get(e, {}) for e in AMENDMENTS.get(source, (source,))]
    shared = [sheets.get(e, {}) for e in SHARED.get(source, ())]
    for number, sentence in enumerate(whole, 1):
        codes = sorted({code for code, _, _ in ce.mentions(sentence.text)})
        why, earlier = reason(sentence.text, source[:10])
        for code in codes:
            found, languages = changes(*(books[e] for e in pair), code)
            printed = [doc[code] for doc in own if code in doc]
            labels = []
            for label in found:
                if label[0] != "removed_position":
                    if not printed:
                        left_out["ohne_aenderungsblatt"] += 1
                        continue
                    if (
                        source == "2022-07-01"
                        and label[0] == "tp_change"
                        and _same(printed[0], label[1])
                    ):
                        left_out["tarif_vom_1_august_2022"] += 1
                        continue
                    if any(code in doc for doc in shared):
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
    belongs to the record with the same sentence and position; if the sentence is cut in another way now,
    to the only other record of the position on that page."""

    same = {(_sha(r["sentence"]), r["code"]): r for r in built}
    known = {(row["satz_sha256"], row["position"]) for row in rows}
    other = defaultdict(list)
    for key, r in same.items():
        if key not in known:
            other[r["source"], r["page"], r["code"]].append(r)
    out: dict = {key: [] for key in ("satz_anders_geschnitten", "satz_nicht_gefunden")}
    out |= {key: [] for key in ("verworfener_satz_noch_da", "aenderung_anders", "grund_fehlt")}
    out |= {key: [] for key in ("grund_zu_viel", "grund_zurueckgestellt")}
    for row in rows:
        source, page, _ = row["satz_id"].split("/")
        new = same.get((row["satz_sha256"], row["position"]))
        his = row["v2"]
        if new and his is None:
            out["verworfener_satz_noch_da"].append(row["zeile"])
        if new is None:
            near = other[source, int(page[1:]), row["position"]]
            new = near[0] if len(near) == 1 else None
            out["satz_anders_geschnitten" if new else "satz_nicht_gefunden"].append(row["zeile"])
        if new is None or his is None:
            continue
        if {ds.art_of(label[0]) for label in new["labels"]} != set(his["art"] or ()):
            out["aenderung_anders"].append(row["zeile"])
        if his["geaendert"] and bool(his["begruendung"]) != bool(new["grund"]):
            out["grund_zu_viel" if new["grund"] else "grund_fehlt"].append(row["zeile"])
        if his["geaendert"] and new["grund_frueher"]:
            out["grund_zurueckgestellt"].append(row["zeile"])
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
        e["edition"]: lists.read_workbook(paths[e["edition"], e["name"]])
        for e in plan["full_lists"]
    }
    sheets: dict[str, dict] = {}
    for e in plan["amendments"]:
        printed = sheet_rows(pages_of(paths[e["edition"], e["name"]]))
        sheets[e["edition"]] = printed | sheets.get(e["edition"], {})
    built: list[dict] = []
    left_out: Counter = Counter()
    for e in plan["commentaries"]:
        source, to = e["edition"], e["pair_to"]
        pair = (order[order.index(to) - 1], to)
        whole, held = sentences(pages_of(paths[source, e["name"]]), Withheld.of(source, split))
        made, left = records(source, pair, whole, books, sheets)
        built += made
        left_out += left + Counter(satz_einer_testfamilie=held)
    named = {(r["source"], r["section"]) for r in built}
    known = [
        s.split("|", 1) for f in split["families"] if f["role"] != "test" for s in f["sections"]
    ]
    foreign = [
        r for r in built if r["sprachen"] and not any(GERMAN in s for s in r["sprachen"].values())
    ]
    report = {
        "format": "tarifhub-z3-records/1",
        "saetze": len({r["sentence_id"] for r in built}),
        "eintraege": len(built),
        "mit_aenderung": sum(bool(r["labels"]) for r in built),
        "text_nur_in_anderer_sprache": len(foreign),
        "grund_eines_frueheren_entscheids": len(
            {r["sentence_id"] for r in built if r["grund_frueher"]}
        ),
        "ausgelassen": dict(sorted(left_out.items())),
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
