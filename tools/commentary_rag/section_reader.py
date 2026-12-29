"""Read the BAG commentary section by section and link each change to the sentences that
state and justify it (the Change Analyst's edition import, ADR-035, accepted).

The deterministic brief (change_brief.py, ADR-029) finds a commentary sentence only when the
sentence names a position by number or designation. A reason often stands elsewhere: in the next
sentence, in a list after "Die Gründe ... sind folgende:", or in a section that describes a change
without naming the positions it touches ("In einigen Positionen fehlte ... die Ziffer 8"). Here a
language model reads one whole section at a time, and code does everything else:

* **Sections** are the commentary parser's passages (corpus.py, unchanged), grouped by section
  number and split into numbered sentences (S1, S2, ...) with their page. A footnote moves to the
  section whose text carries its marker. Its text is set smaller than the body text, so the PDF's
  word boxes show where it starts. In July 2026, footnote 1 lists 132 positions under section 2.3,
  although the page's text places it in section 2.4.
* **Change groups** collect the positions with the same official change: the same workbook column
  with the same words removed and inserted, read from the edition comparison. One reading then
  serves all of them. A tax-point change, an added and a removed position are each their own group.
* **Reading**: code picks, per section, the groups the model is asked about: those whose positions
  the section names by number, those a distinctive word of whose edit stands in it, and every
  group no section names or contains (so no change goes unread); a short list keeps a small model
  on the changes a section can concern. The model receives that list and the section and answers
  with sentence numbers only, one entry per set of sentences for any number of groups: the
  sentences that state the change and the sentences that give its reason. It never writes a quote.
  The quote, its page and its document come from the numbered sentence in code, so every quote is
  verbatim by construction.
* **Grounding** checks every link the model proposes before it counts: a text change counts
  only if a linked sentence carries a distinctive word of the edit (``811.11`` for the MedBG
  correction, ``01.02.2026`` for the new reference document), or names one of its positions when
  the edit has no such word; a tax-point, field, added or removed change only if the section names
  the position by number. A sentence that names positions by number, none of them the group's, is
  dropped too. A link that fails is dropped and named in the change's detail. A
  position number in a footnote list is no reason by itself: July 2026's footnote 1 lists positions
  whose MedBG reference also changed, and the model linked that edit to section 2.3 on 2 December.
* **Linking** turns the readings into one reason status per change: ``documented`` (a sentence
  gives the reason), ``not_found`` (every section was read and none does), ``conflicting`` (a
  linked sentence names the position with tax points other than the official ones) and ``error``
  (a section could not be read, so "not found" cannot be claimed).

A reading is keyed by the section's text, the groups offered, the model and the prompt version, so
an unchanged commentary is never sent to the model twice (edition_import.py keeps the readings).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import statistics
import subprocess
import time
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace

import httpx

import change_evidence as ev
import corpus

PROMPT_VERSION = "section-reader-4"  # unchanged: the readings of 2 December stay valid
STATUSES = ("documented", "described", "not_found", "conflicting", "error")
_CODE = ev.CODE
_PAIR = re.compile(
    r"\bvon (\d+(?:[.,]\d+)?) (?:TP |Taxpunkten? )?auf (\d+(?:[.,]\d+)?) (?:TP|Taxpunkte)\b"
)
_NS = "{http://www.w3.org/1999/xhtml}"
_FOOTER = re.compile(r"^Seite \d+ von \d+$")
_HEADING = re.compile(r"^([1-9](?:\.[1-9][0-9]?)?)\.?$")
_LISTED = 8  # a group lists at most this many of its positions to the model


# --------------------------------------------------------------------------- #
# Sections and footnotes
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Sentence:
    """One numbered sentence of a section (S1, S2, ...) or one of its footnotes (F1, ...)."""

    sid: str
    page: int
    text: str


@dataclass(frozen=True)
class Section:
    """One commentary section as the model reads it: its sentences in order, footnotes last."""

    edition: str
    document_sha256: str
    source_url: str | None
    number: str
    title: str
    sentences: tuple[Sentence, ...]

    @property
    def key(self) -> str:
        """The section's name in readings and links: edition and section number."""
        return f"{self.edition}/s{self.number}"

    def text_sha256(self) -> str:
        """A hash of what the model reads: every sentence with its number and page."""
        body = "\n".join(f"{s.sid}|{s.page}|{s.text}" for s in self.sentences)
        return hashlib.sha256(
            f"{self.number}|{self.title}\n{body}".encode()
        ).hexdigest()

    def sentence(self, sid: str) -> Sentence | None:
        """The sentence numbered ``sid``, or None."""
        return next((s for s in self.sentences if s.sid == sid), None)

    def names(self, bag_code: str) -> bool:
        """Whether a sentence (or footnote) of the section names the position by number."""
        return any(bag_code in _CODE.findall(s.text) for s in self.sentences)

    def names_designation(self, designation: str | None) -> bool:
        """Whether a sentence of the section names a designation word for word (the rule of the
        deterministic brief: at least six characters, standing on its own)."""
        pattern = ev.designation(designation)
        return pattern is not None and any(
            pattern.search(corpus.normalize(s.text)) for s in self.sentences
        )

    def owners(self) -> set[str]:
        """The positions the section's heading names by number: the section is theirs."""
        return set(_CODE.findall(self.title))

    def before(self, sid: str) -> Sentence | None:
        """The sentence just before the one numbered sid (its immediate context), or None."""
        for prev, sentence in zip(
            (None, *self.sentences), self.sentences, strict=False
        ):
            if sentence.sid == sid:
                return prev
        return None


@dataclass(frozen=True)
class Footnote:
    """A footnote of the PDF and the section whose text carries its marker (None: not found)."""

    number: int
    page: int
    text: str
    section: str | None


Word = tuple[str, float, float, float, float]  # text, xMin, yMin, xMax, yMax


def _pages_of_words(data: bytes, pdftotext: str) -> list[list[Word]]:
    """The words of each page of the PDF bytes ``data`` (pdftotext reads them on its standard
    input: the bytes parsed are the bytes the caller checked, never a file opened again)."""
    executable = shutil.which(pdftotext)
    if executable is None:
        raise FileNotFoundError(f"{pdftotext} not found")
    out = subprocess.run(
        [executable, "-bbox", "-enc", "UTF-8", "-", "-"],
        input=data,
        capture_output=True,
        check=True,
        timeout=120,
    ).stdout
    root = ET.fromstring(out)
    pages = []
    for page in root.iter(_NS + "page"):
        pages.append(
            [
                (
                    (w.text or "").strip(),
                    float(w.get("xMin")),
                    float(w.get("yMin")),
                    float(w.get("xMax")),
                    float(w.get("yMax")),
                )
                for w in page.iter(_NS + "word")
            ]
        )
    return pages


