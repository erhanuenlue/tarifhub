"""The Change Analyst's commentary passages: the evaluation parser's, made to match the printed page
(issue #186, dated addendum to ADR-031).

``corpus.py`` reads a page as one run of text, so a footnote joins the last section of its page and
its marker stays a digit in the sentence. Its passages are the frozen evaluation's and stay as they
are. The product reads what this module makes of them, whichever way it gets them (the passage
index or the corpus in memory):

* each footnote becomes a passage of its own under the section of its marker
  (``2026-07-01/p4/s2.3/fn1``), and its text leaves the body passage it was joined to;
* the digits of the markers leave the text and the section titles, only at the places the PDF's
  word boxes show (``section_reader.footnotes`` and ``markers``);
* body passages keep their numbers, so an ID the brief or an earlier run names still means the same
  passage; one that held nothing but footnote text is gone;
* a numbered heading printed over several lines is the section's whole title (the parser keeps its
  first line, so "2.2 ... 1288.00," left 1653.00, 1744.00 and 1745.00 out of the heading that
  names them: F08 of the review of 352d7ce); the text keeps the heading where it stands.

Only what decides the cut is in this file: its hash goes into the settings of every index revision
(``source_sha256``), and an index built by another cut needs a new schema (product_index.SCHEMA).
Which passages go together into an answer is passage_links.py.
"""

from __future__ import annotations

import hashlib
import inspect
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import corpus
import section_reader


@dataclass(frozen=True)
class Cut:
    """One document's product passages and what was taken out of the body text."""

    passages: tuple[corpus.Passage, ...]
    footnotes: tuple[section_reader.Footnote, ...]  # each now a passage
    markers: int  # marker digits removed from the text
    problems: tuple[str, ...]  # what could not be separated and stays where the parser put it


class _Page:
    """The text of one page's passages, letter by letter, so that a run of it can be found and
    taken out although the parser divided it among passages."""

    def __init__(self, texts: Sequence[str]) -> None:
        self._texts = list(texts)
        self._at = [(n, i) for n, t in enumerate(texts) for i, c in enumerate(t) if not c.isspace()]
        self._run = "".join(texts[n][i] for n, i in self._at)
        self._gone: set[tuple[int, int]] = set()

    def drop(self, before: str, middle: str, after: str, *, last: bool = False) -> bool:
        """Take ``middle`` out where it stands between ``before`` and ``after`` (compared without
        spaces). False when that place is not found, or not found only once unless ``last``."""
        before, middle, after = ("".join(part.split()) for part in (before, middle, after))
        whole = before + middle + after
        at = self._run.rfind(whole) if middle else -1
        if at < 0 or (not last and self._run.find(whole) != at):
            return False
        start = at + len(before)
        self._gone.update(self._at[start : start + len(middle)])
        return True

    def texts(self) -> list[str]:
        """Each passage's text without what was dropped. The space before a dropped letter goes
        with it: "2025 4)." leaves "2025).", "2019 3 bis" leaves "2019 bis"."""
        out = []
        for n, text in enumerate(self._texts):
            gone = {i for m, i in self._gone if m == n}
            for i in sorted(gone):
                k = i - 1
                while k >= 0 and text[k].isspace():
                    gone.add(k)
                    k -= 1
            out.append(corpus.normalize("".join(c for i, c in enumerate(text) if i not in gone)))
        return out


def cut(
    passages: Sequence[corpus.Passage], data: bytes, count: Callable[[str], int]
) -> Cut:
    """The product passages of one commentary: ``passages`` as ``corpus._parse`` cut them, ``data``
    the document's checked bytes, ``count`` the tokenizer's count of a passage.

    A footnote without a marker, or whose text is not found on its page, stays where the parser put
    it and is named in ``problems``, as the section reading does; so does a marker."""
    notes, calls = section_reader.footnotes(data), section_reader.markers(data)
    printed = section_reader.headings(data)
    moved, problems, removed = [], [], 0
    out: list[corpus.Passage] = []
    titles = {p.section: p.section_title for p in passages if p.section is not None}
    for number in sorted({p.page for p in passages}):
        on_page = [p for p in passages if p.page == number]
        page = _Page([p.text for p in on_page])
        here = []
        for note in (n for n in notes if n.page == number):
            label = str(note.number)  # pdftotext writes it after the footnote, or before it
            if note.section is not None and (
                page.drop("", note.text + label, "", last=True)
                or page.drop("", label + note.text, "", last=True)
                or page.drop("", note.text, "", last=True)
            ):
                here.append(note)
            else:
                problems.append(f"Fussnote {note.number} (S. {number}): nicht abgrenzbar")
        for call in (c for c in calls if c.page == number):
            # a word broken at the line's end is joined in the passage, without its hyphen
            if page.drop(call.before, str(call.number), call.after.rstrip("-")):
                removed += 1
                titles = {s: _without_marker(t, call) for s, t in titles.items()}
            else:
                problems.append(f"Verweis {call.number} (S. {number}): nicht abgrenzbar")
        for p, text in zip(on_page, page.texts(), strict=True):
            if text:
                out.append(p if text == p.text else _with_text(p, text, count))
        out += [_footnote(n, on_page[0], titles.get(n.section), count) for n in here]
        moved += here
    for heading in printed:
        number = heading.number
        if number not in titles:
            continue  # a chapter heading whose text the next heading's passage holds
        whole = _whole_title(heading, titles[number], out)
        if whole is None:
            problems.append(f"Überschrift {number} (S. {heading.page}): nicht abgrenzbar")
        else:
            titles[number] = whole
    return Cut(
        passages=tuple(replace(p, section_title=titles.get(p.section)) for p in out),
        footnotes=tuple(moved),
        markers=removed,
        problems=tuple(problems),
    )


