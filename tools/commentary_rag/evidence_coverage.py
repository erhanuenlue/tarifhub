"""Is a place of the BAG commentary left out that names a changed position?

This check shares no list with the answers: it walks through every passage of the July commentary itself, footnotes, rows of
the table and section titles included, cuts it into units by its own rules and finds each number of a changed position. Which
positions changed the caller says from the two lists, never from the answers: an answer that is missing altogether is left out
at each of its places. Each place and position must then be exactly one of

* ``shown``: a quote of the answer to that position holds the number at that place;
* ``link``: a section's title or a footnote that a link in that answer opens there;
* ``decided``: a sheet put the sentence before Erhan for that position, and he does not want it shown. A «nein» that he was
  asked about again (``superseded_by``) decides nothing any more: only the later answer counts.

Anything else is a finding (``report``), and the test that runs this fails (test_short_answers.py). A quote that has gone
since its approval no longer holds is a finding too: only a «nein» decides against a place.

That sees places that name a number. A sentence that names none was missing for two rounds (Erhan's finding of 25 December
2026), so ``whole_sections`` asks for every sentence: of each section an answer cites, each whole sentence and each footnote is
for that position exactly one of ``shown``, ``link``, ``decided`` or

* ``reason``: a written reason says why it was not put before Erhan for that position, on the sheet itself (a blocked row) or in
  the list handed in with ``--reasons``.

Neither a decision nor a reason stands in for a sentence that is approved for the position and not shown. Anything else is a
finding too, and so is a changed position without an answer. A sentence is always told by its place, the passage and its span, never by its words: the date
stands with the same words in several sections. A section that no answer cites is not walked through this way: ``unasked`` lists
the sentences without a number that no sheet asked about, by section, as a stated limit.

    python tools/commentary_rag/evidence_coverage.py <answers.json> <passages.json> <approvals.json> [<approvals.json> ...]
        [--reasons <not-asked.json>]

The answers are those of ask_all.py, the positions the ones of the comparison's own list in that file; the passages a file
with ``records``. It exits 1 on any finding. Standard library only.
"""

from __future__ import annotations

import collections
import hashlib
import json
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

NUMBER = re.compile(r"(?<!\d)(?<!\d\.)\d{4}\.\d{2}(?!\d|\.\d)")
TABLE = "Bezeichnung Pos.-Nr. Kürzung um (in %) "
# what ends no sentence although a full stop stands there: a day before its month, an amount, an abbreviation
_NO_END = re.compile(r"(?:\b\d{1,2}|\bCHF \d+|\b(?:bzw|inkl|Pos|Nr|Abs|Art|ca|z\.B|resp|vgl|Anh))$")


class Unit(NamedTuple):
    """One place of the commentary: a sentence, a row of the table, a section's title or a footnote."""

    kind: str
    passage: str
    page: int
    section: str
    start: int
    end: int
    text: str


class Place(NamedTuple):
    """One changed position named at one place."""

    unit: Unit
    position: str
    at: int  # where in the passage the number stands


def _sentences(text: str, start: int) -> list[tuple[int, int]]:
    """The spans of the sentences from ``start`` on; a bullet begins a new one."""
    spans, begin = [], start
    for m in re.finditer(r"[.?!](?=\s+[A-ZÄÖÜ«•]|\s*$)|(?=•)", text[start:]):
        end = start + m.end()
        if m.group() == "." and end < len(text) and _NO_END.search(text[begin : end - 1]):
            continue
        if text[begin:end].strip(" •"):
            spans.append((begin, end))
        begin = end
    if text[begin:].strip():
        spans.append((begin, len(text)))
    return [(a + len(text[a:b]) - len(text[a:b].lstrip()), b) for a, b in spans]