def _lines(words: list[Word]) -> list[list[Word]]:
    """Words grouped into lines (tops within 4 points), each line left to right."""
    lines: list[list[Word]] = []
    for word in sorted(words, key=lambda w: (w[2], w[1])):
        if lines and abs(lines[-1][0][2] - word[2]) < 4:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w[1]) for line in lines]


def _joined(lines: list[list[Word]]) -> str:
    """Lines as pdftotext writes them: a word broken with a hyphen before a lowercase word is
    joined without it."""
    text = ""
    for line in lines:
        part = " ".join(w[0] for w in line)
        if text.endswith("-") and part[:1].islower():
            text = text[:-1] + part
        else:
            text = f"{text} {part}" if text else part
    return corpus.normalize(text)


@dataclass(frozen=True)
class Marker:
    """A footnote's number where the text calls it, with the words around it on its line."""

    number: int
    page: int
    before: str
    after: str


@dataclass(frozen=True)
class Heading:
    """A numbered heading as printed: every line set in its size, the markers' digits left out. A
    heading that runs over two lines ("2.2 Positionen ... 1288.00," / "1653.00, ... 1745.00: ...")
    names positions in each (F08 of the review of 352d7ce)."""

    page: int
    number: str
    text: str  # the lines joined as pdftotext joins them, from the number on


@dataclass(frozen=True)
class _Layout:
    """What the word boxes of a commentary PDF show beside its text."""

    headings: list[tuple[int, float, str]]  # (page, top, section number)
    markers: list[tuple[int, float, Marker]]  # (page, top, marker), in reading order
    notes: list[tuple[int, int, str]]  # (number, page, text)
    titles: list[Heading] = field(default_factory=list)  # every line of each numbered heading


def _layout(data: bytes, pdftotext: str) -> _Layout:
    """The numbered headings, the footnotes and their markers of a commentary PDF.

    On every page the body size is the most frequent word height. A footnote starts with a small
    number at the left of a line set in footnote size (60 to 92 % of the body size) and runs to
    the next footnote or the page's foot. A marker is a small number inside the text above. A
    numbered heading is set larger than the body.
    """
    pages = _pages_of_words(data, pdftotext)
    out = _Layout([], [], [])
    for index, words in enumerate(pages, start=1):
        if not words:
            continue
        body = statistics.mode(round(w[4] - w[2], 1) for w in words)
        lines = [
            line
            for line in _lines(words)
            if not _FOOTER.match(" ".join(w[0] for w in line))
        ]
        if not lines:
            continue
        if any(w[0] == "Inhaltsverzeichnis" for w in lines[0]):
            continue
        starts = []
        for n, line in enumerate(lines):
            first = line[0]
            if (
                first[0].isdigit()
                and len(first[0]) <= 2
                and first[4] - first[2] < 0.8 * body
                and any(0.6 * body <= w[4] - w[2] <= 0.92 * body for w in line[1:])
            ):
                starts.append(n)
        foot = lines[starts[0]][0][2] - 4 if starts else float("inf")

        def printed(line: list[Word]) -> list[Word]:  # without the markers' small digits
            return [w for w in line if not (w[0].isdigit() and w[4] - w[2] < 0.8 * body)]

        for n, line in enumerate(lines):
            first = line[0]
            match = _HEADING.match(first[0])
            if match and first[2] < foot and first[4] - first[2] >= 1.05 * body:
                out.headings.append((index, first[2] - 4, match[1]))
                own = [printed(line)]
                for more in lines[n + 1 :]:  # the lines below set in the heading's size
                    words = printed(more)
                    if (
                        not words
                        or more[0][2] >= foot
                        or _HEADING.match(words[0][0])
                        or any(w[4] - w[2] < 1.05 * body for w in words)
                    ):
                        break
                    own.append(words)
                out.titles.append(Heading(index, match[1], _joined(own)))
            for k, w in enumerate(line[1:], start=1):
                if (
                    w[0].isdigit()
                    and len(w[0]) <= 2
                    and w[4] - w[2] < 0.8 * body
                    and w[2] < foot
                ):
                    before, after = (" ".join(x[0] for x in part) for part in (line[:k], line[k + 1 :]))
                    out.markers.append((index, w[2], Marker(int(w[0]), index, before, after)))
        for k, n in enumerate(starts):
            end = starts[k + 1] if k + 1 < len(starts) else len(lines)
            body_lines = [
                [w for w in line if 0.6 * body <= w[4] - w[2] <= 0.92 * body]
                for line in lines[n:end]
            ]
            text = _joined([line for line in body_lines if line])
            out.notes.append((int(lines[n][0][0]), index, text))
    return out


def footnotes(data: bytes, *, pdftotext: str = "pdftotext") -> list[Footnote]:
    """The footnotes of a commentary PDF (its bytes, as the caller checked them against the
    SHA-256 the manifest pins) with the section of each marker: the last numbered heading before
    the first marker of the footnote's number (``_layout`` says how both are found)."""
    layout = _layout(data, pdftotext)
    first: dict[int, tuple[int, float]] = {}
    for page, top, marker in layout.markers:
        first.setdefault(marker.number, (page, top))
    out = []
    for number, page, text in layout.notes:
        where = first.get(number)
        section = None
        if where is not None:
            before = [h for h in layout.headings if (h[0], h[1]) <= where]
            section = before[-1][2] if before else None
        out.append(Footnote(number, page, text, section))
    return out


def headings(data: bytes, *, pdftotext: str = "pdftotext") -> list[Heading]:
    """Every numbered heading of a commentary PDF with all of its lines, in reading order."""
    return _layout(data, pdftotext).titles


def markers(data: bytes, *, pdftotext: str = "pdftotext") -> list[Marker]:
    """Every place where the text of a page calls a footnote printed on that page, in reading
    order. A small number without such a footnote (an exponent) is no marker."""
    layout = _layout(data, pdftotext)
    printed = {(number, page) for number, page, _ in layout.notes}
    return [m for _, _, m in layout.markers if (m.number, m.page) in printed]


