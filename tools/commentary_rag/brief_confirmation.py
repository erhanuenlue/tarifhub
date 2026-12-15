"""The code's own confirmation of a claim that only repeats facts the brief verified (issue #182).

The judges of ``claim_verifier`` are told not to judge figures and dates; the checks of
``product_evidence`` withhold a wrong one but confirm nothing. So a true "4700.00 sinkt von 21.6 TP
auf 16.6 TP" could stay unconfirmed although the brief checked exactly this against the official
amendment. ``confirm`` closes that gap, and nothing else.

How it reads a claim: from left to right, as a sequence of facts the brief knows (a tax-point step,
its difference, an effective date, an edition, a position) and words of one short closed list
(``WORDS``). A character that is neither refuses the whole claim, so a reason, a purpose, a
negation, an amount in CHF or a remark about a passage never rides along with a verified step. The
facts are then bound to the positions of their own clause and compared with the brief; a step binds
to every position its clause names, and a wrong direction, date or difference refuses.

Every position involved needs an officially confirmed change: each official check of the brief
(amendment and lists) confirmed, its coverage without a conflict or an open point, and an amendment
page to open. A refusal is no verdict on the claim: it only means the code does not confirm it, and
the judges decide as before.

Not confirmed by design: a change of a position's text. The brief's official check compares the tax
points the amendment prints, not its wording, so the code has nothing official to hold a text
against.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import product_evidence as pe

VERSION = "brief-confirmation/2"  # recorded with every source check

# The closed list: what a word may do in a confirmed claim. A word belongs here only when a test in
# test_brief_confirmation shows it cannot carry a false fact: a direction is compared with the
# step, a change word needs a change of the brief, "unverändert" needs kept tax points, a validity
# word needs a verified date, and the rest (None) only joins them.
DOWN, UP, CHANGE, KEPT, STAYS, VALID, TARIFF, AUXILIARY = (
    "down", "up", "change", "kept", "stays", "valid", "tariff", "auxiliary",
)  # fmt: skip
WORDS: dict[str, str | None] = {
    **dict.fromkeys(
        "reduziert gesenkt gekürzt verringert sinkt sinken sank sanken reduktion senkung "
        "kürzung".split(),
        DOWN,
    ),
    **dict.fromkeys(
        "erhöht angehoben steigt steigen stieg stiegen erhöhung anhebung".split(), UP
    ),
    **dict.fromkeys("änderung änderungen geändert ändert ändern angepasst anpassung".split(), CHANGE),
    "unverändert": KEPT,
    **dict.fromkeys("bleibt bleiben blieb blieben".split(), STAYS),
    **dict.fromkeys("kraft gültig gilt gelten tritt treten trat traten".split(), VALID),
    **dict.fromkeys("tarif tarifs tarife taxpunkt taxpunkte taxpunkten tp".split(), TARIFF),
    **dict.fromkeys("wird werden wurde wurden worden".split(), AUXILIARY),
    **dict.fromkeys("der die das dem den des".split()),
    **dict.fromkeys("für von bei in und sowie zur position positionen".split()),
}
SIGN = {DOWN: -1, UP: 1}
VERBS = frozenset("sinkt sinken sank sanken steigt steigen stieg stiegen gilt gelten tritt".split())

_N = r"(?<![\d.,])\d+(?:[.,]\d+)?(?![\d]|[.,]\d)"
_TP = rf"(?:\s*{pe.UNIT}(?:\s*\(TP\))?(?!\w))"
_MONTH = "|".join(pe.MONTHS)
_DAY = (
    rf"(?:(\d{{1,2}})\.\s*({_MONTH})\s+(\d{{4}})|(\d{{1,2}})\.(\d{{1,2}})\.(\d{{4}})"
    r"|(\d{4})-(\d{2})-(\d{2}))(?![\d/])"
)
_EDITION = r"(?:\s+(?:der|zur)\s+Ausgabe\s+(\d{4}-\d{2}-\d{2})(?![\d/]))"


def _rule(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


STEP = (_rule(rf"von\s+({_N}){_TP}?\s+auf\s+({_N}){_TP}?"), _rule(rf"({_N}){_TP}?\s*(?:→|->)\s*({_N}){_TP}?"))
DIFFERENCE = _rule(rf"um\s+({_N}){_TP}")
DATE = _rule(rf"(?:per|ab|zum|am|seit)\s+(?:dem\s+)?{_DAY}")
ATTRIBUTION = _rule(rf"(?:laut|gemäss|gemäß)\s+(?:dem\s+)?Kommentar{_EDITION}?")
EDITION = _rule(r"Ausgabe\s+(\d{4}-\d{2}-\d{2})(?![\d/])")
NUMBER = re.compile(rf"{pe.CODE.pattern}(?![\d]|[.,]\d)")
WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
ABBREVIATED = re.compile(r"Pos\.(?=\s)")
CUT = re.compile(r"(?:\s*,)?\s*(?:\.\.\.|…)")  # how a claim marks a shortened designation
MARKS = frozenset(",:()«»„“”\"")
SENTENCE_MARKS = frozenset(".;")
JOINTS = frozenset((",", "und", "sowie"))
ARTICLES = frozenset("der die das dem den des position positionen pos.".split())


@dataclass(frozen=True)
class Confirmation:
    """The outcome for one claim: the positions it is confirmed for, their amendment anchors and
    the designations as the claim writes them, or, when false, the word (or the fact) it stopped
    at and why."""

    positions: tuple[str, ...] = ()
    anchors: tuple[Mapping, ...] = ()
    names: tuple[str, ...] = ()
    word: str | None = None
    why: str | None = None

    def __bool__(self) -> bool:
        return self.why is None


class _Refused(Exception):
    """The claim is not confirmed: at which word, and why."""

    def __init__(self, word: str, why: str) -> None:
        super().__init__(why)
        self.word, self.why = word, why


@dataclass(frozen=True)
class _Token:
    kind: str  # step, difference, date, attribution, edition, number, name, mark, word
    text: str
    value: object = None


def _iso(groups: Sequence[str | None]) -> str:
    """The ISO date of the groups of ``_DAY``."""
    if groups[0]:
        day, month, year = groups[0], pe.MONTHS.index(groups[1].lower()) + 1, groups[2]
    elif groups[3]:
        day, month, year = groups[3:6]
    else:
        year, month, day = groups[6:9]
    return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"


def _designation(text: str, at: int, positions: Sequence[Mapping]) -> tuple[int, frozenset] | None:
    """The longest start of a selected designation that stands at ``at`` (whole words, the first
    of six letters or more): where it ends, and every position whose designation starts so."""
    best, owners = 0, set()
    for p in positions:
        words = (p.get("designation") or "").split()
        if not words or len(words[0].strip(",;")) < 6:
            continue
        pattern = ""
        for n, word in enumerate(words):
            pattern += (r"\s+" if n else "") + re.escape(word.rstrip(",;"))
            m = re.compile(pattern + r"(?![\w-])", re.IGNORECASE).match(text, at)
            if not m:
                break
            if m.end() > best:
                best, owners = m.end(), set()
            if m.end() == best:
                owners.add(p["bag_code"])
            pattern += re.escape(word[len(word.rstrip(",;")) :])
    if not owners:
        return None
    cut = CUT.match(text, best)
    return (cut.end() if cut else best), frozenset(owners)


def _read(text: str, positions: Sequence[Mapping]) -> list[_Token]:
    """The claim as tokens; the first thing that is neither a fact's form nor a listed word
    refuses."""
    tokens: list[_Token] = []
    at = 0

    def take(kind: str, end: int, value: object = None) -> None:
        nonlocal at
        tokens.append(_Token(kind, text[at:end], value))
        at = end

    while at < len(text):
        if text[at].isspace():
            at += 1
            continue
        step = next((m for rule in STEP if (m := rule.match(text, at))), None)
        if step:
            take("step", step.end(), (pe._decimal(step[1]), pe._decimal(step[2])))
        elif m := DIFFERENCE.match(text, at):
            take("difference", m.end(), pe._decimal(m[1]))
        elif m := DATE.match(text, at):
            take("date", m.end(), _iso(m.groups()))
        elif m := ATTRIBUTION.match(text, at):
            take("attribution", m.end(), m[1])
        elif m := EDITION.match(text, at):
            take("edition", m.end(), m[1])
        elif m := NUMBER.match(text, at):
            if m[0] not in {p["bag_code"] for p in positions}:
                raise _Refused(m[0], "not a selected position")
            take("number", m.end(), m[0])
        elif found := _designation(text, at, positions):
            take("name", found[0], found[1])
        elif m := ABBREVIATED.match(text, at):
            take("word", m.end())
        elif m := WORD.match(text, at):
            if m[0].lower() not in WORDS:
                raise _Refused(m[0], "not a word the code can confirm")
            take("word", m.end(), WORDS[m[0].lower()])
        elif text[at] in MARKS | SENTENCE_MARKS:
            take("mark", at + 1)
        else:
            end = re.compile(r"\S+").match(text, at).end()
            raise _Refused(text[at:end], "not a fact of the brief")
    return tokens


def _sentences(tokens: Sequence[_Token]) -> list[list[_Token]]:
    """The claim's sentences: a full stop or a semicolon ends one."""
    out: list[list[_Token]] = [[]]
    for token in tokens:
        if token.kind == "mark" and token.text in SENTENCE_MARKS:
            out.append([])
        else:
            out[-1].append(token)
    return [s for s in out if s]


