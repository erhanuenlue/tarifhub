"""Where the commentary names the asked position, seen from the passages a shown statement cites.

The judges read a statement beside its passages and are never told which position the question was about. Of the 35
statements that the author did not judge fully supported (docs/evidence/human-ratings.md, entry 14), 33 carry a remark
on exactly that tie. ``links`` says for each asked position where the cited section names it, or that the code does not
find it there. It reads the passages and the position's own record, never the statement: a false statement gets the
line of the true one that cites the same passages. It runs after the release gate, releases and withholds nothing, and
is no input of the gate or the judges.

``records`` has to be the whole commentary. Over a part of a section, «findet der Code nicht» could be wrong.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

import attribution
import evidence_answer
import passage_links

PREFIX = "Zur Quelle, nicht zur Aussage: "
# the nearest link first: of several cited passages the nearest one counts
KINDS = ("number", "name", "heading", "footnote", "section", "other_heading", "correction", "none")
_FOOTNOTE = re.compile(r"/fn(\d+)$")


def _number(text: str, code: str) -> bool:
    """The text prints the position's number: not inside a longer number, and not as an amount («1368.00 TP»)."""
    found = re.finditer(rf"(?<!\d)(?<!\d[.'’]){re.escape(code)}(?!\d)", text)
    return any(not attribution.amount(text, m.start(), m.end()) for m in found)


def _name(text: str, code: str, known: Mapping[str, str]) -> str | None:
    """The name the commentary itself ties to the position's number (``known``: 4700.00 «Auftragstaxe»), where the text
    holds it. A designation of the workbook is no such name: 6234.56 is called «Adrenogenitales Syndrom», and section
    2.5 means the disease, not the position."""
    return next((name for name, of in known.items() if of == code and re.search(rf"\b{re.escape(name)}", text)), None)


def _corrected(text: str, position: Mapping) -> str | None:
    """The column of the position's own change, where that change is exactly the correction the text describes: the rule
    of link g of the evidence answer (evidence_answer._corrects)."""
    if not all(part in text for part in evidence_answer._CORRECTION):
        return None
    run = [evidence_answer.WordRun(before=evidence_answer.OLD_ACT, after=evidence_answer.NEW_ACT)]
    for change in position.get("text_changes") or []:
        if evidence_answer.word_difference(change["from_text"] or "", change["to_text"] or "").runs == run:
            return change["column"]
    return None


def link(
    passage_id: str, position: Mapping, records: Mapping[str, Mapping], known: Mapping[str, str]
) -> tuple[str, str]:
    """The nearest link between one cited passage and one position, as (kind, words); «#» stands for the positions of
    the line. The words are Erhan's approved ones."""
    cited, code = records[passage_id], position["bag_code"]
    section, page = f"Abschnitt {cited['section']}", f"S. {cited['page']}"
    if _number(cited["text"], code):
        return "number", f"{section} ({page}) nennt # an der zitierten Stelle."
    if name := _name(cited["text"], code, known):
        return "name", f"{section} ({page}) nennt # an der zitierten Stelle, mit dem Namen «{name}»."
    title = passage_links.owners(passage_id, records) or frozenset()
    if code in title or _number(cited["section_title"] or "", code):
        return "heading", f"{section} nennt # im Titel, nicht an der zitierten Stelle ({page})."
    key = passage_links._section(cited)
    others = {pid: r for pid, r in records.items() if pid != passage_id and passage_links._section(r) == key}
    for pid, other in others.items():
        if (note := _FOOTNOTE.search(pid)) and _number(other["text"], code):
            return "footnote", (
                f"{section} nennt # in Fussnote {note[1]} (S. {other['page']}), nicht an der zitierten Stelle ({page})."
            )
    for other in others.values():
        by_number = _number(other["text"], code)
        name = None if by_number else _name(other["text"], code, known)
        if by_number or name:
            place = f"S. {other['page']}" + (f", mit dem Namen «{name}»" if name else "")
            words = f"{section} nennt # an einer anderen Stelle ({place}), nicht an der zitierten ({page})."
            if title:
                return "other_heading", f"{words} Der Titel nennt {_listed(sorted(title))}, nicht #."
            return "section", words
    if column := _corrected(cited["text"], position):
        return "correction", (
            f"Die zitierte Stelle in {section} ({page}) nennt # nicht, beschreibt aber die Korrektur von "
            f"«{evidence_answer.OLD_ACT}» zu «{evidence_answer.NEW_ACT}», die in der Spalte «{column}» von # steht."
        )
    return "none", f"In {section} ({page}) findet der Code # nicht."


def links(citations: Sequence[str], positions: Sequence[Mapping], records: Mapping[str, Mapping]) -> list[dict]:
    """The lines of one statement: per asked position the nearest link over the cited passages, and for each cited
    section that names none of the positions a line that says so. Positions with the same link share a line. Empty for
    a statement that cites no passage."""
    cited = [pid for pid in dict.fromkeys(citations) if pid in records]
    asked = {p["bag_code"]: p for p in positions}
    names = {
        edition: attribution.names({pid: r for pid, r in records.items() if r["edition"] == edition})
        for edition in {records[pid]["edition"] for pid in cited}
    }
    found = {
        (code, pid): link(pid, position, records, names[records[pid]["edition"]])
        for code, position in asked.items()
        for pid in cited
    }
    sections: dict[tuple, list[str]] = {}
    for pid in cited:
        sections.setdefault(passage_links._section(records[pid]), []).append(pid)
    silent = [own for own in sections.values() if all(found[code, pid][0] == "none" for code in asked for pid in own)]
    speaking = [pid for own in sections.values() if own not in silent for pid in own]
    lines: dict[tuple[str, str, str], list[str]] = {}
    for code in asked if speaking else ():
        pid = min(speaking, key=lambda pid: KINDS.index(found[code, pid][0]))
        lines.setdefault((*found[code, pid], pid), []).append(code)
    for pid, *_ in silent if asked else ():
        lines[(*found[next(iter(asked)), pid], pid)] = list(asked)
    return [
        {"positions": codes, "kind": kind, "passage_id": pid, "text": PREFIX + words.replace("#", _listed(codes))}
        for (kind, words, pid), codes in lines.items()
    ]


def of_answer(answer: Mapping | None, positions: Sequence[Mapping], records: Mapping[str, Mapping]) -> list[dict]:
    """The lines of each statement the gate released, by its place in the model's answer; a statement without a
    passage has none."""
    claims = (answer or {}).get("claims") or []
    found = [{"index": c["index"], "lines": links(c["citations"], positions, records)} for c in claims]
    return [f for f in found if f["lines"]]


def _listed(codes: Sequence[str]) -> str:
    return " und ".join([", ".join(codes[:-1]), codes[-1]] if len(codes) > 1 else codes)