def units(records: Mapping[str, Mapping]) -> list[Unit]:
    """Every passage cut into its units. Nothing of a passage is left out."""
    out = []
    for pid, r in records.items():
        text, section, start = r["text"], r["section"], 0

        def add(kind: str, a: int, b: int, pid: str = pid, r: Mapping = r) -> None:
            out.append(Unit(kind, pid, r["page"], r["section"], a, b, r["text"][a:b]))

        if "/fn" in pid:
            add("footnote", 0, len(text))
            continue
        title = f"{section} {r.get('section_title') or ''}".strip()
        at = text.find(title) if section else -1
        if at == 0 or (at > 0 and re.fullmatch(r"\d+\. [^.]+ ", text[:at])):  # behind its chapter's title
            add("title", 0, at + len(title))
            start = at + len(title)
        table = text.find(TABLE)
        if table >= 0:
            for a, b in _sentences(text[:table], start):
                add("sentence", a, b)
            row = table + len(TABLE)
            for m in re.finditer(r"\S.*? \d{4}\.\d{2} \d+(?:\.\d+)?(?= |$)", text[row:]):
                add("row", row + m.start(), row + m.end())
                start = row + m.end()
        for a, b in _sentences(text, start) if table < 0 or start > table else []:
            add("sentence", a, b)
    return out


def places(records: Mapping[str, Mapping], positions: Iterable[str]) -> list[Place]:
    """Each changed position at each unit that names it, once per unit."""
    wanted, out = set(positions), []
    for unit in units(records):
        first: dict[str, int] = {}
        for m in NUMBER.finditer(records[unit.passage]["text"], unit.start, unit.end):
            if m.group() in wanted:
                first.setdefault(m.group(), m.start())
        out += [Place(unit, position, at) for position, at in first.items()]
    return out


def _plain(text: str) -> str:
    return re.sub(r"[\s-]", "", text)


def _opened(answer: Mapping) -> list[Mapping]:
    """Every place that the elements of an answer and their links open."""
    (block,) = answer["positions"]
    return [s for e in block["elements"] for s in [*(e.get("sources") or []), *(s for b in e.get("bridges") or [] for s in b["sources"])]]


def _linked(answer: Mapping, unit: Unit, position: str) -> bool:
    """A link of the answer opens this title or footnote at the position's number."""
    for s in _opened(answer):
        found = _plain(" ".join(s["find"]))
        if s["kind"] == "commentary_pdf" and s["page"] == unit.page and position in found and found in _plain(unit.text):
            return True
    return False


def _shown(answer: Mapping | None, place: Place) -> str | None:
    """How the answer to a position shows this place, or None, also where there is no answer."""
    if answer is None:
        return None
    (block,) = answer["positions"]
    holds = lambda s: s["passage_id"] == place.unit.passage and s["start"] <= place.at < s["end"]  # noqa: E731
    if any(holds(s) for e in block["elements"] if e["kind"] == "commentary" for s in e["segments"]):
        return "shown"
    if place.unit.kind not in ("title", "footnote"):
        return None  # a sentence that only a link quotes is shown nowhere as one
    return "link" if _linked(answer, place.unit, place.position) else None


def _refused(rows: Sequence[Mapping], place: Place) -> bool:
    """A sheet asked about this place for this position alone, he said that it is not to be shown, and that is his last word."""
    return any(
        r["status"] == "nicht zeigen" and not r.get("superseded_by") and r["target"] == [place.position]
        and any(s["passage_id"] == place.unit.passage and s["start"] <= place.at < s["end"] for s in r.get("segments") or [])
        for r in rows
    )


def report(records: Mapping[str, Mapping], positions: Iterable[str], answers: Mapping[str, Mapping], approvals: Sequence[Mapping]) -> dict:
    """Every place that names one of the changed ``positions`` with what became of it, and the findings by page, section and
    position."""
    rows = [r for a in approvals for r in a["rows"]]
    counted, findings = collections.Counter(), []
    found = places(records, positions)
    for place in found:
        state = _shown(answers.get(place.position), place) or ("decided" if _refused(rows, place) else None)
        counted[state or "left out"] += 1
        if state is None:
            u = place.unit
            findings.append({"position": place.position, "page": u.page, "section": u.section, "kind": u.kind, "text": u.text})
    return {"places": len(found), "by_kind": dict(collections.Counter(p.unit.kind for p in found)), "states": dict(counted), "left_out": findings}


# ---- every sentence of a cited section ------------------------------------------------------------------------


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _bounds(unit: Unit) -> tuple[int, int]:
    """Where the words of a unit begin and end, without its bullet and the space around them."""
    return unit.start + len(unit.text) - len(unit.text.lstrip(" •")), unit.start + len(unit.text.rstrip())