def _clauses(sentence: list[_Token]) -> list[list[_Token]]:
    """One clause per tax-point step. Between two steps exactly one comma, "und" or "sowie" may
    stand: with none or several, which step a word belongs to is open."""
    steps = [n for n, t in enumerate(sentence) if t.kind == "step"]
    cuts = [0]
    for a, b in zip(steps, steps[1:]):
        joints = [
            n for n in range(a + 1, b) if sentence[n].text.lower() in (",", "und", "sowie")
        ]
        if len(joints) != 1:
            raise _Refused(sentence[b].text, "which position the step belongs to is open")
        cuts.append(joints[0])
    return [sentence[a:b] for a, b in zip(cuts, [*cuts[1:], len(sentence)])]


def _unrelated(sentence: Sequence[_Token]) -> None:
    """Refuse a relation the brief does not state: "4700.00 wird in 1368.00 geändert". Two
    positions stand side by side only as a list ("4700.00 und 1368.00"), a position and its
    designation only next to each other, and "in", "von" and "zur" only in "in Kraft" and after a
    noun ("die Änderung von 4700.00") or, for "zur", at the start of a sentence with a step."""
    solid = [t for t in sentence if not (t.kind == "mark" and t.text != ",")]
    for before, t, after in zip([None, *solid], solid, [*solid[1:], None]):
        word = t.text.lower() if t.kind == "word" else ""
        if word == "in" and not (after and after.text.lower() == "kraft"):
            raise _Refused(t.text, "a relation the brief does not state")
        if word == "zur" and before is None and any(t.kind == "step" for t in sentence):
            continue
        if word in ("von", "zur") and not (
            before
            and before.kind == "word"
            and before.text[0].isupper()
            and before.value in (TARIFF, CHANGE, UP, DOWN)
        ):
            raise _Refused(t.text, "a relation the brief does not state")
    places = [n for n, t in enumerate(solid) if t.kind in ("number", "name")]
    for a, b in zip(places, places[1:]):
        one, two = ({t.value} if t.kind == "number" else t.value for t in (solid[a], solid[b]))
        between = solid[a + 1 : b]
        if any(t.kind == "step" for t in between):
            continue  # two clauses, each with its own step
        words = {t.text.lower() for t in between if t.value != TARIFF or t.kind != "word"}
        allowed = ARTICLES | JOINTS | ({"für"} if one & two else set())
        if not words <= allowed or not (one & two or words & JOINTS):
            raise _Refused(solid[b].text, "a relation the brief does not state")