def _squashed(text: str) -> tuple[str, list[int]]:
    """The text without whitespace, with each kept character's index in the original."""
    kept = [(c, i) for i, c in enumerate(text) if not c.isspace()]
    return "".join(c for c, _ in kept), [i for _, i in kept]


def cut_footnote(text: str, note: Footnote) -> str | None:
    """``text`` without the footnote's text and its printed number, or None when the footnote is
    not in it (compared without whitespace)."""
    hay, where = _squashed(text)
    needle, _ = _squashed(note.text)
    at = hay.find(needle) if needle else -1
    if at < 0:
        return None
    start, end = where[at], where[at + len(needle) - 1] + 1
    before, after = text[:start].rstrip(), text[end:].lstrip()
    number = str(note.number)
    if after.split(" ", 1)[0] == number:  # pdftotext prints the number after the note
        after = after[len(number) :].lstrip()
    elif before.rsplit(" ", 1)[-1] == number:
        before = before[: -len(number)].rstrip()
    return f"{before} {after}".strip()


def _without_heading(text: str, number: str, title: str) -> str:
    """A section's first text without its heading (and a chapter heading before it): the model
    reads the heading once, above the numbered sentences."""
    for heading in (f"{number} {title}", f"{number}. {title}"):
        at = text.find(heading, 0, 400) if title else -1
        if at >= 0:
            return text[at + len(heading) :].strip()
    return text


def sections(
    passages: Sequence[corpus.Passage], notes: Sequence[Footnote]
) -> tuple[list[Section], list[str]]:
    """The sections of one commentary document, footnotes moved to their marker's section.

    ``passages`` are one document's passages in page order (corpus.py). The pieces of one section
    on one page are joined again first (the parser cuts them only for the embedder's token
    budget), so a footnote that runs over a cut is still found whole. A footnote that cannot be
    found in its page's text, or whose marker was not found, is reported and left where the parser
    put it.
    """
    problems: list[str] = []
    blocks: list[list] = []  # [section, page, text, first passage], in page order
    for p in passages:
        if p.section is None:
            continue
        if blocks and blocks[-1][0] == p.section and blocks[-1][1] == p.page:
            blocks[-1][2] = f"{blocks[-1][2]} {p.text}"
        else:
            blocks.append([p.section, p.page, p.text, p])
    moved: list[Footnote] = []
    for note in notes:
        if note.section is None:
            problems.append(
                f"Fussnote {note.number} (S. {note.page}): kein Verweis im Text gefunden, "
                "sie bleibt im Abschnitt, in dem sie auf der Seite steht"
            )
            continue
        for block in blocks:
            if block[1] != note.page:
                continue
            shorter = cut_footnote(block[2], note)
            if shorter is not None:
                block[2] = shorter
                moved.append(note)
                break
        else:
            problems.append(
                f"Fussnote {note.number} (S. {note.page}): im Seitentext nicht abgrenzbar, "
                "sie bleibt im Abschnitt, in dem sie auf der Seite steht"
            )
    order: list[str] = []
    grouped: dict[str, list[list]] = {}
    for block in blocks:
        if block[0] not in grouped:
            order.append(block[0])
            grouped[block[0]] = []
        grouped[block[0]].append(block)
    out = []
    for number in order:
        members = grouped[number]
        first = members[0][3]
        sentences: list[Sentence] = []
        for n, (_, page, text, _) in enumerate(members):
            if n == 0:
                text = _without_heading(text, number, first.section_title or "")
            for bullet in text.split(" • "):
                for sentence in corpus._sentences(bullet.removeprefix("• ")):
                    sentence = sentence.strip()
                    if sentence:
                        sentences.append(
                            Sentence(f"S{len(sentences) + 1}", page, sentence)
                        )
        sentences += [
            Sentence(f"F{n.number}", n.page, n.text)
            for n in moved
            if n.section == number
        ]
        out.append(
            Section(
                edition=first.edition,
                document_sha256=first.document_sha256,
                source_url=first.source_url,
                number=number,
                title=first.section_title or "",
                sentences=tuple(sentences),
            )
        )
    known = set(order)
    for note in moved:
        if note.section not in known:
            problems.append(
                f"Fussnote {note.number}: Abschnitt {note.section} hat keinen Text"
            )
    return out, problems


# --------------------------------------------------------------------------- #
# Change groups
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class ChangeGroup:
    """Positions with one and the same official change (or one position's own change)."""

    gid: str
    kind: str  # tax_points, field, added, removed or text
    field: str | None  # the compared field or the workbook column
    before: str | None  # the value, or the text around the difference
    after: str | None
    positions: tuple[str, ...]  # BAG notation, sorted
    designation: str | None = None  # of a one-position group
    removed: str = ""  # a text change: the words removed ...
    inserted: str = ""  # ... and the words inserted (punctuation around them stripped)

    def key(self) -> str:
        """A hash of what the group says (its ID aside), for the reading cache."""
        body = [
            self.kind,
            self.field,
            self.before,
            self.after,
            list(self.positions),
            self.removed,
            self.inserted,
        ]
        return hashlib.sha256(json.dumps(body, ensure_ascii=False).encode()).hexdigest()

    def what(self) -> str:
        """The official change in words, without the group's ID, positions and designation: the
        end of the line the model reads, and the label the console shows."""
        if self.kind == "tax_points":
            return f"Taxpunkte {self.before} → {self.after}"
        if self.kind == "added":
            return "neu in die Analysenliste aufgenommen"
        if self.kind == "removed":
            return "aus der Analysenliste gestrichen"
        if self.kind == "field":
            return f"{self.field}: «{self.before}» → «{self.after}»"
        return (
            f"Spalte {self.field}: entfernt «{self.removed}», eingefügt «{self.inserted}» "
            f"(vorher «{self.before}» nachher «{self.after}»)"
        )

    def line(self, section: Section | None = None) -> str:
        """The group as the model reads it."""
        shown = ", ".join(self.positions[:_LISTED])
        if len(self.positions) > _LISTED:
            shown += f" und {len(self.positions) - _LISTED} weitere"
        who = (
            f"Position {shown}"
            if len(self.positions) == 1
            else f"{len(self.positions)} Positionen ({shown})"
        )
        if self.designation:
            who += f" «{self.designation}»"
        named = ""
        if section is not None:
            count = sum(1 for p in self.positions if section.names(p))
            if count:
                named = f" [im Abschnitt mit Nummer genannt: {count} von {len(self.positions)}]"
        return f"{self.gid} {who}: {self.what()}{named}"