def _spans(row: Mapping, rows: Sequence[Mapping], sentences: Mapping[str, Sequence[Unit]], records: Mapping[str, Mapping]) -> list[tuple[str, int, int]]:
    """The places of the commentary a row is about: its segments, each only while the passage still holds its hash.

    A row that was refused or blocked on the first sheet has no segments, only the hash of its text. That text, a sentence or
    several in a row, is looked for in the sections that the other rows of its positions quote, never by the hash alone, which
    also fits the same words in another section. [] where that does not give exactly one place, and for a row of a later sheet,
    which names its question: such a row always has its places, or it is about none."""
    if row.get("segments"):
        held = [(s["passage_id"], s["start"], s["end"], s["sha256"]) for s in row["segments"]]
        return [(p, a, b) for p, a, b, sha in held if p in records and _sha(records[p]["text"][a:b]) == sha]
    if "question" in row:
        return []
    about = set(row["target"])
    sections = {s["section"] for r in rows if about & set(r["target"]) for s in r.get("segments") or []}
    found = []
    for own in (sentences.get(section, ()) for section in sections):
        for i in range(len(own)):
            text = ""
            for j in range(i, len(own)):
                text = f"{text} {own[j].text.strip()}".strip()
                if row["text_sha256"] in (_sha(text), _sha(text.lstrip(" •"))):
                    found.append(own[i : j + 1])
    return [(u.passage, *_bounds(u)) for u in found[0]] if len(found) == 1 else []


def _by_section(records: Mapping[str, Mapping]) -> dict[str, list[Unit]]:
    """The sentences of each section in their order."""
    out: dict[str, list[Unit]] = {}
    for u in units(records):
        if u.kind == "sentence":
            out.setdefault(u.section, []).append(u)
    return out


def _section_of(source: Mapping, records: Mapping[str, Mapping]) -> set[str]:
    """The section in which a place of the commentary stands: the printing the source marks, counted over the page in its
    reading order, footnotes last. The same words can stand twice on a page, in two sections."""
    def order(passage: str) -> tuple:
        *_, section, n = passage.split("/")
        return n.startswith("fn"), [int(x) for x in re.findall(r"\d+", section)], int(re.sub(r"\D", "", n) or 0)

    text, left = " ".join(source["find"]), source["occurrence"] or 0
    for pid in sorted((pid for pid, r in records.items() if r["page"] == source["page"]), key=order):
        here = records[pid]["text"].count(text)
        if left < here:
            return {records[pid]["section"]}
        left -= here
    return set()


def _cited(answer: Mapping, records: Mapping[str, Mapping]) -> set[str]:
    """The sections of the commentary an answer cites: of its quotes, and of every other place that a link, a notice or a
    statement at its top opens."""
    (block,) = answer["positions"]
    out = {s["section"] for e in block["elements"] if e["kind"] == "commentary" for s in e["segments"]}
    top = [s for said in (answer["overview"] or {"statements": []})["statements"] for s in said["sources"]]
    return out.union(*(_section_of(s, records) for s in [*_opened(answer), *top] if s["kind"] == "commentary_pdf"))


def _quoted(answer: Mapping, unit: Unit) -> bool:
    """One quote of the answer holds the whole sentence at this place, and its words."""
    start, end = _bounds(unit)
    (block,) = answer["positions"]
    return any(
        s["passage_id"] == unit.passage and s["start"] <= start and end <= s["end"] and _plain(unit.text).lstrip("•") in _plain(e["text"])
        for e in block["elements"] if e["kind"] == "commentary" for s in e["segments"]
    )


