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
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace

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
UNCLEAR_SUBJECT = "unclear_subject"  # behind a veto 5f8424f did not give, with no position of its own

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
    rule: str = "answer-gate/5"  # the reading that withheld it: that one, «corrected» (#211) or «context»
    cycle: int = 1  # the round of withheld() it went in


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


# --- the corrected reading (#211): what each explanation explains, clause by clause ---------------

# a number of a position's form that the words beside it make an amount: «CHF 1368.00», «1368.00
# Schweizer Franken», «1368.00 TP» (the review of af1956e)
_AMOUNT_BEFORE = re.compile(r"(?:CHF|Fr\.|Franken)\s*$")
_AMOUNT_AFTER = re.compile(
    r"\s*(?:[A-ZÄÖÜ][a-zäöü]+\s+)?(?:CHF|Fr\.|Franken|Rappen|TP|Taxpunkten?|%|Prozent)(?!\w)"
)


def amount(text: str, start: int, end: int) -> bool:
    """Whether the number ``text[start:end]`` is an amount by the words beside it."""
    return bool(_AMOUNT_BEFORE.search(text, 0, start) or _AMOUNT_AFTER.match(text, end))


def _named(text: str, positions: Sequence[Mapping], known: Mapping[str, str]) -> frozenset[str]:
    """The positions a statement names as positions: by the commentary's name for it, or by its
    number where the words beside it do not make that an amount."""
    return frozenset(
        code
        for a, b, code in _positions(text, positions, known)
        if not (ev.CODE.fullmatch(text[a:b]) and amount(text, a, b))
    )


NEUTRAL_REASON = "Die Prüfung konnte die Begründung keiner Position sicher zuordnen"
NEUTRAL_SECTION = "Die Prüfung konnte die Aussage keiner Position sicher zuordnen"
CAUSES = (FOREIGN_REASON, UNCLEAR_REASON, FOREIGN_SECTION, UNCLEAR_SUBJECT)