def _edit(before: str | None, after: str | None) -> tuple[str, str, str, str]:
    """The words two texts differ in (change_evidence.edit)."""
    return ev.edit(before, after)


def change_groups(
    comparison, designations: dict[str, str | None], bag_code
) -> list[ChangeGroup]:
    """Every official change of the comparison, grouped: one group per tax-point or field change
    of a position, per added and per removed position, and per distinct text edit of a column.

    ``comparison`` is the edition comparison (ADR-023/024); ``bag_code`` maps a stored code to
    BAG notation (change_brief.bag_code); ``designations`` is keyed by BAG code.
    """
    single: list[tuple] = []
    for position in comparison.changed:
        code = bag_code(position.tariff_code)
        for change in position.changes:
            kind = "tax_points" if change.field == "tax_points" else "field"
            single.append(
                (kind, change.field, change.from_value, change.to_value, code)
            )
    for kind, listed in (("added", comparison.added), ("removed", comparison.removed)):
        for position in listed:
            single.append((kind, None, None, None, bag_code(position.tariff_code)))
    edits: dict[tuple[str, str, str], dict] = {}
    for position in comparison.workbook_text.positions or ():
        code = bag_code(position.tariff_code)
        for change in position.changes:
            removed, inserted, shown_before, shown_after = _edit(
                change.from_text, change.to_text
            )
            entry = edits.setdefault(
                (change.column, removed, inserted),
                {
                    "before": shown_before,
                    "after": shown_after,
                    "removed": removed,
                    "inserted": inserted,
                    "positions": set(),
                },
            )
            entry["positions"].add(code)
    order = {"tax_points": 0, "field": 1, "added": 2, "removed": 3}
    groups = [
        ChangeGroup("", kind, name, before, after, (code,), designations.get(code))
        for kind, name, before, after, code in sorted(
            single, key=lambda s: (order[s[0]], s[4], s[1] or "")
        )
    ]
    for (column, _, _), entry in sorted(
        edits.items(),
        key=lambda item: (item[0][0], -len(item[1]["positions"]), item[0]),
    ):
        positions = tuple(sorted(entry["positions"]))
        groups.append(
            ChangeGroup(
                "",
                "text",
                column,
                entry["before"],
                entry["after"],
                positions,
                designations.get(positions[0]) if len(positions) == 1 else None,
                entry["removed"],
                entry["inserted"],
            )
        )
    return [replace(g, gid=f"G{n}") for n, g in enumerate(groups, start=1)]


# --------------------------------------------------------------------------- #
# Reading one section
# --------------------------------------------------------------------------- #

SCHEMA = {
    "type": "object",
    "properties": {
        "zuordnungen": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "gruppen": {"type": "array", "items": {"type": "string"}},
                    "aenderung": {"type": "array", "items": {"type": "string"}},
                    "grund": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["gruppen", "aenderung", "grund"],
            },
        }
    },
    "required": ["zuordnungen"],
}
# The names in alphabetical order, as Ollama 0.40.10 hands a schema of /api/chat to the model. /api/generate
# hands it on as it comes, so without this the model would write each entry in another order than before.
_FORMAT = json.loads(json.dumps(SCHEMA, sort_keys=True))
NUM_PREDICT = 4096  # output tokens; a reading of the 2026 commentaries takes fewer than 200

_INSTRUCTIONS = (
    "Du liest einen Abschnitt aus dem Kommentar des BAG zu den Änderungen der Analysenliste. "
    "Seine Sätze sind nummeriert (S1, S2, ...; F1, ... sind Fussnoten des Abschnitts). Vorher "
    "stehen Gruppen geänderter Positionen mit ihrer amtlichen Änderung aus der Excel-Liste.\n\n"
    "Aufgabe: Gib für jede Gruppe, auf die sich der Abschnitt bezieht, die Sätze an, die ihre "
    "Änderung beschreiben (aenderung), und die Sätze, die den Grund oder Zweck der Änderung nennen "
    "(grund). Ein Grund kann in einem späteren Satz oder in einer Aufzählung stehen. Gruppen mit "
    "denselben Sätzen stehen in einem gemeinsamen Eintrag. Bezieht sich der Abschnitt nicht auf "
    "eine Gruppe, lass sie weg. Nenne nur Satznummern, die im Abschnitt stehen, und schreibe "
    "keinen Text ab.\n"
)


def prompt(edition_label: str, section: Section, groups: Sequence[ChangeGroup]) -> str:
    """The text the model reads: instructions and groups first (the same for every section of a
    run, so a local server can reuse them), then the section."""
    head = [
        _INSTRUCTIONS,
        f"GRUPPEN (amtliche Änderungen {edition_label})",
        *(g.line() for g in groups),
        "",
    ]
    pages = sorted({s.page for s in section.sentences})
    where = (
        f"Seite {pages[0]}" if len(pages) == 1 else f"Seiten {pages[0]} bis {pages[-1]}"
    )
    body = [f"ABSCHNITT {section.number} «{section.title}» ({where})"]
    for s in section.sentences:
        tag = "Fussnote, " if s.sid.startswith("F") else ""
        body.append(f"{s.sid} ({tag}S. {s.page}): {s.text}")
    named = [
        g.line(section) for g in groups if any(section.names(p) for p in g.positions)
    ]
    body.append("")
    body.append(
        "Gruppen, von denen eine Positionsnummer im Abschnitt steht (aus dem Text ermittelt): "
        + ("; ".join(n.split(":", 1)[0] for n in named) if named else "keine")
        + ". Eine Nummer allein genügt nicht: der Abschnitt muss genau die Änderung der Gruppe "
        "beschreiben (entfernt/eingefügt)."
    )
    body.append(
        'Antworte nur mit JSON: {"zuordnungen":[{"gruppen":["G1","G4"],"aenderung":["S2"],"grund":["S3"]}]}'
    )
    return "\n".join(head + body)


@dataclass(frozen=True)
class Link:
    """What one reading says about one group: the sentences that state and justify its change."""

    gid: str
    change: tuple[str, ...]
    reason: tuple[str, ...]