def _letters(text: str) -> str:
    """The text without whitespace and hyphens: a heading's word boxes and the parser's line join a
    word broken at a line's end in different ways ("Acyl-" "CoA-Dehydrogenase", "AcylCoADehydro...")."""
    return "".join(c for c in text if not c.isspace() and c not in "-\u00ad")


def _whole_title(
    heading: section_reader.Heading, title: str | None, passages: Sequence[corpus.Passage]
) -> str | None:
    """The section's title as its heading prints it on all of its lines, or None when the text does
    not hold that heading. The parser's title is the heading's first line; the lines below it stand
    in the text of the section's first passage, which keeps them."""
    target = _letters(heading.text)
    for head in (f"{heading.number} {title or ''}", f"{heading.number}. {title or ''}"):
        if _letters(head) == target:
            return title  # one line: the parser's title is whole
    for p in passages:
        if p.section != heading.number or p.page != heading.page or p.split == "footnote":
            continue
        for head in (f"{heading.number} {title}", f"{heading.number}. {title}"):
            at = p.text.find(head) if title else -1
            if at < 0:
                continue
            got, end = "", None
            for i in range(at, len(p.text)):
                if p.text[i].isspace() or p.text[i] in "-\u00ad":
                    continue
                got += p.text[i]
                if not target.startswith(got):
                    break
                if got == target:
                    end = i + 1
                    break
            if end is not None and (end == len(p.text) or p.text[end].isspace()):
                return corpus.normalize(p.text[at + len(head) - len(title) : end])
    return None


def _without_marker(title: str | None, call: section_reader.Marker) -> str | None:
    """A section's title without the marker, when the marker stands in that heading's line."""
    if not title or not call.after:
        return title
    for printed in (f"{call.number} {call.after}", f"{call.number}{call.after}"):
        head, found, tail = title.partition(printed)
        if found and not tail and "".join(call.before.split()).endswith("".join(head.split())):
            return f"{head.rstrip()} {call.after}"
    return title


def _with_text(p: corpus.Passage, text: str, count: Callable[[str], int]) -> corpus.Passage:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    new = replace(p, text=text, text_sha256=digest)
    return replace(new, tokens=count(new.indexed_text))


def _footnote(
    note: section_reader.Footnote,
    page: corpus.Passage,
    title: str | None,
    count: Callable[[str], int],
) -> corpus.Passage:
    """The footnote's own passage, under its marker's section on the page it is printed on."""
    blank = replace(
        page,
        passage_id=f"{page.edition}/p{note.page}/s{note.section}/fn{note.number}",
        section=note.section,
        section_title=title,
        split="footnote",
        context=None,
    )
    return _with_text(blank, note.text, count)


def source_sha256() -> str:
    """What decides the cut, as one hash: this file and the functions that read the word boxes (not
    the rest of section_reader.py, whose prompts change no passage)."""
    reads = (
        section_reader._pages_of_words,
        section_reader._lines,
        section_reader._joined,
        section_reader._layout,
        section_reader.footnotes,
        section_reader.markers,
        section_reader.headings,
    )
    source = [Path(__file__).read_text(encoding="utf-8"), *map(inspect.getsource, reads)]
    return hashlib.sha256("\n".join(source).encode("utf-8")).hexdigest()


class WholeTextEmbedder:
    """The e5 embedder for passages over the model's input limit, which it would cut silently: such
    a passage (footnote 1 of July 2026 lists 132 positions) is embedded in parts that fit, and its
    vector is their mean. Every other text is embedded as it is."""

    def __init__(self, embedder, count: Callable[[str], int], limit: int) -> None:
        self._embedder = embedder
        self._count = count
        self._limit = limit

    def embed(self, text: str) -> list[float]:
        """The passage vector of the whole text."""
        parts = self._parts(text)
        if len(parts) == 1:
            return self._embedder.embed(text)
        vectors = [self._embedder.embed(part) for part in parts]
        return [sum(column) / len(vectors) for column in zip(*vectors, strict=True)]

    def embed_query(self, text: str) -> list[float]:
        """The query vector, as the model gives it."""
        return self._embedder.embed_query(text)

    def _parts(self, text: str) -> list[str]:
        """The text halved at a space until every part fits."""
        words = text.split(" ")
        if len(words) == 1 or self._count(text) <= self._limit:
            return [text]
        half = len(words) // 2
        return [p for part in (words[:half], words[half:]) for p in self._parts(" ".join(part))]