def _named(clause: Sequence[_Token]) -> list[str]:
    """The selected positions a clause names, by number or designation. A designation beside a
    number must be that position's own."""
    numbers = list(dict.fromkeys(t.value for t in clause if t.kind == "number"))
    solid = [t for t in clause if not (t.kind == "mark" and t.text in "()«»„“”\"")]
    for a, b in zip(solid, solid[1:]):
        pair = {a.kind: a, b.kind: b}
        if set(pair) == {"number", "name"} and pair["number"].value not in pair["name"].value:
            raise _Refused(pair["name"].text, "the designation of another position")
    codes = list(numbers)
    for token in (t for t in clause if t.kind == "name"):
        if numbers:
            if not token.value & set(numbers):
                raise _Refused(token.text, "the designation of another position")
        elif len(token.value) != 1:
            raise _Refused(token.text, "a designation several positions share")
        else:
            codes += [c for c in token.value if c not in codes]
    return codes


def officially_confirmed(position: Mapping) -> bool:
    """Every official source the brief compared for the position confirms it."""
    official = [c for c in position.get("checks") or [] if c.get("source") != "commentary"]
    return (
        any(c["source"] == "official_amendment" for c in official)
        and all(c.get("status") == "confirmed" for c in official)
        and all(
            pe._coverage(position, part) == "supported"
            for part in ("values", "official_amendment", "list_pdf")
        )
    )