# A clause that opens the sentence with one of these, or stands between commas, is not what the
# sentence explains, and a position it names may be the one a «dies» or «dafür» means.
_NOT_CAUSAL = (
    "während", "obwohl", "obgleich", "sobald", "nachdem", "wenn", "als", "indem", "sofern",
    "wobei", "wohingegen",
)  # fmt: skip
_CAUSAL = ("weil", "da")  # fronted, the clause is the reason itself
_ALSO_PREPOSITION = ("während", "als")  # a clause only where its verb ends it
_PRONOUN = r"(?:der|die|das|dem|den|deren|dessen|denen|welche[rsmn]?)\s+"
_RELATIVE = re.compile(_PRONOUN + r"(?=[a-zäöü\d«(])")
_RELATIVE_NOUN = re.compile(_PRONOUN + r"(?=[A-ZÄÖÜ])")  # «das Position 1368.00 erhöht»: by its verb
_FINITE = re.compile(_VERB)
# a finite verb that may stand at the end of a clause behind its participle: «erhöht wird»
_AUXILIARY = re.compile(
    r"(?:wird|werden|wurden?|ist|sind|war|waren|hat|haben|hatten?|kann|können|konnten?|soll|sollen"
    r"|sollten?|muss|müssen|mussten?|darf|dürfen)"
)
# what makes a stretch a predicate of its own: a finite verb, or a verb of giving a reason
_PREDICATE = re.compile(
    r"\b" + _VERB + r"|\bbegründe(?:t|n|te|ten)?\b|\b(?:nennt|nennen|kürzt|kürzen|erklärt)\b"
)
# where a predicate of its own may be coordinated: «1368.00 steigt ... und die Auftragstaxe sinkt»
_COORDINATOR = re.compile(r"\s+(?:und|oder|aber|sowie|sondern|doch)\s+")
_COMMA = re.compile(r",\s+")
_EVIDENCE_CLAUSE = ("dass", "weil", "da", "denn", "um")
# what a reason is given with: a phrase of evidence, never the thing explained
_WITH = re.compile(r"\b(?:mit|durch|anhand|mittels|unter\s+Verweis\s+auf)\b", re.IGNORECASE)
_AND = re.compile(r"\s+(?:und|sowie|oder)\s+|,\s+")
# «Mehraufwand die ...», «Mehraufwand eine ...», «bei 1368.00 die ...»: an accusative object begins
_OBJECT = re.compile(
    r"(?:\b[A-ZÄÖÜ][\w-]*|\d+\.\d+)\s+(?=(?:die|den|das|diese[ns]?|eine[nmrs]?|ein)\s)"
)
_CORRELATE = re.compile(r"\b(?:damit|dadurch|so|wie)\b", re.IGNORECASE)
_COORDINATED = re.compile(r"\b(?:und|sowie|oder)\s+$")
_REASON_WHOSE = re.compile(
    r"\s+(?:für|der|des|zu|zur|zum|gegen)\b.*?(?=\s+(?:ist|sind|war|waren|besteht|bestehen|lautet"
    r"|lauten|liegt|liegen|trifft|treffen)\b|[,;:]|\.(?:\s|$)|$)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Explanation:
    """One explanation of a statement: the positions it names as the thing explained (``subject``,
    None where it names none and an earlier statement must say it), the positions its part names only
    in a clause that is not the explained one (``aside``), whether it is a «Begründung», whether it
    stands in such a clause itself («Obwohl 4700.00 wegen der Reform sinkt, ...»), and whether it
    stands in the statement's first sentence: only there does a missing subject reach back to the
    statement before it, a later one first means what its own statement said."""

    subject: frozenset[str] | None
    aside: frozenset[str]
    noun: bool
    subordinate: bool = False
    first: bool = True


@dataclass(frozen=True)
class Resolved:
    """The corrected reading of one statement: each explanation in it, and every position it names."""

    explanations: tuple[Explanation, ...]
    named: frozenset[str]


def _verb_final(text: str, span: Span) -> bool:
    """A clause whose finite verb ends it («während ... steigt», «während ... erhöht wird»), not a
    phrase or a main clause."""
    words = re.findall(r"[^\W\d_]+", text[span[0] : span[1]])
    if len(words) < 2 or not words[-1][0].islower():
        return False
    inner = words[1:-1]
    if _AUXILIARY.fullmatch(words[-1]) and inner and inner[-1][0].islower():
        inner = inner[:-1]  # the participle or infinitive the finite verb follows
    return not any(_FINITE.fullmatch(w) for w in inner)


def _ends_in_verb(text: str, span: Span) -> bool:
    """A stretch whose last word is a finite verb: «das Position 1368.00 erhöht»."""
    words = re.findall(r"[^\W\d_]+", text[span[0] : span[1]])
    return bool(words) and _FINITE.fullmatch(words[-1]) is not None


def _units(text: str, part: Span, segments: Sequence[tuple[int, int, str]]) -> list[int]:
    """Where a predicate of its own begins in a part, behind its first: a main clause behind a comma
    that opens with «und», «oder», «aber» ..., and inside a clause a coordinated stretch with a verb
    of its own behind a stretch with one («1368.00 steigt wegen A und die Auftragstaxe sinkt»). A
    reason given in one never reaches into the next."""
    starts = []
    for i, (a, b, kind) in enumerate(segments):
        if i and kind == "main" and _COORDINATOR.match(" " + text[a:b]):
            starts.append(a)
        if kind != "main":
            continue
        cuts = [m.start() for m in _COORDINATOR.finditer(text, a, b)]
        for at, nxt in zip(cuts, [*cuts[1:], b], strict=False):
            left_from = max([a, *[c for c in starts if c < at]])
            if _PREDICATE.search(text, left_from, at) and _PREDICATE.search(text, at, nxt):
                starts.append(at)
    return sorted(set(starts))


def _segments(text: str, part: Span) -> list[tuple[int, int, str]]:
    """The comma-separated stretches of a part with their kind: «main», «sub» (a clause that is not
    the explained one), «rel» (a relative clause), «causal» (a fronted «weil» or «da» clause) or
    «given» (a «dass», «weil» or «da» clause behind: what a reason says, no clause of its own)."""
    spans = _cut(text, _COMMA, part)
    out = []
    for i, (a, b) in enumerate(spans):
        word = (re.match(r"[^\W\d_]+", text[a:b]) or [""])[0]
        kind = "main"
        if word.lower() in _CAUSAL and i == 0 and len(spans) > 1:
            kind = "causal"
        elif word.lower() in _NOT_CAUSAL and (i > 0 or len(spans) > 1):
            if word.lower() not in _ALSO_PREPOSITION or _verb_final(text, (a, b)):
                kind = "sub"
        elif i > 0 and (
            _RELATIVE.match(text, a) or (_RELATIVE_NOUN.match(text, a) and _ends_in_verb(text, (a, b)))
        ):
            kind = "rel"
        elif i > 0 and word.lower() in _EVIDENCE_CLAUSE:
            kind = "given"
        out.append((a, b, kind))
    return out


def resolve(text: str, selected: Sequence[Mapping], known: Mapping[str, str]) -> Resolved:
    """What each explanation of a statement explains, read clause by clause (#211). A position named
    only in a fronted or embedded subordinate clause, a relative clause, or a phrase the reason is
    given with («mit ...», «unter Verweis auf ...», «wegen ...») is not the thing explained. The
    shared reading of the attribution and of the reason shown for the code's foreign reason."""
    named = _positions(text, selected, known)
    sentences = _cut(text, _SENTENCE, (0, len(text)))
    parts = [p for s in sentences for p in _cut(text, _LABEL, s)]
    segments = {part: _segments(text, part) for part in parts}

    def codes(spans: Iterable[Span], gone: Sequence[Span] = ()) -> frozenset[str]:
        return frozenset(
            code
            for a, _, code in named
            if any(lo <= a < hi for lo, hi in spans) and not any(lo <= a < hi for lo, hi in gone)
        )

    units = {part: _units(text, part, segments[part]) for part in parts}
    marks, given = [], []  # and the stretches that give a reason: no mark of their own
    for mark in _MARKS.finditer(text):
        if any(a <= mark.start() < b for a, b in given):
            continue
        part, end = _around(parts, mark.start()), _around(sentences, mark.start())[1]
        own = next(s for s in segments[part] if s[0] <= mark.start() < s[1])
        stop = min([u for u in units[part] if u > mark.start()], default=None)
        evidence = [
            (a, min(b, stop)) if stop is not None and a < stop else (a, b)
            for a, b in _evidence(text, mark, part, own, segments[part], end)
            if stop is None or a < stop
        ]
        given += [e for e in evidence if e[0] >= mark.start()]
        marks.append((mark, part, own, evidence))

    explanations = []
    for mark, part, own, evidence in marks:
        mains = [(a, b) for a, b, k in segments[part] if k == "main"]
        if own[2] in ("sub", "rel"):
            scope = [own[:2]]
        elif own[2] == "given":  # «..., dass 1368.00 erhöht wird, weil ...»: what it stands behind
            scope = [(a, b) for a, b, k in segments[part] if b <= own[1] and k in ("main", "given")]
        else:
            scope = mains
        removed = [
            (a, b)
            for a, b, k in segments[part]
            if k != "main" and (a, b, k) != own and (a, b) not in scope
        ]
        since = max([u for u in units[part] if u <= mark.start()], default=part[0])
        subject = _explained(text, mark, own, scope, mains, codes, [*removed, *evidence], since)
        if not subject:  # an earlier part of the statement may say it, outside what gives a reason
            for earlier in reversed([p for p in parts if p[1] <= part[0]]):
                subject = codes([(a, b) for a, b, k in segments[earlier] if k == "main"], given)
                if subject:
                    break
        aside = codes(  # a fronted «weil» clause too: what it names is not what «dies» means
            [
                (a, b)
                for a, b, k in segments[part]
                if k in ("sub", "rel", "causal") and (a, b, k) != own
            ]
        )
        noun = mark.group(0).lower().startswith("begründung")
        first = part[0] < sentences[0][1]
        explanations.append(
            Explanation(subject or None, aside, noun, own[2] in ("sub", "rel"), first)
        )
    return Resolved(tuple(explanations), frozenset(code for *_, code in named))


def _with(text: str, mark: re.Match, part: Span) -> list[Span]:
    """The phrases a reason is given with: one before the verb ends at it, one behind ends before a
    coordinated or an accusative object or at a comma."""
    found = []
    for m in _WITH.finditer(text, part[0], part[1]):
        end = mark.start() if m.start() < mark.start() else part[1]
        stops = [s.start() for s in _AND.finditer(text, m.end(), end)]
        stops += [s.end() - 1 for s in _OBJECT.finditer(text, m.end(), end)]
        found.append((m.start(), min([end, *stops])))
    return found


def _evidence(  # noqa: PLR0913 - one mark, its part and clause, and where its sentence ends
    text: str,
    mark: re.Match,
    part: Span,
    own: tuple[int, int, str],
    segments: Sequence[tuple],
    end: int,
) -> list[Span]:
    """The stretches that give the reason of ``mark``: no position in them is the thing explained.
    «Argumente», «zurückzuführen» and «dies geschieht» give it to the end of their sentence, as in
    answer-gate/5: «die Argumente für die Reduktion der Auftragstaxe treffen nicht zu» explains
    another position than the Auftragstaxe."""
    kind, (sa, sb, where) = mark.lastgroup, own
    behind = [(a, b) for a, b, k in segments if a >= sb and k == "given"]
    if kind == "points" and not _ahead(text, mark, sa):
        return [(mark.start(), end)]
    if kind == "argues":
        found = _with(text, mark, part)
        correlate = _CORRELATE.search(text, mark.end(), sb)
        return found + ([(correlate.start(), sb)] if correlate else []) + behind
    if kind == "reason":
        whose = _REASON_WHOSE.match(text, mark.end(), part[1])
        return [*_with(text, mark, part), (whose.end() if whose else mark.end(), part[1])]
    if kind in ("because", "since"):
        return [(sa, sb)] if where == "causal" else [(mark.start(), part[1])]
    if kind == "because_of":
        if not text[sa : mark.start()].strip(" «(–-"):  # fronted: up to the verb of what it explains
            main = _MAIN["because_of"].search(text, mark.end(), sb)
            return [(mark.start(), main.end() if main else sb)]
        return [(mark.start(), sb)]  # never beyond its own clause
    return []


def _ahead(text: str, mark: re.Match, start: int) -> bool:
    """A «dafür» that opens its clause («Dafür kürzt das EDI die Auftragstaxe»): what it explains
    stands behind it. Elsewhere («Grundlage dafür sind ...», «führt dafür ... an») it refers back,
    and what follows gives the reason, as answer-gate/5 reads it."""
    return mark.group(0).lower() == "dafür" and not text[start : mark.start()].strip(" «(–-")


def _explained(  # noqa: PLR0913 - one mark, its clause and what positions are read from
    text: str,
    mark: re.Match,
    own: tuple[int, int, str],
    scope: Sequence[Span],
    mains: Sequence[Span],
    codes,
    gone: Sequence[Span],
    since: int = 0,
) -> frozenset[str]:
    """The positions ``mark`` names as the thing explained, or none. ``since``: where the predicate
    of ``mark`` begins; a predicate coordinated before it explains nothing of its."""
    kind, (sa, sb, where) = mark.lastgroup, own

    def before(spans: Sequence[Span]) -> list[Span]:
        return [(a, min(b, mark.start())) for a, b in spans if a < mark.start()]

    if kind == "argues":  # every object it explains: the one before the verb and those behind it
        front = [] if _COORDINATED.search(text, sa, mark.start()) else before(scope)
        front = [(max(a, since), b) for a, b in front if b > since]
        behind = [(max(a, mark.end()), b) for a, b in scope if b > mark.end()]
        return codes(front, gone) | codes(behind, gone)
    if kind == "reason":
        whose = _REASON_WHOSE.match(text, mark.end(), sb)
        if whose and whose.end() > mark.end():
            return codes([(mark.end(), whose.end())], [g for g in gone if g[0] < mark.start()])
        return codes(before(scope), gone)
    if kind in ("because", "since"):
        return codes(mains, gone) if where == "causal" else codes(before(scope), gone)
    if kind == "because_of":
        return codes(scope, gone)
    if kind == "points" and not _ahead(text, mark, sa):  # «Argumente», «Grundlage dafür sind ...»
        return codes(before(scope), gone)
    # «deshalb», «dafür», «dies geschieht»: the consequence in its own clause, else in its part
    return codes([(sa, sb)], gone) or codes(scope, gone)


# --- the statements in their order -----------------------------------------------------------------


def withheld(
    claims: Sequence[Mapping],
    rows: Sequence[Mapping],
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
) -> dict[int, Held]:
    """The released statements that do not stand where they belong, by index. ``rows`` are the gate's
    decisions after every other check; ``records`` the complete passages of the editions. What is
    withheld, here or before, lends no subject: a reader does not see it.

    It only withholds (#211). The reading of answer-gate/5 goes first, unchanged; then the corrected
    reading over what it left; then the statements that a veto answer-gate/5 did not give leaves
    without their position (``_unanchored``); then all three again over what is still shown, until a
    whole round withholds nothing more: a statement withheld here can change what a later «dafür»
    refers to. At most one round per released statement and one more, and no model is called."""
    known = names(records)
    out: dict[int, Held] = {}
    first: frozenset[int] | None = None  # what answer-gate/5 alone withholds, as 5f8424f did
    rounds = sum(r["where"] == "claims" and r["released"] for r in rows) + 1
    for cycle in range(1, rounds + 1):
        found = {
            k: replace(h, cycle=cycle)
            for k, h in _today(claims, _hidden(rows, out), positions, known, records).items()
        }
        first = frozenset(found) if first is None else first
        later = _corrected(claims, _hidden(rows, out | found), rows, positions, known, records)
        found |= {k: replace(h, cycle=cycle) for k, h in later.items()}
        behind = _unanchored(claims, rows, out | found, first, positions, known, records)
        found |= {k: replace(h, cycle=cycle) for k, h in behind.items()}
        if not found:
            break
        out |= found
    return out


def _hidden(rows: Sequence[Mapping], held: Mapping[int, Held]) -> list[Mapping]:
    """The rows with the ones ``held`` withheld as not released."""
    return [
        r | {"released": False} if r["where"] == "claims" and r["index"] in held else r for r in rows
    ]


def _lent(row: Mapping, one: Read, before: frozenset[str]) -> frozenset[str]:
    """What a shown statement lends the ones after it."""
    if row["confirmed_by"] == "brief":  # the code holds it against the position's own record
        return frozenset(row["brief"]["positions"]) or one.lends or before
    return one.lends or before


def _today(
    claims: Sequence[Mapping],
    rows: Sequence[Mapping],
    positions: Sequence[Mapping],
    known: Mapping[str, str],
    records: Mapping[str, Mapping],
) -> dict[int, Held]:
    """The reading of answer-gate/5 over the statements still shown."""
    selected = frozenset(p["bag_code"] for p in positions)
    before: frozenset[str] = frozenset()  # the positions of the nearest shown statement with any
    out: dict[int, Held] = {}
    for row in rows:
        if row["where"] != "claims" or not row["released"]:
            continue
        claim = claims[row["index"]]
        one = read(claim["text"], positions, known)
        if row["confirmed_by"] == "brief":
            before = _lent(row, one, before)
            continue
        held = _judged(one, before or selected, claim["citations"], positions, known, records)
        if held:
            out[row["index"]] = held
        else:
            before = _lent(row, one, before)
    return out


def _corrected(  # noqa: PLR0913 - the shown rows, all rows, and what they are read against
    claims: Sequence[Mapping],
    rows: Sequence[Mapping],
    every: Sequence[Mapping],
    positions: Sequence[Mapping],
    known: Mapping[str, str],
    records: Mapping[str, Mapping],
) -> dict[int, Held]:
    """The corrected reading over the statements still shown: an explanation goes where its subject,
    read clause by clause, is not what its sections are about, or where nobody can tell its subject."""
    selected = frozenset(p["bag_code"] for p in positions)
    shown = {r["index"] for r in rows if r["where"] == "claims" and r["released"]}
    before: frozenset[str] = frozenset()
    out: dict[int, Held] = {}
    for row in rows:
        if row["where"] != "claims" or not row["released"]:
            continue
        claim = claims[row["index"]]
        one = read(claim["text"], positions, known)
        if row["confirmed_by"] != "brief":
            held = _resolved(
                resolve(claim["text"], positions, known),
                before or selected,
                _behind_hidden(claims, every, shown, row["index"], positions, known),
                claim["citations"],
                records,
            )
            if held:
                out[row["index"]] = held
                continue
        before = _lent(row, one, before)
    return out


def _unanchored(  # noqa: PLR0913 - the answer, what is withheld, and what answer-gate/5 withheld
    claims: Sequence[Mapping],
    rows: Sequence[Mapping],
    held: Collection[int],
    first: Collection[int],
    positions: Sequence[Mapping],
    known: Mapping[str, str],
    records: Mapping[str, Mapping],
) -> dict[int, Held]:
    """The shown statements a reader now takes for the wrong position (the review of 5e25b29): behind
    a statement withheld here that answer-gate/5 showed, each one that names no position of its own,
    until a shown one names one. On 5f8424f the withheld statement gave them their position; now the
    reader reads them with the one before it: «Sie wird um CHF 5 gekürzt.» behind the rise of 1368.00.
    An amount of a position's form («1368.00 Schweizer Franken») names none. What the code confirmed
    against a position's record stays. Behind a veto of answer-gate/5 nothing more goes: 5f8424f
    showed the same."""
    selected = frozenset(p["bag_code"] for p in positions)
    before: frozenset[str] = frozenset()
    behind_new = False  # behind a veto 5f8424f did not give, with no position named since
    out: dict[int, Held] = {}
    for row in rows:
        if row["where"] != "claims" or not row["released"]:
            continue
        index, claim = row["index"], claims[row["index"]]
        if index in held:
            behind_new |= index not in first
            continue
        one = read(claim["text"], positions, known)
        if one.lends & _named(claim["text"], positions, known):  # its own position: what follows reads it
            behind_new = False
        elif behind_new and row["confirmed_by"] != "brief":
            sections = {pid: passage_links.owners(pid, records) for pid in claim["citations"]}
            shown = {pid: None if of is None else sorted(of) for pid, of in sections.items()}
            out[index] = Held(UNCLEAR_SUBJECT, tuple(sorted(before or selected)), shown, rule="context")
            continue
        before = _lent(row, one, before)
    return out


def _behind_hidden(  # noqa: PLR0913 - the answer, what is shown, and where to look
    claims: Sequence[Mapping],
    rows: Sequence[Mapping],
    shown: Collection[int],
    index: int,
    positions: Sequence[Mapping],
    known: Mapping[str, str],
) -> frozenset[str] | None:
    """What the nearest statement before ``index`` that names a position names, when a reader does
    not see it: a «dafür» may mean it, and the reader is shown another. None when the nearest one is
    shown; a shown statement that names no position lends nothing and is passed."""
    for row in reversed([r for r in rows if r["where"] == "claims" and r["index"] < index]):
        text = claims[row["index"]]["text"]
        if row["index"] in shown:
            if _lent(row, read(text, positions, known), frozenset()):
                return None
            continue
        # what it may be read to refer to: as answer-gate/5 reads it, and what it explains by name
        explained = [e.subject for e in resolve(text, positions, known).explanations if e.subject]
        lends = read(text, positions, known).lends.union(*explained)
        if row["confirmed_by"] == "brief":
            lends = frozenset(row["brief"]["positions"]) or lends
        if lends:
            return lends
    return None


def _resolved(
    found: Resolved,
    lent: frozenset[str],
    hidden: frozenset[str] | None,
    citations: Sequence[str],
    records: Mapping[str, Mapping],
) -> Held | None:
    """The corrected reading's decision on one shown statement that explains (#211). Each explanation
    must hold on its own; one whose subject nobody can tell withholds the whole statement."""
    if not found.explanations:
        return None
    sections = {pid: passage_links.owners(pid, records) for pid in citations}
    shown = {pid: None if of is None else sorted(of) for pid, of in sections.items()}
    subjects, unclear = [], False
    for e in found.explanations:
        if e.subject is not None:
            subjects.append(e.subject)
            continue
        # borrowed: several candidates, a clause of its own sentence that names another position,
        # or, from the first sentence, a statement in between that the reader does not see and that
        # names another
        unclear |= len(lent) > 1 or bool(e.aside - lent)
        unclear |= e.first and bool(hidden and hidden - lent)
        subjects.append(lent)
    subject = tuple(sorted(frozenset().union(*subjects)))
    if unclear:
        return Held(UNCLEAR_REASON, subject, shown, rule="corrected")
    fits = [all(_all_about(code, sections.values()) for code in of) for of in subjects]
    if all(fits) and None not in sections.values():
        return None
    foreign = None not in sections.values() and any(
        not any(_all_about(code, sections.values()) for code in of)
        for of, ok in zip(subjects, fits, strict=True)
        if not ok
    )
    return Held(FOREIGN_REASON if foreign else UNCLEAR_REASON, subject, shown, rule="corrected")


def holds(  # noqa: PLR0913 - one withheld statement and the answer it is read in
    index: int,
    cause: str,
    whose: frozenset[str] | None,
    claims: Sequence[Mapping],
    rows: Sequence[Mapping],
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
) -> bool:
    """Whether the specific reason of an attribution's veto is true of the answer the reader is shown,
    read with the corrected reading: else the reason shown is the neutral one (#211). ``whose`` are
    the positions the veto read as explained: those product_evidence._foreign_reason read, or the
    subject the attribution kept. A reading that reads another subject, that cannot tell it, or
    whose sections are about it after all, leaves the reason unestablished."""
    if cause in (UNCLEAR_REASON, UNCLEAR_SUBJECT):
        return True  # its reason is the neutral one
    known, selected = names(records), frozenset(p["bag_code"] for p in positions)
    claim = claims[index]
    before: frozenset[str] = frozenset()
    for row in rows:
        if row["where"] == "claims" and row["index"] < index and row["released"]:
            before = _lent(row, read(claims[row["index"]]["text"], positions, known), before)
    lent = before or selected
    found = resolve(claim["text"], positions, known)
    sections = {pid: passage_links.owners(pid, records) for pid in claim["citations"]}
    if cause == FOREIGN_SECTION:
        return (
            (whose is None or whose == lent)
            and not found.named
            and bool(sections)
            and all(of and not of & lent for of in sections.values())
        )
    if cause == "citation_unrelated":
        nouns = [e for e in found.explanations if e.noun]
        return (
            bool(nouns)
            and nouns[0].subject == whose
            and not any(_all_about(code, sections.values()) for code in whose or ())
        )
    if None in sections.values() or not found.explanations:
        return False
    shown = {r["index"] for r in rows if r["where"] == "claims" and r["released"]}
    hidden = _behind_hidden(claims, rows, shown, index, positions, known)
    if any(
        e.subject is None
        and (len(lent) > 1 or e.aside - lent or (e.first and hidden and hidden - lent))
        for e in found.explanations
    ):
        return False
    if whose is not None and frozenset().union(*(e.subject or lent for e in found.explanations)) != whose:
        return False
    # the reason says what the sentence explains: an explanation inside a clause aside does not count
    return any(
        not any(_all_about(code, sections.values()) for code in (e.subject or lent))
        for e in found.explanations
        if not e.subordinate
    )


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