@dataclass(frozen=True)
class Reading:
    """One section read (or not) by one model."""

    section: str
    cache_key: str
    model: str
    prompt_version: str
    status: str  # read or failed
    links: tuple[Link, ...] = ()
    problems: tuple[str, ...] = ()
    prompt_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0
    attempts: int = 1
    offered: tuple[str, ...] = ()  # the groups the section was asked about
    # of the reviewed reader only (reviewed_reader.py), which reads a section once per change: the
    # sentences its critic struck, the number of calls and their cost
    review: dict | None = None

    def to_json(self) -> dict:
        """A JSON-ready dict of the reading; a local reading's as before, byte for byte."""
        more = {} if self.review is None else {"review": self.review}
        return {
            "section": self.section,
            "cache_key": self.cache_key,
            "model": self.model,
            "prompt_version": self.prompt_version,
            "status": self.status,
            "links": [
                {"gid": k.gid, "change": list(k.change), "reason": list(k.reason)}
                for k in self.links
            ],
            "problems": list(self.problems),
            "prompt_tokens": self.prompt_tokens,
            "output_tokens": self.output_tokens,
            "seconds": self.seconds,
            "attempts": self.attempts,
            "offered": list(self.offered),
            **more,
        }

    @classmethod
    def from_json(cls, data: dict) -> Reading:
        """The reading a :meth:`to_json` dict describes."""
        return cls(
            section=data["section"],
            cache_key=data["cache_key"],
            model=data["model"],
            prompt_version=data["prompt_version"],
            status=data["status"],
            links=tuple(
                Link(k["gid"], tuple(k["change"]), tuple(k["reason"]))
                for k in data["links"]
            ),
            problems=tuple(data["problems"]),
            prompt_tokens=data["prompt_tokens"],
            output_tokens=data["output_tokens"],
            seconds=data["seconds"],
            attempts=data.get("attempts", 1),
            offered=tuple(data.get("offered", ())),
            review=data.get("review"),
        )


def cache_key(model: str, section: Section, groups: Sequence[ChangeGroup]) -> str:
    """The identity of a reading: model, prompt version, the section's text and the groups."""
    parts = [
        model,
        PROMPT_VERSION,
        section.key,
        section.text_sha256(),
        *(g.gid + g.key() for g in groups),
    ]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def parse(
    text: str, section: Section, groups: Sequence[ChangeGroup]
) -> tuple[list[Link], list[str]]:
    """The links of a model answer, one per group; unknown groups and sentence numbers are
    dropped and named, and the entries of one group are merged.

    Raises ValueError when the answer is not the JSON object the schema asks for.
    """
    data = json.loads(text)
    if not isinstance(data, dict) or not isinstance(data.get("zuordnungen"), list):
        raise ValueError("the answer has no list 'zuordnungen'")
    offered = {g.gid for g in groups}
    known = {s.sid for s in section.sentences}
    merged: dict[str, tuple[list[str], list[str]]] = {}
    problems = []
    for item in data["zuordnungen"]:
        if not isinstance(item, dict):
            raise ValueError("an entry of 'zuordnungen' is not an object")
        lists = []
        for name in ("aenderung", "grund"):
            values = item.get(name) or []
            if not isinstance(values, list):
                raise ValueError(f"'{name}' is not a list")
            unknown = [v for v in values if v not in known]
            if unknown:
                problems.append(f"unbekannte Sätze {unknown} verworfen")
            lists.append([v for v in values if v in known])
        gids = item.get("gruppen") or []
        if not isinstance(gids, list):
            raise ValueError("'gruppen' is not a list")
        for gid in gids:
            if gid not in offered:
                problems.append(f"unbekannte Gruppe {gid!r} verworfen")
                continue
            change, reason = merged.setdefault(gid, ([], []))
            change += lists[0]
            reason += lists[1]
    links = [
        Link(gid, tuple(dict.fromkeys(change)), tuple(dict.fromkeys(reason)))
        for gid, (change, reason) in merged.items()
        if change or reason
    ]
    return links, problems


class LostAnswer(ValueError):
    """The model computed, and its answer is empty, cut or not to be trusted: with its usage."""

    def __init__(self, said: str, usage: dict) -> None:
        super().__init__(said)
        self.usage = usage