def _anchor(position: Mapping, edition: str, anchors: Sequence[Mapping]) -> Mapping:
    """The place in the amendment of ``edition`` that confirms the position's change."""
    pages = {
        c.get("page")
        for c in position["checks"]
        if c["source"] == "official_amendment" and c.get("edition") == edition and c.get("page")
    }
    for a in anchors:
        if (
            a.get("claim") == "official_amendment"
            and a.get("position") == position["bag_code"]
            and a.get("edition") == edition
            and a.get("page") in pages
            and a.get("document_sha256")
        ):
            return a
    raise _Refused(position["bag_code"], f"no amendment page for the edition of {edition}")


def _commentary_states(position: Mapping, edition: str) -> bool:
    """The commentary of ``edition`` prints the position's own step."""
    return any(
        c.get("source") == "commentary"
        and c.get("edition") == edition
        and c.get("stated")
        and c.get("stated") == c.get("expected")
        for c in position["checks"]
    )


def _clause_edition(clause: Sequence[_Token], position: Mapping) -> str:
    """The edition whose amendment makes the one fact of ``clause`` true for ``position``."""
    code = position["bag_code"]
    roles = {t.value: t.text for t in clause if t.kind == "word"}
    steps = [t for t in clause if t.kind == "step"]
    turns = [t for t in clause if t.kind == "word" and t.value in SIGN]
    differences = [t for t in clause if t.kind == "difference"]
    if steps:
        (a, b), written = steps[0].value, steps[0].text
        for role in (KEPT, STAYS):
            if role in roles:
                raise _Refused(roles[role], "the brief changes these tax points")
        found = [
            e
            for x, y, e in pe._edition_steps(position)
            if e and a != b and (pe._decimal(x), pe._decimal(y)) == (a, b)
        ]
        if len(found) != 1:
            raise _Refused(written, f"not a step of one edition for {code}")
        for t in turns:
            if (b > a) != (SIGN[t.value] > 0):
                raise _Refused(t.text, "the step goes the other way")
        for t in differences:
            if t.value != abs(b - a):
                raise _Refused(t.text, "not the difference of the step")
        return found[0]
    for t in [*turns, *differences]:
        raise _Refused(t.text, "no verified step beside it")
    dated = pe._dated_editions(position)
    if len(dated) != 1:
        raise _Refused(code, "changed by several editions or by none")
    if KEPT in roles:
        if CHANGE in roles or VALID in roles or TARIFF not in roles:
            raise _Refused(roles[KEPT], "only the tax points can be confirmed as unchanged")
        if not pe._tariff_kept(position) or pe._edition_steps(position):
            raise _Refused(roles[KEPT], f"the brief changes the tax points of {code}")
        return dated[0]
    if STAYS in roles:
        raise _Refused(roles[STAYS], "no verified state beside it")
    if CHANGE not in roles:
        raise _Refused(code, "states no fact of the brief")
    if TARIFF in roles and not pe._edition_steps(position):
        raise _Refused(roles[CHANGE], f"the brief keeps the tax points of {code}")
    return dated[0]


