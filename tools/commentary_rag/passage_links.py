"""Which commentary passages belong together in the Change Analyst's evidence (issue #186).

The product's passages are cut at every page end and section (product_passages.py), and the brief
anchors a position to the evaluation corpus's passages (ADR-029). Three rules join them again:

* ``continuations``: the last passage of a section on a page that ends in an open sentence ("...
  nicht zutreffen:") is continued by the section's first passage on the next page. Who gets one
  gets both, the second directly after the first (product_evidence.assemble; ``LinkedRetriever``
  for the model's own searches).
* ``resolved``: an anchor whose match stands in a footnote points to the footnote's passage. The
  brief's corpus still joins a footnote to the body text above it.
* ``validity``: the passage that says from when the change of the position's own section applies,
  from the brief's ``in_force`` anchors; ``in_force`` quotes the sentence of each one supplied.

A chapter of refused applications says so in its own heading alone, which the parser leaves with the
first passage below it. ``under_refused`` puts that heading before the section title of the chapter's
other passages where they are handed to a model; the index and its ranking stay as they are.

``owners`` answers for any passage which positions its section's heading names (issue #192).
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

import change_brief
import change_evidence as ev
import corpus
import evidence_search
import product_evidence
import retrieval
import section_reader

_REFUSED = "abgelehnte"  # how the heading of such a chapter begins («Abgelehnte Anträge»)
_FOOTNOTE = re.compile(r"/fn\d+$")
_ADDRESS = re.compile(r"https?://|\bwww\.")
_MORE_CODES = re.compile(r"(?:(?:[\s,]|und\b)*\d{4}\.\d{2}\b)*")
# a list of numbers that only starts below a heading's first line, and what makes it a sentence of
# the section's text instead ("Position 4707.10 wird angepasst")
_LIST_BELOW = re.compile(r"\s*(?:Position(?:en)?\s+)?(?=\d{4}\.\d{2}\b)")
_SENTENCE_GOES_ON = re.compile(r"[\s,]*[a-zäöü]")
_OPEN_LIST = re.compile(r"\d{4}\.\d{2}\s*(?:,|und)?\s*$")  # the first line ends among the numbers
_CLOSED = (".", "?", "!", "»", ")", '"', "“", "”", "’", "'")


def refused_chapters(printed: Iterable[section_reader.Heading]) -> dict[str, str]:
    """The chapters of refused applications among a document's ``printed`` headings: the chapter's
    number with its heading, the number left out."""
    out = {}
    for heading in printed:
        name = heading.text.removeprefix(heading.number).lstrip(". ")
        if "." not in heading.number and name.casefold().startswith(_REFUSED):
            out[heading.number] = name
    return out


def _under(refused: Mapping[str, str], section: str | None, title: str | None, text: str) -> str | None:
    """The section title with its chapter's heading before it, or None where nothing is missing: the
    chapter is no refused one, or the text holds the heading itself."""
    chapter = (section or "").split(".")[0]
    name = refused.get(chapter)
    if name is None or f"{chapter}. {name} " in f"{text} ":
        return None
    return f"{name}: {title}" if title else name


def under_refused(
    records: Mapping[str, Mapping], printed: Mapping[str, Iterable[section_reader.Heading]]
) -> dict[str, Mapping]:
    """The records as a model gets them: a passage of a chapter of refused applications names the
    chapter in its section title, unless its own text does. Every other record is the one given.
    ``printed`` are the headings per document SHA-256 (``section_reader.headings``)."""
    chapters = {sha: refused_chapters(headings) for sha, headings in printed.items()}
    out = {}
    for pid, r in records.items():
        refused = chapters.get(r.get("document_sha256") or "", {})
        title = _under(refused, r["section"], r["section_title"], r["text"])
        out[pid] = r if title is None else {**r, "section_title": title}
    return out


def sections_under_refused(
    sections: Iterable[section_reader.Section], printed: Iterable[section_reader.Heading]
) -> list[section_reader.Section]:
    """The same for the sections the import's reading gives a model; their text never holds the
    chapter's heading (``section_reader.sections`` leaves it out)."""
    refused = refused_chapters(printed)
    titles = [(s, _under(refused, s.number, s.title, "")) for s in sections]
    return [s if title is None else replace(s, title=title) for s, title in titles]


def continuations(records: Mapping[str, Mapping]) -> dict[str, str]:
    """Per passage that ends its page in an open sentence, the passage that continues it: the same
    section's first one on the next page. A sentence is open when it ends with a colon or without
    a closing mark. Footnotes are printed below the text and neither end nor continue it."""
    pieces: dict[tuple, list[tuple[int, str]]] = {}
    for pid, r in records.items():
        if r["section"] is not None and not _FOOTNOTE.search(pid):
            key = (r["edition"], r.get("document_sha256"), r["section"], r["page"])
            pieces.setdefault(key, []).append((int(pid.rsplit("/", 1)[-1]), pid))
    out = {}
    for (*document, section, page), here in sorted(pieces.items(), key=str):
        following = pieces.get((*document, section, page + 1))
        last = max(here)[1]
        if following and not records[last]["text"].rstrip().endswith(_CLOSED):
            out[last] = min(following)[1]
    return out


