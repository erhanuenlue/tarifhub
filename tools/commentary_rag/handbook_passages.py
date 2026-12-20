"""Cut the handbook to the analysis list into citable passages (ADR-031, addendum 2026-12-20).

The handbook is read with ``pdftotext -layout``: the plain reading order separates some
headings from their text, while the layout keeps each printed line with its indentation, and
the cut relies on that:

* its table of contents (``Inhaltsübersicht``) lists every heading down to some depth with the
  page it is printed on; a line at the left margin that begins with the next listed number and
  carries the listed title's words (a title may run on over lines in its own column, in any
  word order) is that heading, and it must stand on the listed page;
* a numbered heading deeper than the table lists is taken when it is the first child or the
  next sibling of the heading before it; its title runs on over the lines in its column;
* every other line is text, also a line at the margin that begins with a number out of turn;
* a line at the margin holding only the next footnote number opens the page's footnotes; each
  footnote becomes a passage of its own, without a section;
* the last line of a page, a number alone and indented, is its printed page number and must be
  the page's own number.

Every listed heading must be found, in order, or the cut refuses: a document the rule does not
fit is left out rather than cut wrongly. Text is divided as the commentaries' is (by
``corpus._chunks``: whole, else at sentences, else at words), and a piece over the token budget
refuses the cut instead of being shortened.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import corpus
from tarifhub_ingest.ingestion import manifest as manifest_io

TOC_HEADS = frozenset({"Inhaltsübersicht", "Inhaltsverzeichnis"})
FOOTNOTE = "footnote"

_NUMBERED = re.compile(r"^(\d{1,2}(?:\.\d{1,2})*)(\s+)(\S.*)$")
_LEADER = re.compile(r"^(.*?)\s*\.{2,}\s*(\d+)$")
_WORD = re.compile(r"[^\W_]+")


@dataclass(frozen=True)
class _Line:
    """One printed line: its columns from the page's left margin, the line from the margin on
    (spacing kept) and its normalised text."""

    indent: int
    raw: str
    text: str


@dataclass(frozen=True)
class _Entry:
    """One table-of-contents entry: heading number, title and the printed page it names."""

    number: str
    title: str
    page: int


def source_sha256() -> str:
    """The hash of this module: a revision's settings name the cut that made its passages."""

    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def extract_pages(executable: str, data: bytes) -> tuple[list[str], str | None]:
    """Run ``pdftotext -layout`` on the verified bytes (stdin to stdout); one string per page."""

    result = subprocess.run(
        [executable, "-layout", "-enc", "UTF-8", "-", "-"],
        input=data,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()[:200]
        return [], f"pdftotext exited {result.returncode}: {detail}"
    pages = result.stdout.decode("utf-8").split("\f")
    if pages and not pages[-1].strip():  # pdftotext ends every page with a form feed
        pages.pop()
    return pages, None


def _lines(raw: str) -> list[_Line]:
    """The non-empty lines of one page, indented from the page's left margin.

    The margin is the least indentation of the page's lines, a trailing page number aside.
    """

    rows = [row.rstrip() for row in raw.splitlines() if row.strip()]
    indents = [len(row) - len(row.lstrip(" ")) for row in rows]
    body = indents[:-1] if len(rows) > 1 and rows[-1].strip().isdigit() else indents
    margin = min(body, default=0)
    out = []
    for row, indent in zip(rows, indents, strict=True):
        cut = min(indent, margin)
        out.append(_Line(indent - cut, row[cut:], corpus.normalize(row)))
    return out


def _label(lines: list[_Line]) -> tuple[list[_Line], str | None]:
    """The page's lines without its printed page number, and that number (if printed)."""

    if lines and lines[-1].text.isdigit() and lines[-1].indent > 0:
        return lines[:-1], lines[-1].text
    return lines, None


def _join(parts: list[str]) -> str:
    """Lines of one title joined; a word broken at a hyphen before a small letter is rejoined."""

    out = ""
    for part in (corpus.normalize(p) for p in parts):
        if not out:
            out = part
        elif out.endswith("-") and part[:1].islower():
            out += part
        else:
            out = f"{out} {part}"
    return out


def _words(text: str) -> Counter[str]:
    return Counter(word.casefold() for word in _WORD.findall(text))


def _toc_page(lines: list[_Line]) -> list[_Entry] | None:
    """The entries of one table-of-contents page, or None when it is not one."""

    entries: list[_Entry] = []
    pending: tuple[str, list[str]] | None = None
    for line in lines:
        if pending is None:
            start = _NUMBERED.match(line.text)
            if start is None:
                return None
            pending = (start[1], [start[3]])
        else:
            pending[1].append(line.text)
        leader = _LEADER.match(_join(pending[1]))
        if leader:
            entries.append(_Entry(pending[0], leader[1], int(leader[2])))
            pending = None
    if pending is not None or not entries:
        return None
    return entries


def _toc(pages: list[list[_Line]]) -> tuple[list[_Entry], list[int], list[str]]:
    """The table of contents: its entries, the pages it fills and what kept it from being read.

    It begins on the page headed ``Inhaltsübersicht`` (or ``Inhaltsverzeichnis``) and goes on
    over every following page that holds only entries.
    """

    start = next(
        (n for n, lines in enumerate(pages, 1) if lines and lines[0].text in TOC_HEADS), None
    )
    if start is None:
        return [], [], ["no table of contents (Inhaltsübersicht) to cut the headings by"]
    entries: list[_Entry] = []
    toc_pages: list[int] = []
    for n in range(start, len(pages) + 1):
        lines, _ = _label(pages[n - 1])
        read = _toc_page(lines[1:] if n == start else lines)
        if read is None:
            break
        entries += read
        toc_pages.append(n)
    if not entries:
        return [], [], [f"the table of contents on page {start} cannot be read"]
    numbers = [e.number for e in entries]
    if len(set(numbers)) != len(numbers):
        return [], [], ["the table of contents lists a heading number twice"]
    return entries, toc_pages, []


def _follows(number: str, current: str | None) -> bool:
    """Whether ``number`` is the first child or the next sibling of ``current`` or of one of
    its parents."""

    if current is None:
        return False
    parts, cur = number.split("."), current.split(".")
    if parts == [*cur, "1"]:
        return True
    for size in range(len(cur), 0, -1):
        above = cur[:size]
        if (
            len(above) == len(parts)
            and above[:-1] == parts[:-1]
            and int(parts[-1]) == int(above[-1]) + 1
        ):
            return True
    return False


def _heading(
    lines: list[_Line], i: int, expected: _Entry | None, current: str | None, depth: int
) -> tuple[str, str, int, _Entry | None] | None:
    """The heading at ``lines[i]``: ``(number, title, lines it spans, its entry)``, or None."""

    line = lines[i]
    start = _NUMBERED.match(line.raw) if line.indent == 0 else None
    if start is None:
        return None
    number, column, parts = start[1], len(start[1]) + len(start[2]), [start[3]]
    if expected is not None and number == expected.number:
        want = _words(expected.title)
        while True:
            have = _words(_join(parts))
            if have == want:
                return number, _join(parts), len(parts), expected
            if have - want or i + len(parts) >= len(lines):
                return None
            following = lines[i + len(parts)]
            if following.indent != column:
                return None
            parts.append(following.text)
    if number.count(".") + 1 > depth and _follows(number, current):
        while i + len(parts) < len(lines) and lines[i + len(parts)].indent == column:
            parts.append(lines[i + len(parts)].text)
        return number, _join(parts), len(parts), None
    return None


def _passage(  # noqa: PLR0913 - one passage's identity and its text
    edition: str,
    document: manifest_io.ManifestDocument,
    digest: str,
    page: tuple[int, str | None],
    section: tuple[str, str] | None,
    passage_id: str,
    piece: tuple[str, int, str],
) -> corpus.Passage:
    text, tokens, split = piece
    return corpus.Passage(
        passage_id=passage_id,
        edition=edition,
        document_sha256=digest,
        source_url=document.source_url,
        page=page[0],
        page_label=page[1],
        section=None if section is None else section[0],
        section_title=None if section is None else section[1],
        text=text,
        text_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        tokens=tokens,
        split=split,
    )


def cut(  # noqa: PLR0913 - one document's identity, its pages and the tokenizer
    edition: str,
    document: manifest_io.ManifestDocument,
    digest: str,
    pages: list[str],
    count: Callable[[str], int],
    budget: int,
) -> corpus._Parsed:
    """The passages of one handbook, from its ``pdftotext -layout`` pages (see the module
    docstring); ``problems`` lists everything that refuses the cut."""

    out = corpus._Parsed(passages=[], excluded=[], problems=[], title=None)
    where = document.path
    read = [_lines(page) for page in pages]
    entries, toc_pages, problems = _toc(read)
    if problems:
        out.problems += [f"{where}: {p}" for p in problems]
        return out
    front = [line.text for lines in read[: toc_pages[0] - 1] for line in lines]
    out.title = " ".join(front) or None
    for n in range(1, toc_pages[0]):
        out.excluded.append(corpus.ExcludedPage(edition, n, corpus.FRONT_MATTER))
    for n in toc_pages:
        out.excluded.append(corpus.ExcludedPage(edition, n, corpus.TABLE_OF_CONTENTS))
    depth = max(e.number.count(".") + 1 for e in entries)
    found = 0  # entries found so far, in order
    current: str | None = None  # the number of the last heading
    section: tuple[str, str] | None = None
    footnote = 0  # the last footnote number
    for index in range(toc_pages[-1] + 1, len(pages) + 1):
        lines, label = _label(read[index - 1])
        if not lines:
            out.excluded.append(corpus.ExcludedPage(edition, index, corpus.NO_TEXT))
            continue
        if label is None:
            out.problems.append(f"{where}: page {index} has no printed page number")
        elif label != str(index):
            out.problems.append(f"{where}: PDF page {index} is printed as '{label}'")
        # (section, lines, how many of the lines are the section's own heading)
        blocks: list[tuple[tuple[str, str], list[str], int]] = []
        if section is not None:
            blocks.append((section, [], 0))
        notes: list[tuple[int, list[str]]] = []
        loose = 0  # lines before the first heading
        i = 0
        while i < len(lines):
            line = lines[i]
            if line.indent == 0 and line.text == str(footnote + 1):
                footnote += 1
                notes.append((footnote, []))
                i += 1
                continue
            if notes:
                notes[-1][1].append(line.text)
                i += 1
                continue
            expected = entries[found] if found < len(entries) else None
            heading = _heading(lines, i, expected, current, depth)
            if heading is not None:
                number, title, consumed, entry = heading
                if entry is not None:
                    found += 1
                    if label != str(entry.page):
                        out.problems.append(
                            f"{where}: heading {number} {title} stands on page {index}, the "
                            f"table of contents names page {entry.page}"
                        )
                current, section = number, (number, title)
                blocks.append((section, [x.text for x in lines[i : i + consumed]], consumed))
                i += consumed
                continue
            if section is None:
                loose += 1
            else:
                blocks[-1][1].append(line.text)
            i += 1
        if loose:
            out.problems.append(f"{where}: page {index} has text before the first heading")
        heading_only: list[str] = []
        for (number, title), block, heading_lines in blocks:
            if not block:
                continue
            if len(block) == heading_lines:  # a heading with no text of its own on this page
                heading_only += block
                continue
            block = heading_only + block  # it joins the text it heads, in page order
            heading_only = []
            for k, piece in enumerate(corpus._chunks(" ".join(block), count, budget), 1):
                if piece[1] > budget:
                    out.problems.append(
                        f"{where}: page {index}, section {number}: {piece[1]} tokens in one "
                        f"word, over the token budget {budget}"
                    )
                    continue
                out.passages.append(
                    _passage(
                        edition,
                        document,
                        digest,
                        (index, label),
                        (number, title),
                        f"{edition}/p{index}/s{number}/{k}",
                        piece,
                    )
                )
        if heading_only:  # at the foot of the page: it never joins text on another page
            out.excluded.append(
                corpus.ExcludedPage(
                    edition, index, f"{corpus.HEADING_ONLY}: {' '.join(heading_only)}"
                )
            )
        for n, text in notes:
            if not text:
                out.problems.append(f"{where}: footnote {n} on page {index} has no text")
                continue
            pieces = corpus._chunks(" ".join(text), count, budget)
            for k, piece in enumerate(pieces, 1):
                if piece[1] > budget:
                    out.problems.append(
                        f"{where}: page {index}, footnote {n}: {piece[1]} tokens in one word, "
                        f"over the token budget {budget}"
                    )
                    continue
                whole = len(pieces) == 1
                out.passages.append(
                    _passage(
                        edition,
                        document,
                        digest,
                        (index, label),
                        None,
                        f"{edition}/p{index}/fn{n}" + ("" if whole else f".{k}"),
                        (piece[0], piece[1], FOOTNOTE if whole else piece[2]),
                    )
                )
    if found < len(entries):
        missing = entries[found]
        rest = len(entries) - found - 1
        out.problems.append(
            f"{where}: the table of contents lists {missing.number} {missing.title} on page "
            f"{missing.page}; no such heading follows in order"
            + (f" (nor any of the {rest} entries after it)" if rest else "")
        )
    return out