def _sentence(
    sentence: list[_Token],
    selected: Mapping[str, Mapping],
    everyone: Sequence[str],
    editions: Sequence[str],
) -> list[tuple[str, str]]:
    """The (position, edition) pairs whose amendments make the sentence true."""
    first = next((t for t in sentence if t.kind != "mark"), None)
    if first and (first.value == AUXILIARY or first.text.lower() in VERBS):
        raise _Refused(first.text, "a question or a condition")
    _unrelated(sentence)
    facts: list[tuple[str, str]] = []
    clauses = _clauses(sentence)
    for clause in clauses:
        codes = _named(clause)
        if not codes:
            if len(everyone) > 1 and len(everyone) != len(selected):
                raise _Refused(clause[0].text, "which position it is about is open")
            codes = list(everyone)
        facts += [(code, _clause_edition(clause, selected[code])) for code in codes]
    turning = [any(t.value in SIGN for t in c if t.kind == "word") for c in clauses]
    if any(turning) and not all(turning):
        raise _Refused(clauses[turning.index(False)][0].text, "a step without its own direction")
    dates = [t for t in sentence if t.kind == "date"]
    if not dates and (valid := [t for t in sentence if t.value == VALID]):
        raise _Refused(valid[0].text, "no date beside it")
    for code, edition in facts:
        if edition not in editions:
            raise _Refused(edition, "not an edition of this question")
        for t in (t for t in sentence if t.kind in ("edition", "attribution") and t.value):
            if t.value != edition:
                raise _Refused(t.text, f"not the edition that changes {code}")
        for t in (t for t in sentence if t.kind == "attribution"):
            if not _commentary_states(selected[code], edition):
                raise _Refused(t.text, f"the commentary does not state the step of {code}")
        for t in dates:
            if t.value != edition or not _date_verified(selected[code]):
                raise _Refused(t.text, f"not a verified effective date of {code}")
    return facts


def _date_verified(position: Mapping) -> bool:
    return (
        pe._coverage(position, "effective_date") == "supported"
        and pe._coverage(position, "in_force") != "conflict"
    )


def confirm(
    text: str,
    positions: Sequence[Mapping],
    *,
    anchors: Sequence[Mapping],
    editions: Sequence[str],
) -> Confirmation:
    """Whether the claim ``text`` states only what the brief's ``positions`` verify officially, for
    a change applied by one of ``editions``. ``anchors`` are the positions' places in the official
    documents (``analyst_api.anchors``); a confirmed claim carries those of the amendments."""
    selected = {p["bag_code"]: p for p in positions}
    try:
        tokens = _read(text, positions)
        named = [t.value for t in tokens if t.kind == "number"]
        named += [code for t in tokens if t.kind == "name" for code in sorted(t.value)]
        everyone = list(dict.fromkeys(named)) or list(selected)
        facts = [
            fact
            for sentence in _sentences(tokens)
            for fact in _sentence(sentence, selected, everyone, editions)
        ]
        if not facts:
            raise _Refused(text[:20], "states no fact of the brief")
        for code in dict.fromkeys(code for code, _ in facts):
            if not officially_confirmed(selected[code]):
                raise _Refused(code, "its change is not officially confirmed")
        found = [
            _anchor(selected[code], edition, anchors) for code, edition in dict.fromkeys(facts)
        ]
    except _Refused as refused:
        return Confirmation(word=refused.word, why=refused.why)
    return Confirmation(
        tuple(dict.fromkeys(code for code, _ in facts)),
        tuple(found),
        tuple(t.text for t in tokens if t.kind == "name"),
    )