def addresses(records: Mapping[str, Mapping]) -> set[str]:
    """The footnotes that give a web address. They say where a document is, not what it says, so a
    search ranks them after every other passage; until #186 they stood in the body text's passage
    and took no place of their own."""
    return {p for p, r in records.items() if _FOOTNOTE.search(p) and _ADDRESS.search(r["text"])}


class LinkedRetriever:
    """A run's ranking for the model's own searches, in which a passage with an open end and its
    continuation stand together, in reading order, whichever of them the query finds.

    The search tool (evidence_search.search_commentary) returns the first new passages among the top
    of the ranking, at most five a search and ten a question, so what it will return is decided
    here: both take the rank of the better one, and where only one of them would still fit both are
    ranked last instead of one being supplied alone. ``supplied`` is what the question
    has at the start; the passages of each search are added as the tool adds them. ``last`` are the
    passages that take no place from another one (``addresses``). One retriever serves one question,
    once."""

    def __init__(
        self,
        retriever,
        continued: Mapping[str, str],
        supplied: Iterable[str],
        last: Collection[str] = (),
    ) -> None:
        self._retriever = retriever
        self._continued = continued
        self._begun = {after: pid for pid, after in continued.items()}
        self._supplied = set(supplied)
        self._last = last
        self._limits = evidence_search.SearchLimits()  # the search tool's, which no caller widens

    def rank(self, query: str, *, method: str, editions) -> list[retrieval.Hit]:
        """The ranking of the query with both sides of a page break together, in reading order."""
        hits = self._retriever.rank(query, method=method, editions=editions)
        hits = sorted(hits, key=lambda h: h.passage_id in self._last)  # stable: the rank stays
        by_id = {h.passage_id: h for h in hits}
        left = min(self._limits.per_search, self._limits.max_passages - len(self._supplied))
        first: list[str] = []  # the ranking as far as this search can return it
        late: list[str] = []
        for pid in by_id:
            if pid in first or pid in late:
                continue
            if pid in self._supplied:
                first.append(pid)
                continue
            # what the question does not have yet of the passage and its other side
            new = [p for p in self._unit(pid) if p in by_id and p not in self._supplied]
            if 1 < len(new) and left < len(new):
                late += new
                continue
            first += new
            left -= len(new)
        order = [*first, *late]
        seen = order[: self._limits.window]
        room = min(self._limits.per_search, self._limits.max_passages - len(self._supplied))
        self._supplied.update([pid for pid in seen if pid not in self._supplied][: max(0, room)])
        return [by_id[pid] for pid in order]

    def _unit(self, pid: str) -> list[str]:
        group = [pid]
        while (before := self._begun.get(group[0])) and before not in group:
            group.insert(0, before)
        while (after := self._continued.get(group[-1])) and after not in group:
            group.append(after)
        return group


def resolved(positions: Sequence[Mapping], records: Mapping[str, Mapping]) -> list[dict]:
    """The positions with every anchor on the product passage that holds its match. An anchor moves
    only when its passage does not name the position (by number or designation), or holds none of
    the matched words of a text change, and a footnote printed on that page does; it then carries
    the footnote's own text and section title."""
    footnotes: dict[tuple, list[str]] = {}
    for pid, r in records.items():
        if _FOOTNOTE.search(pid):
            footnotes.setdefault((r["edition"], r["page"]), []).append(pid)

    def moved(position: Mapping, kind: str, anchor: Mapping) -> Mapping:
        def holds(pid: str) -> bool:
            text = records[pid]["text"] if pid in records else ""
            if kind == "commentary":
                return product_evidence.names(text, position)
            return any(word in text.casefold() for word in anchor.get("matched") or ())

        if holds(anchor["passage_id"]):
            return anchor
        for pid in footnotes.get((anchor["edition"], anchor["page"]), ()):
            if holds(pid):
                return {
                    **anchor,
                    "passage_id": pid,
                    "section": records[pid]["section"],
                    "section_title": records[pid]["section_title"],
                    # the brief's sentence runs from the body text into the footnote
                    "text": records[pid]["text"],
                    "shortened": False,
                    "pairs": [],
                }
        return anchor

    return [
        {
            **position,
            **{
                kind: [moved(position, kind, a) for a in position.get(kind) or []]
                for kind in ("commentary", "content")
            },
        }
        for position in positions
    ]


@dataclass(frozen=True)
class Validity:
    """The passage that dates a position's change, and how it was found: the brief's ``in_force``
    anchor in the position's ``own_section`` (its heading names the position), in a
    ``position_section`` (it names the position, its heading no other one) or in an
    ``section_of_others`` (its heading names another position); or, when the brief anchors none there,
    the ``section_sentence`` that the brief's own pattern finds."""

    position: str
    passage_id: str
    way: str