class OllamaReader:
    """The local model behind the reading: Ollama's /api/generate with the answer's JSON schema,
    temperature 0 and a fixed seed. Ollama builds the prompt from the model's own chat template, as
    /api/chat does. /api/chat is not used: there Ollama 0.40.10 lets this model write a free block
    before the answer, also with ``think`` false, and a whole answer can end in the thinking field.
    On /api/generate the schema holds from the first token. A prompt that does not fit the context
    and an answer that is empty or cut are errors with their cause, never used."""

    def __init__(
        self,
        url: str,
        model: str,
        *,
        num_ctx: int = 8192,
        timeout_s: float = 900.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.url = url.rstrip("/")
        self.model = model
        self.num_ctx = num_ctx
        self._client = httpx.Client(timeout=timeout_s, transport=transport)

    @property
    def model_id(self) -> str:
        """The model's name in cache keys and records."""
        return f"ollama/{self.model}"

    def __call__(self, text: str) -> tuple[str, dict]:
        """The model's answer to ``text`` and its usage (tokens, seconds)."""
        started = time.perf_counter()
        response = self._client.post(
            f"{self.url}/api/generate",
            json={
                "model": self.model,
                "prompt": text,
                "stream": False,
                "think": False,
                "format": _FORMAT,
                "keep_alive": "30m",
                "options": {
                    "temperature": 0,
                    "seed": 0,
                    "num_ctx": self.num_ctx,
                    "num_predict": NUM_PREDICT,
                },
            },
        )
        response.raise_for_status()
        data = response.json()
        usage = {
            "prompt_tokens": int(data.get("prompt_eval_count") or 0),
            "output_tokens": int(data.get("eval_count") or 0),
            "seconds": round(time.perf_counter() - started, 1),
        }
        if usage["prompt_tokens"] >= self.num_ctx - 256:
            raise LostAnswer(
                f"the prompt took {usage['prompt_tokens']} of {self.num_ctx} context tokens: "
                "it may have been cut, so the answer is not used",
                usage,
            )
        answer, thought = data["response"], len(data.get("thinking") or "")
        if data.get("done_reason") == "length" or not answer.strip():
            raise LostAnswer(
                f"the answer is {'cut' if answer.strip() else 'empty'} (stop {data.get('done_reason')}, "
                f"{usage['output_tokens']} tokens, {thought} characters in the thinking field)",
                usage,
            )
        return answer, usage


def candidates(
    found: Sequence[Section], groups: Sequence[ChangeGroup]
) -> dict[str, list[ChangeGroup]]:
    """Per section key, the groups the model is asked about: those whose positions the section
    names by number or (a single position's group) by designation, those a distinctive word of
    whose edit stands in it, and every group no section names or contains (so no change goes
    unread). Asking is generous (one word of the edit is enough); the grounding of each link
    afterwards is strict (link_basis). Smaller lists than all groups keep a small model on the
    changes a section can concern."""
    common = common_words(found)
    words = {
        s.key: set().union(*(_words_of(x.text) for x in s.sentences)) for s in found
    }
    matched: dict[str, list[ChangeGroup]] = {s.key: [] for s in found}
    for group in groups:
        wanted = distinctive(group) - common if group.kind == "text" else set()
        for s in found:
            if (
                any(s.names(p) for p in group.positions)
                or wanted & words[s.key]
                or (
                    len(group.positions) == 1 and s.names_designation(group.designation)
                )
            ):
                matched[s.key].append(group)
    seen = {g.gid for listed in matched.values() for g in listed}
    pool = [g for g in groups if g.gid not in seen]
    return {key: listed + pool for key, listed in matched.items()}


def read_section(  # noqa: PLR0913 - the section, its groups, the model and keyword options
    section: Section,
    groups: Sequence[ChangeGroup],
    reader: Callable[[str], tuple[str, dict]],
    *,
    model: str,
    edition_label: str,
    attempts: int = 2,
) -> Reading:
    """Read one section: up to ``attempts`` model calls until the answer parses; otherwise a
    failed reading that says why (never cached)."""
    key = cache_key(model, section, groups)
    text = prompt(edition_label, section, groups)
    problems: list[str] = []
    tokens = [0, 0]
    seconds = 0.0
    for attempt in range(1, attempts + 1):
        answer, usage = None, None
        try:
            answer, usage = reader(text)
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            usage = getattr(exc, "usage", None)  # a lost answer was computed too
            problems.append(
                f"Versuch {attempt}: {type(exc).__name__}: {str(exc)[:200]}"
            )
        if usage is not None:
            tokens[0] += usage["prompt_tokens"]
            tokens[1] += usage["output_tokens"]
            seconds += usage["seconds"]
        if answer is None:
            continue
        try:
            links, dropped = parse(answer, section, groups)
        except ValueError as exc:  # json.JSONDecodeError is a ValueError
            problems.append(f"Versuch {attempt}: Antwort unbrauchbar: {str(exc)[:200]}")
            continue
        return Reading(
            section.key,
            key,
            model,
            PROMPT_VERSION,
            "read",
            tuple(links),
            tuple(problems + dropped),
            tokens[0],
            tokens[1],
            round(seconds, 1),
            attempt,
            tuple(g.gid for g in groups),
        )
    return Reading(
        section.key,
        key,
        model,
        PROMPT_VERSION,
        "failed",
        (),
        tuple(problems),
        tokens[0],
        tokens[1],
        round(seconds, 1),
        attempts,
        tuple(g.gid for g in groups),
    )


# --------------------------------------------------------------------------- #
# Linking: one reason status per change and per position
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Quote:
    """A sentence of the commentary as the brief quotes it: verbatim, with page and document, the
    rule that gave it its role and how its section is linked to the change."""

    section: str
    section_title: str
    sid: str
    page: int
    text: str
    edition: str
    document_sha256: str
    source_url: str | None
    names_position: bool  # the sentence names the position by number
    rule: str = ""  # why the sentence has its role (German, shown)
    link: str = ""  # named, designation, content or context: how the section is linked


@dataclass
class ChangeReason:
    """What the commentary says about one change group for one position, by role: the sentences
    that describe the change (statements), give its direct rationale (reasons), give background
    and say from when it applies (validity). The links are the local model's, the roles code's
    (ADR-035); the official change itself comes from the records, never from here."""

    gid: str
    kind: str
    label: str
    status: str  # documented, described, not_found, conflicting or error
    reasons: list[Quote] = field(default_factory=list)
    statements: list[Quote] = field(default_factory=list)
    background: list[Quote] = field(default_factory=list)
    validity: list[Quote] = field(default_factory=list)
    linked_by: str | None = None  # named, designation, content or context
    matched: list[str] = field(
        default_factory=list
    )  # the words that link it by content
    detail: str = ""
    dropped: list[str] = field(
        default_factory=list
    )  # links the grounding check dropped


def _quote(section: Section, sid: str, bag: str, rule: str, link: str) -> Quote:
    sentence = section.sentence(sid)
    return Quote(
        section=section.number,
        section_title=section.title,
        sid=sid,
        page=sentence.page,
        text=sentence.text,
        edition=section.edition,
        document_sha256=section.document_sha256,
        source_url=section.source_url,
        names_position=bag in _CODE.findall(sentence.text),
        rule=rule,
        link=link,
    )


def distinctive(group: ChangeGroup) -> set[str]:
    """The words of a text edit that can ground a link (change_evidence.distinctive)."""
    return ev.distinctive(group.removed, group.inserted)


def _words_of(text: str) -> set[str]:
    return ev.words_of(text)


def common_words(found: Sequence[Section]) -> set[str]:
    """Words in at least half of the sections (change_evidence.common)."""
    return ev.common(
        set().union(*(_words_of(x.text) for x in s.sentences)) for s in found
    )


def _edited_codes(group: ChangeGroup) -> set[str]:
    return ev.codes(f"{group.removed} {group.inserted}")


def mentions(
    group: ChangeGroup,
    section: Section,
    sid: str,
    common: Iterable[str] = frozenset(),
) -> tuple[str, list[str]] | None:
    """How one sentence names the group's change, or None.

    A text edit with content words is named only by them ("content": "SR 811.11" for the MedBG
    correction): a position number alone does not tell which of its changes a sentence is about.
    An edit of position numbers only is named in its immediate context ("context": the sentence
    names the position and it, or the sentence just before, an edited number: "Sie ist auch
    nicht mit der Position 1474.10 ... kumulierbar." after a sentence on 1779.00). Any other
    change is named by a position's number ("named") or a single position's designation
    ("designation", the deterministic brief's rule).
    """
    sentence = section.sentence(sid)
    if sentence is None:
        return None
    if group.kind == "text":
        if ev.linkable(group.removed, group.inserted, common):
            hits = ev.content_hits(sentence.text, group.removed, group.inserted, common)
            if hits:
                return "content", hits
            # the position's number with one word of its edit ("Die Position 1474.10 kann nicht
            # mehr für PlGF ... verrechnet werden.")
            named = set(_CODE.findall(sentence.text)) & set(group.positions)
            words = ev.words_of(sentence.text) & ev.content_words(
                group.removed, group.inserted, common
            )
            return ("named", sorted(named)) if named and words else None
        edited = _edited_codes(group)
        if edited:
            named = set(_CODE.findall(sentence.text)) & set(group.positions)
            prev = section.before(sid)
            around = set(_CODE.findall(sentence.text)) | (
                set(_CODE.findall(prev.text)) if prev else set()
            )
            if named and around & edited:
                return "context", sorted(around & edited)
            return None
    named = set(_CODE.findall(sentence.text)) & set(group.positions)
    if named:
        return "named", sorted(named)
    pattern = ev.designation(group.designation) if len(group.positions) == 1 else None
    if pattern is not None and pattern.search(corpus.normalize(sentence.text)):
        return "designation", [group.designation or ""]
    return None


def basis_in_section(
    group: ChangeGroup, section: Section, common: Iterable[str] = frozenset()
) -> tuple[str, list[str]] | None:
    """How a whole section concerns the group: the first sentence that names its change decides
    (named before designation before content before context)."""
    found = [mentions(group, section, s.sid, common) for s in section.sentences]
    for how in ("named", "designation", "content", "context"):
        for item in found:
            if item is not None and item[0] == how:
                return item
    return None


def link_basis(
    group: ChangeGroup,
    section: Section,
    link: Link,
    common: Iterable[str] = frozenset(),
) -> tuple[str, list[str]] | str:
    """How a proposed link holds: (how, words), or why it is dropped (a German sentence).

    A tax-point, field, added or removed change needs a section that names the position by number
    or designation. A text change needs a linked sentence that names it (by number, designation,
    the words of its edit or, for an edit of numbers only, in its immediate context); a link
    whose sentences only share a generic word with the edit (one word, no number) is dropped.
    """
    if group.kind != "text":
        basis = basis_in_section(group, section, common)
        if basis is not None and basis[0] in ("named", "designation"):
            return basis
        return f"Abschnitt {section.number} nennt die Position weder mit Nummer noch Bezeichnung"
    best = None
    for sid in (*link.change, *link.reason):
        item = mentions(group, section, sid, common)
        if item is not None and (best is None or _RANK[item[0]] < _RANK[best[0]]):
            best = item
    if best is not None:
        return best
    joined = " ".join(
        s.text
        for s in (section.sentence(x) for x in (*link.change, *link.reason))
        if s is not None
    )
    hits = ev.content_hits(joined, group.removed, group.inserted, common)
    if hits:
        return "content", hits
    wanted = sorted(ev.content_words(group.removed, group.inserted, common))
    if wanted:
        return (
            f"Abschnitt {section.number}: kein verknüpfter Satz enthält genug Wörter der Änderung "
            f"({', '.join(wanted[:6])})"
        )
    return (
        f"Abschnitt {section.number}: kein verknüpfter Satz nennt eine der Positionen"
    )


_RANK = {"named": 0, "designation": 1, "context": 2, "content": 3}


def grounded(
    group: ChangeGroup, section: Section, link: Link, common: set[str] = frozenset()
) -> str | None:
    """None when a link may count; otherwise why it is dropped (see link_basis)."""
    basis = link_basis(group, section, link, common)
    return None if isinstance(basis, tuple) else basis


def foreign(sentence: Sentence | None, group: ChangeGroup) -> str | None:
    """Why a linked sentence cannot belong to the group: it names positions by number, none of
    them the group's (July 2026: the 1653.00 sentence beside the MedBG correction)."""
    if sentence is None:
        return "unbekannter Satz"
    codes = set(_CODE.findall(sentence.text))
    if codes and not codes & set(group.positions):
        return "nennt nur andere Positionen (" + ", ".join(sorted(codes)[:4]) + ")"
    return None


def _number(text: str) -> str:
    return (
        text.replace(",", ".").rstrip("0").rstrip(".")
        if "." in text or "," in text
        else text
    )


def roles(
    group: ChangeGroup,
    section: Section,
    link: Link,
    common: Iterable[str] = frozenset(),
) -> dict[str, list[tuple[str, str]]]:
    """The role of every sentence of a held link, each with the rule that gave it (German).

    * validity: the sentence says from when a change applies (never a reason by itself);
    * statements: a sentence the model gives as describing the change;
    * reasons (direct rationale): a sentence the model gives as the reason, unless it only
      restates the change (a statement without a rationale cue) or only gives the date; in a
      section whose heading names another position (2.5 belongs to 1368.00), it must also name
      this change (number, designation or the words of its edit) and carry a rationale cue;
    * background: the rest of what the model linked;
    * dropped: a sentence that names only other positions.
    One sentence may hold two roles when its wording supports both (the MedBG sentence of 4.1
    describes the correction and gives its reason, "fehlte").
    """
    other = bool(section.owners()) and not (section.owners() & set(group.positions))
    out: dict[str, list[tuple[str, str]]] = {
        k: [] for k in ("statements", "reasons", "background", "validity", "dropped")
    }
    for sid in dict.fromkeys((*link.change, *link.reason)):
        sentence = section.sentence(sid)
        why = foreign(sentence, group)
        if why:
            out["dropped"].append(
                (sid, f"Satz {section.number}/{sid} verworfen: {why}")
            )
            continue
        named = mentions(group, section, sid, common) is not None
        cue = ev.rationale_cue(sentence.text)
        validity = ev.validity_rules(sentence.text)  # from when, until when (F09)
        roles_of: list[tuple[str, str]] = []
        if validity:
            roles_of.append(("validity", "; ".join(validity)))
        if sid in link.change and named:
            roles_of.append(("statements", "beschreibt die Änderung"))
        if sid in link.reason and cue is not None and (named or not other):
            # a reason needs a word that gives one, in every section; in another position's
            # section it must also name this change; a restatement or a date without one is not
            roles_of.append(("reasons", f"nennt einen Grund («{cue}»)"))
        if not roles_of:
            roles_of.append(
                (
                    "background",
                    "Abschnitt einer anderen Position, nennt diese Änderung nicht"
                    if other and not named
                    else "vom Modell zugeordnet, ohne Wort, das einen Grund gibt: Hintergrund",
                )
            )
        for role, rule in roles_of:
            out[role].append((sid, rule))
    return out


_LINK_TEXT = {
    "named": "der Abschnitt nennt die Position",
    "designation": "der Abschnitt nennt die Bezeichnung",
    "content": "der Abschnitt nennt die Position nicht; verknüpft über den Inhalt der Änderung",
    "context": "der Satz nennt die Position; die geänderte Nummer steht im Satz davor",
}


def _struck(places: Sequence[str]) -> str:
    """What is said of the sentences the critic did not let stand: numbers, no model text."""
    if len(places) == 1:
        return f"der Gegenleser hat einen Satz als Grund gestrichen ({places[0]})"
    return f"der Gegenleser hat {len(places)} Sätze als Grund gestrichen ({', '.join(places)})"


def reasons(
    groups: Sequence[ChangeGroup],
    found: Sequence[Section],
    readings: Sequence[Reading],
    *,
    hold: Callable[..., tuple[str, list[str]] | str] | None = None,
    role_of: Callable[..., dict[str, list[tuple[str, str]]]] | None = None,
) -> dict[str, list[ChangeReason]]:
    """Per position (BAG notation), one :class:`ChangeReason` per change group it belongs to.

    ``hold`` and ``role_of`` are the rules of the reader the readings come from: link_basis and
    roles for the local model, those of reviewed_reader.py for the reviewed one."""
    hold, role_of = hold or link_basis, role_of or roles
    by_key = {s.key: s for s in found}
    common = common_words(found)
    failed: dict[str, set[str]] = {}
    for r in readings:  # the reviewed reader has several readings of one section
        if r.status != "read":
            failed.setdefault(r.section, set()).update(r.offered)
    out: dict[str, list[ChangeReason]] = {}
    for group in groups:
        proposed = [
            (by_key[r.section], link)
            for r in readings
            if r.status == "read" and r.section in by_key
            for link in r.links
            if link.gid == group.gid
        ]
        reviewed = [
            (by_key[r.section].number, r.review["struck"])
            for r in readings
            if r.review is not None
            and r.status == "read"
            and r.section in by_key
            and group.gid in r.offered
        ]
        struck = [f"{number}/{sid}" for number, sids in reviewed for sid in sids]
        held, dropped = [], []
        for section, link in proposed:
            basis = hold(group, section, link, common)
            if isinstance(basis, tuple):
                held.append((section, link, basis))
            else:
                dropped.append(basis)
        for bag in group.positions:
            item = ChangeReason(
                group.gid, group.kind, group.what(), "not_found"
            )
            item.dropped = [f"Zuordnung verworfen: {why}" for why in dropped]
            ways: list[tuple[str, list[str]]] = []
            for section, link, (how, words) in held:
                assigned = role_of(group, section, link, common)
                item.dropped += [why for _, why in assigned["dropped"]]
                kept = False
                for role in ("statements", "reasons", "background", "validity"):
                    quotes = [
                        _quote(section, sid, bag, rule, how)
                        for sid, rule in assigned[role]
                    ]
                    getattr(item, role).extend(quotes)
                    kept = kept or (bool(quotes) and role in ("statements", "reasons"))
                if kept:
                    ways.append((how, words))
            if ways:
                how, words = min(ways, key=lambda w: _RANK[w[0]])
                item.linked_by = how
                item.matched = list(words) if how in ("content", "context") else []
            conflicts = []
            if group.kind == "tax_points":
                official = (_number(group.before or ""), _number(group.after or ""))
                for quote in item.reasons + item.statements:
                    pairs = [
                        (_number(a), _number(b)) for a, b in _PAIR.findall(quote.text)
                    ]
                    if quote.names_position and pairs and official not in pairs:
                        conflicts.append(
                            f"S. {quote.page}: der Satz nennt {', '.join(f'{a} → {b}' for a, b in pairs)}, "
                            f"amtlich {official[0]} → {official[1]}"
                        )
            unread = [k for k in failed if group.gid in failed[k]]
            link_text = _LINK_TEXT.get(item.linked_by or "", "")
            if item.linked_by in ("content", "context") and item.matched:
                link_text += f" («{', '.join(item.matched)}»)"
            if conflicts:
                item.status, item.detail = "conflicting", "; ".join(conflicts)
            elif item.reasons:
                item.status = "documented"
                item.detail = "der Kommentar nennt einen Grund; " + link_text
            elif item.statements:
                item.status = "described"
                item.detail = (
                    "der Kommentar beschreibt die Änderung, nennt aber keinen Grund; "
                    + link_text
                )
            elif unread:
                item.status = "error"
                item.detail = "nicht gelesen: " + ", ".join(unread)
            elif dropped or item.dropped:
                item.detail = (
                    "ein zugeordneter Abschnitt hielt der Prüfung im Code nicht stand: "
                    + "; ".join(item.dropped)
                )
            elif reviewed:
                item.detail = (
                    "der Kommentar nennt keinen Grund dieser Änderung und beschreibt sie nicht; "
                    "gelesen: Abschnitt " + ", ".join(number for number, _ in reviewed)
                )
            else:
                item.detail = (
                    "kein Abschnitt des Kommentars bezieht sich auf diese Änderung"
                )
            if item.status in ("documented", "described") and item.dropped:
                item.detail += "; " + "; ".join(item.dropped)
            if struck and item.status != "error":
                item.detail += "; " + _struck(struck)
            out.setdefault(bag, []).append(item)
    return out


def position_summary(items: Sequence[ChangeReason]) -> dict:
    """A position's changes counted by status, and one status for the list: the shared status of
    every change, "mixed" when they differ, "not_found" for a position without a change."""
    counts = Counter(item.status for item in items)
    status = next(iter(counts)) if len(counts) == 1 else "mixed"
    return {
        "status": status if counts else "not_found",
        "changes": len(items),
        "counts": dict(sorted(counts.items(), key=lambda kv: STATUSES.index(kv[0]))),
    }


def position_status(items: Sequence[ChangeReason]) -> str:
    """One status for a position (position_summary)."""
    return position_summary(items)["status"]
