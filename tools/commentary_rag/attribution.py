"""Whether a shown statement stands beside the position its passages are about (issue #192).

The source check and the second check read one statement with its passages. «Die Begründung dafür
ist, dass ...» is literally in its passage, and which position «dafür» means stands in the statement
before it, which neither of them reads. The commentary gives that reason for the increase of 1368.00;
in an answer on 4700.00 it read as the reason of the cut.

``withheld`` goes over the statements in the order a reader sees them, after every other check, and
takes away what would stand beside the wrong position. It never releases anything.

* An explanation (a closed list of words, ``_MARKS``) is shown only when every passage it cites is
  from a section about its subject, or from one whose heading names no position.
* A statement that explains nothing and names no position goes only when every passage it cites is
  from a section about other positions.
* A statement that explains nothing and names its position is left to the other checks.

The subject is what the statement itself names as the thing explained, else the positions of the
nearest statement before it that is still shown, else the positions asked about. Where the subject
comes from the statement before or from the question and holds more than one position, nobody can
tell which is meant: the explanation goes, whatever its passages. Which positions a section is about
says its heading (``passage_links.owners``). Both are heuristics over German text: they read words
and their places in the sentence, not its meaning.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

import change_evidence as ev
import passage_links
import product_evidence

# --- the words of an explanation ------------------------------------------------------------------

# Where a subordinate «da» or «denn» can begin; «ist da» and «es sei denn» explain nothing.
_OPENS = r"(?:(?<=^)|(?<=[.:;,(«–-]\s)|(?<=[(«])|(?<=\bund\s)|(?<=\boder\s)|(?<=\baber\s))"
_MARKS = re.compile(
    r"\b(?P<therefore>deshalb|daher|darum|deswegen|weshalb|weswegen|folglich"
    r"|aus\s+dies(?:em\s+Grund|en\s+Gründen))\b"
    r"|\b(?P<because_of>wegen|aufgrund|auf\s+Grund|infolge)\b"
    r"|\b(?P<because>weil)\b|" + _OPENS + r"(?P<since>da|denn)\b"
    r"|\b(?P<argues>begründe(?:t|n|nd|te|ten|ter|tes|tem)?)\b"
    r"|\b(?P<reason>Begründung(?:en)?|Grund|Gründen?|Ursachen?)\b"
    r"|\b(?P<points>Argument(?:e|en|s|ation)?|dafür|dies\s+geschieht|zurückzuführen)\b",
    re.IGNORECASE,
)
# The phrase of a reason that says what it is the reason of: «die Begründung für die Erhöhung der
# Position 1368.00 ist», «begründet wird diese Erhöhung von 1368.00 damit».
_STOP = r"[,;:]|\.(?:\s|$)|$"
_WHOSE = {
    "reason": re.compile(
        r"\s+(?:für|der|des|zu|zur|zum)\b.*?(?=\s+(?:ist|sind|war|waren|besteht|bestehen|lautet"
        rf"|lauten|liegt|liegen)\b|{_STOP})",
        re.IGNORECASE,
    ),
    "argues": re.compile(rf".*?(?=\b(?:damit|so|mit|durch|wie)\b|{_STOP})", re.IGNORECASE),
}
# The finite verb a main clause starts with behind a fronted «Weil ...,» or «Wegen ...»: what
# follows is the thing explained.
_VERB = (
    r"(?:wird|werden|wurden?|ist|sind|war|waren|hat|haben|hatten?|bleibt|bleiben|blieb|sinkt|sinken"
    r"|sank|steigt|steigen|stieg|kann|können|konnten?|soll|sollen|sollten?|muss|müssen|mussten?|darf"
    r"|dürfen|gilt|gelten|galt|trifft|treffen|zahlt|zahlen|entrichtet|erfolgt|erfolgen|entfällt"
    r"|erhöht|reduziert|senkt|beantragte?|beträgt|lässt|passt|gleicht|liegt|besteht|braucht"
    r"|erscheint|scheint|hält|führt|nimmt|fällt|tritt|treten|steht|stehen|ändert|ändern)\b"
)
_MAIN = {
    "because": re.compile(rf",\s+(?={_VERB})"),
    "since": re.compile(rf",\s+(?={_VERB})"),
    "because_of": re.compile(rf"\s+(?={_VERB})"),
}
# A sentence ends at a closing mark before a capital, but not at the period of a day («per 1. Juli»);
# a position number may end one («... für 4700.00. Weil ...»). Inside a sentence a colon before a
# capital separates a label from what it announces.
_SENTENCE = re.compile(
    r";\s*|(?<![^\d.]\d\.)(?<![^\d.]\d\d\.)(?<!^\d\.)(?<!^\d\d\.)(?<=[.!?])\s+(?=[A-ZÄÖÜ«(])"
)
_LABEL = re.compile(r":\s+(?=[A-ZÄÖÜ«(])")
# a position with the name the commentary gives it: 4700.00 «Auftragstaxe»
_NAMED = re.compile(rf"({ev.CODE.pattern})\s*«\s*([^»]+?)\s*»")

FOREIGN_REASON, UNCLEAR_REASON = "foreign_reason", "unclear_reason"
FOREIGN_SECTION = "foreign_section"

Span = tuple[int, int]
Named = tuple[int, int, str]  # where a text names a position, and which


@dataclass(frozen=True)
class Read:
    """One statement: whether it explains, and whose. ``own`` holds, for each explanation in it, the
    positions it names as the thing explained (none: the statements before it say it); ``lends`` the
    positions the statements after it may refer to: of an explanation what it explains and what it
    names behind it, of any other statement every position it names. ``named`` is every position it
    names outside its explanations."""

    explains: bool
    own: tuple[frozenset[str], ...]
    lends: frozenset[str]
    named: frozenset[str]


@dataclass(frozen=True)
class Held:
    """Why a statement is withheld, and what that was read from."""

    cause: str
    subject: tuple[str, ...]
    sections: Mapping[str, list[str] | None] = field(default_factory=dict)


# --- one statement ----------------------------------------------------------------------------------


def names(records: Mapping[str, Mapping]) -> dict[str, str]:
    """The short names the commentary itself gives to positions, with their numbers: a statement may
    name a position the question does not select, and its brief is not at hand."""
    out: dict[str, str] = {}
    for record in records.values():
        for code, name in _NAMED.findall(record["text"]):
            if 6 <= len(name) <= product_evidence.SHORT_DESIGNATION:
                out.setdefault(name, code)
    return out


def _positions(
    text: str, selected: Sequence[Mapping], known: Mapping[str, str]
) -> tuple[Named, ...]:
    found = {(a, b, p["bag_code"]) for a, b, p in product_evidence._subjects(text, selected)}
    for name, code in known.items():
        pattern = rf"\b{re.escape(name)}"
        found |= {(m.start(), m.end(), code) for m in re.finditer(pattern, text, re.IGNORECASE)}
    return tuple(sorted(found))


def _cut(text: str, at: re.Pattern, within: Span) -> list[Span]:
    ends = [m.end() for m in at.finditer(text, *within)]
    starts = [within[0], *ends]
    return [(a, b) for a, b in zip(starts, [*ends, within[1]], strict=True) if b > a]


def _around(spans: Sequence[Span], at: int) -> Span:
    return next(s for s in spans if s[0] <= at < s[1])


def read(text: str, selected: Sequence[Mapping], known: Mapping[str, str]) -> Read:
    """What a statement explains. The words of its explanation do not count: «... weil die Argumente
    für die Reduktion der Auftragstaxe nicht zutreffen» is about another position than the
    Auftragstaxe."""
    named = _positions(text, selected, known)
    sentences = _cut(text, _SENTENCE, (0, len(text)))
    parts = [p for s in sentences for p in _cut(text, _LABEL, s)]
    marks, explanations = [], []  # the words of a reason, and the stretches that give it
    for mark in _MARKS.finditer(text):
        if any(a <= mark.start() < b for a, b in explanations):
            continue  # a reason inside the reason: «Begründung: ..., weil ...»
        end = _around(sentences, mark.start())[1]
        phrase, given = _reach(text, mark, _around(parts, mark.start()), end)
        marks.append((mark, phrase))
        explanations += [given] if given else []
    if not marks:
        every = frozenset(code for *_, code in named)
        return Read(False, (), every, every)

    free = [n for n in named if not any(a <= n[0] < b for a, b in explanations)]

    def inside(*span: int) -> frozenset[str]:
        return frozenset(code for a, _, code in free if span[0] <= a < span[1])

    def whose(mark: re.Match, phrase: Span | None) -> frozenset[str]:
        part, end = _around(parts, mark.start()), _around(sentences, mark.start())[1]
        looked = [phrase] if phrase else []
        if mark["argues"]:  # «X begründet das EDI mit ...»: what stands before the verb is explained
            looked.insert(0, (part[0], mark.start()))
        if mark["therefore"]:  # the consequence is the thing explained, and it stands behind it
            clause = max(text.rfind(c, part[0], mark.start()) for c in ",;:") + 1
            looked.append((max(clause, part[0]), end))
        looked.append((part[0], end))
        looked += [p for p in reversed(parts) if p[1] <= part[0]]
        return next((found for span in looked if (found := inside(*span))), frozenset())

    own = tuple(dict.fromkeys(whose(mark, phrase) for mark, phrase in marks))
    behind = inside(_around(sentences, marks[-1][0].start())[1], len(text))
    return Read(True, own, behind.union(*own), frozenset(code for *_, code in free))


def _reach(text: str, mark: re.Match, part: Span, end: int) -> tuple[Span | None, Span | None]:
    """Of one word of a reason: the phrase that says whose reason it is, and the stretch that gives
    it. A noun or a verb gives it to the end of its sentence, behind its phrase; «weil» and «wegen»
    up to the main clause when they open the sentence; «deshalb» refers to what stands before it."""
    kind = mark.lastgroup
    if kind == "therefore":
        return None, None
    if kind in _WHOSE:
        phrase = _WHOSE[kind].match(text, mark.end(), end)
        start = phrase.end() if phrase else mark.end()
        return (mark.end(), start), (start, end)
    if kind in _MAIN and not text[part[0] : mark.start()].strip(" «(–-"):
        main = _MAIN[kind].search(text, mark.end(), end)
        return None, (mark.start(), main.end() if main else end)
    return None, (mark.start(), end)


# --- the statements in their order -----------------------------------------------------------------


def withheld(
    claims: Sequence[Mapping],
    rows: Sequence[Mapping],
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
) -> dict[int, Held]:
    """The released statements that do not stand where they belong, by index. ``rows`` are the gate's
    decisions after every other check; ``records`` the complete passages of the editions. What is
    withheld, here or before, lends no subject: a reader does not see it."""
    selected = frozenset(p["bag_code"] for p in positions)
    known = names(records)
    before: frozenset[str] = frozenset()  # the positions of the nearest shown statement with any
    out: dict[int, Held] = {}
    for row in rows:
        if row["where"] != "claims" or not row["released"]:
            continue
        claim = claims[row["index"]]
        one = read(claim["text"], positions, known)
        if row["confirmed_by"] == "brief":  # the code holds it against the position's own record
            before = frozenset(row["brief"]["positions"]) or one.lends or before
            continue
        held = _judged(one, before or selected, claim["citations"], positions, known, records)
        if held:
            out[row["index"]] = held
        else:
            before = one.lends or before
    return out


def _judged(  # noqa: PLR0913 - one statement, its subject and what its passages are about
    one: Read,
    lent: frozenset[str],
    citations: Sequence[str],
    positions: Sequence[Mapping],
    known: Mapping[str, str],
    records: Mapping[str, Mapping],
) -> Held | None:
    sections = {pid: passage_links.owners(pid, records) for pid in citations}
    shown = {pid: None if of is None else sorted(of) for pid, of in sections.items()}
    if not one.explains:
        if one.lends or not all(
            of and not of & lent and not _only_there(lent, pid, positions, known, records)
            for pid, of in sections.items()
        ):
            return None
        return Held(FOREIGN_SECTION, tuple(sorted(lent)), shown) if sections else None
    subjects = [own or lent for own in one.own]
    if len(lent) > 1 and not all(one.own):  # lent or asked about: which one nobody can tell
        return Held(UNCLEAR_REASON, tuple(sorted(frozenset().union(*subjects))), shown)
    # each position explained, and whether every section cited may explain it
    fits = [{code: _all_about(code, sections.values()) for code in of} for of in subjects]
    if None not in sections.values() and all(all(of.values()) for of in fits):
        return None
    # nobody can tell when a position the rule passed over could be the one explained
    others = one.named if all(one.own) else one.named | lent
    foreign = (
        None not in sections.values()
        and any(not any(of.values()) for of in fits)
        and not any(_all_about(code, sections.values()) for code in others)
    )
    subject = tuple(sorted(frozenset().union(*subjects)))
    return Held(FOREIGN_REASON if foreign else UNCLEAR_REASON, subject, shown)


def _all_about(code: str, sections: Iterable[frozenset[str] | None]) -> bool:
    return all(of is not None and (not of or code in of) for of in sections)


def _only_there(
    codes: frozenset[str],
    passage_id: str,
    positions: Sequence[Mapping],
    known: Mapping[str, str],
    records: Mapping[str, Mapping],
) -> bool:
    """Whether the cited section, headed by others, is the only one of its edition that treats one of
    ``codes``: July 2026 changes 1474.10 in the section headed 1779.00 and nowhere else."""

    def section(pid: str) -> tuple:
        return records[pid]["edition"], records[pid]["section"]

    edition, cited = section(passage_id)
    treats: dict[str, set[tuple]] = {}
    for pid, record in records.items():
        if record["edition"] == edition:
            for *_, code in _positions(record["text"], positions, known):
                if code in codes:
                    treats.setdefault(code, set()).add(section(pid))
    return any(of == {(edition, cited)} for of in treats.values())