def validity(position: Mapping, records: Mapping[str, Mapping]) -> Validity | None:
    """The in-force sentence of the section that holds the position's own change (``position`` as
    ``resolved`` gives it), or None when that section states none.

    The brief anchors the sentence of every section that mentions the position. July 2026 states
    the step of 4700.00 in section 2.5, whose heading and date are about 1368.00, and lowers the
    tariff in section 2.4, whose heading names no position. So the heading decides first and the
    position's best anchor only between equals."""
    best: dict[tuple, int] = {}  # each section that holds an anchor of the position
    for anchor in [*(position.get("commentary") or []), *(position.get("content") or [])]:
        pid = anchor["passage_id"]
        if pid in records:
            key = (records[pid]["edition"], records[pid]["section"])
            rank = product_evidence._priority(position, anchor, records[pid]["text"])
            best[key] = max(best.get(key, 0), rank)
    headings = {key: _heading(key, records)[0] for key in best}

    def order(pid: str, own: bool) -> tuple[int, int]:
        key = _section(records[pid])
        named = headings[key] if key in headings else _heading(key, records)[0]
        own = own or position["bag_code"] in named
        return (0 if own else 2 if named else 1), -best.get(key, 0)

    found = []
    for n, anchor in enumerate(position.get("in_force") or []):
        pid, own = anchor["passage_id"], bool(anchor.get("own_section"))
        # a section outside ``best`` names the position only in a footnote of another section
        if pid in records and (own or _section(records[pid]) in best):
            found.append((*order(pid, own), n, pid))
    if found:
        way, _, _, pid = min(found)
        ways = ("own_section", "position_section", "section_of_others")
        return Validity(position["bag_code"], pid, ways[way])
    stated = [
        (*order(pid, False), n, pid)
        for n, (pid, r) in enumerate(records.items())
        if _section(r) in best and _in_force_sentence(r["text"])
    ]
    return Validity(position["bag_code"], min(stated)[-1], "section_sentence") if stated else None


def without_place(dated: Iterable[Validity], supplied: Collection[str]) -> list[dict]:
    """The positions whose dating passage is not among the ``supplied`` ones: the start has five
    places, and each position's own passage goes before the dates (product_evidence.assemble)."""
    return [
        {"position": v.position, "passage_id": v.passage_id, "reason": "no free place"}
        for v in dated
        if v.passage_id not in supplied
    ]


@dataclass(frozen=True)
class InForce:
    """A supplied passage's own sentence on when a change applies. ``positions`` are those its
    section's heading names; a passage that dates a whole section names none."""

    passage_id: str
    section: str
    sentence: str
    positions: tuple[str, ...]


def in_force(dated: Iterable[Validity], passages: Iterable[Mapping]) -> list[InForce]:
    """The dates of ``dated`` whose passage is among ``passages``, one for each passage."""
    supplied = {p["passage_id"]: p for p in passages}
    ties: dict[str, list[str]] = {}
    for v in dated:
        if v.passage_id in supplied:
            own = ties.setdefault(v.passage_id, [])
            own += [v.position] if v.way == "own_section" else []
    return [
        InForce(pid, supplied[pid]["section"], sentence, tuple(own))
        for pid, own in ties.items()
        if (sentence := _in_force_sentence(supplied[pid]["text"]))
    ]


def owners(passage_id: str, records: Mapping[str, Mapping]) -> frozenset[str] | None:
    """The positions a passage's section is about: those its heading names, none when it names none
    (any position may take its reason from there), and None when that cannot be told: a passage
    without a record or a section, a heading whose end is not among ``records``, or numbers below
    its first line that may be the section's first sentence."""
    record = records.get(passage_id)
    if record is None or record["section"] is None:
        return None
    named, whole = _heading(_section(record), records)
    return frozenset(named) if whole else None


def _heading(key: tuple, records: Mapping[str, Mapping]) -> tuple[set[str], bool]:
    """The position numbers in a section's heading, and whether the heading was read to its end. The
    parser's title is the heading's first line; a list of numbers that goes on or starts below it
    opens the text of the section's first passage."""
    own = [r for r in records.values() if _section(r) == key]
    title = next((r["section_title"] for r in own if r["section_title"]), None)
    if title is None or key[1] is None:
        return set(), False
    named = set(ev.CODE.findall(title))
    first_line = re.compile(rf"(?:^|\s){re.escape(key[1])}\.?\s+{re.escape(title)}")
    below = next((r["text"][m.end() :] for r in own if (m := first_line.search(r["text"]))), None)
    if below is None:
        return named, bool(named) and not _OPEN_LIST.search(title)
    start = 0
    if not named:
        listed = _LIST_BELOW.match(below)
        if listed is None:
            return named, True
        start = listed.end()
    more = _MORE_CODES.match(below, start)
    if not named and _SENTENCE_GOES_ON.match(below, more.end()):
        return named, False
    return named | set(ev.CODE.findall(more[0])), True


def _section(record: Mapping) -> tuple:
    return record["edition"], record["section"]


def _in_force_sentence(text: str) -> str | None:
    """The text's first sentence that says from when a change applies, as the brief reads it."""
    found = (s for s in corpus._sentences(text) if change_brief._IN_FORCE.search(s))
    return next(found, "").strip() or None