def whole_sections(
    records: Mapping[str, Mapping], positions: Iterable[str], answers: Mapping[str, Mapping], approvals: Sequence[Mapping],
    reasons: Sequence[Mapping] = (),
) -> dict:
    """Every whole sentence and footnote of each section the answer to a changed position cites, with what became of it for
    that position, and the findings. ``reasons`` are the entries of the list of what was not put before Erhan: each names its
    place, its positions and why."""
    rows, sentences = [r for a in approvals for r in a["rows"]], _by_section(records)
    said: dict[tuple[str, str], list[tuple[str, int, int]]] = {}  # (position, state) -> the places settled for it alone

    def settle(state: str, position: str, spans: Iterable[tuple[str, int, int]]) -> None:
        said.setdefault((position, state), []).extend(spans)

    for r in rows:
        if len(r["target"]) != 1:
            continue  # asked for a pair: that decides nothing for one of the two alone
        if r["status"] in ("approved", "nicht zeigen") and not r.get("superseded_by"):
            settle("approved" if r["status"] == "approved" else "decided", r["target"][0], _spans(r, rows, sentences, records))
        elif r["status"] == "blocked" and r.get("reason"):
            settle("reason", r["target"][0], _spans(r, rows, sentences, records))
    for entry in reasons:
        for position in entry["positions"] if entry["reason"].strip() else ():
            settle("reason", position, _spans({**entry, "target": entry["positions"]}, (), {}, records))
    names = {(u.passage, u.start): f"S{n}" for own in sentences.values() for n, u in enumerate(own, 1)}
    counted, findings = collections.Counter(), []
    wanted = [u for u in units(records) if u.kind in ("sentence", "footnote")]
    for position in sorted(set(positions)):
        answer = answers.get(position)
        if answer is None:  # not every changed position is named by number, so ``report`` alone would not notice
            findings.append({"position": position, "page": None, "section": None, "sentence": None, "kind": "no answer", "text": ""})
            continue
        cited = _cited(answer, records)
        for u in (u for u in wanted if u.section in cited):
            start, end = _bounds(u)
            settled = [s for s in ("approved", "decided", "reason") if any(
                p == u.passage and a <= start and end <= b for p, a, b in said.get((position, s), ()))]
            linked = u.kind == "footnote" and _linked(answer, u, position)
            state = "shown" if _quoted(answer, u) else "link" if linked else settled[0] if settled else None
            state = None if state == "approved" else state  # approved for this position, and the answer does not show it
            counted[state or "open"] += 1
            if state is None:
                name = names.get((u.passage, u.start)) or u.passage.rsplit("/", 1)[1]
                findings.append({"position": position, "page": u.page, "section": u.section, "sentence": name, "kind": u.kind, "text": u.text})
    return {"sentences": sum(counted.values()), "states": dict(counted), "open": findings}


def unasked(records: Mapping[str, Mapping], approvals: Sequence[Mapping]) -> dict[str, list[str]]:
    """The sentences that name no position of the list at all and that no sheet asked about, by section. A row without
    segments asked as well (``_spans``)."""
    rows, sentences = [r for a in approvals for r in a["rows"]], _by_section(records)
    asked = {span for r in rows for span in _spans(r, rows, sentences, records)}
    out: dict[str, list[str]] = {}
    for u in units(records):
        if u.kind != "sentence" or NUMBER.search(u.text) or any(p == u.passage and a < u.end and u.start < b for p, a, b in asked):
            continue
        out.setdefault(u.section, []).append(u.text)
    return out


def main(argv: list[str]) -> int:
    """Print the report; fail where a place is left out or a sentence of a cited section is open."""
    reasons: list[dict] = []
    if "--reasons" in argv:
        at = argv.index("--reasons")
        reasons = json.loads(Path(argv[at + 1]).read_text(encoding="utf-8"))["entries"]
        argv = [*argv[:at], *argv[at + 2 :]]
    read = [json.loads(Path(name).read_text(encoding="utf-8")) for name in argv]
    answers = {p: a for p, a in read[0]["answers"].items() if "+" not in p}
    listed = [p["code"] for g in read[0]["questions"]["groups"] for p in g["positions"]]
    body = report(read[1]["records"], listed, answers, read[2:])
    body["whole_sections"] = whole_sections(read[1]["records"], listed, answers, read[2:], reasons)
    rest = unasked(read[1]["records"], read[2:])
    print(json.dumps(body | {"sentences_without_a_number_no_sheet_asked_about": rest}, ensure_ascii=False, indent=1))
    return 1 if body["left_out"] or body["whole_sections"]["open"] else 0


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
