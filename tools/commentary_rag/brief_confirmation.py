"""The code's own confirmation of a claim that only repeats facts the brief verified (issue #182).

The judges of ``claim_verifier`` are told not to judge figures and dates; the checks of
``product_evidence`` withhold a wrong one but confirm nothing. So a true "4700.00 sinkt von 21.6 TP
auf 16.6 TP" could stay unconfirmed although the brief checked exactly this against the official
amendment. ``confirm`` closes that gap, and nothing else.

How it reads a claim: sentence by sentence, each against a few fixed forms (``STEPS``, ``PAIR``,
``CHANGES``, ``KEPT``). A form is one whole sentence with its words in their order and slots for the
facts the brief knows: a position, its designation, a tax-point step, its difference, an effective
date, an edition. The forms are those of recorded true claims. Words are never combined freely, so
true parts cannot add up to a false whole: a relation between two positions, a reason, a purpose, a
negation, an amount in CHF or a remark about a passage has no form. The facts in the slots are then
compared with the brief: a designation must be that of its own number, a step, its direction, its
difference and every date must be those of the position. A sentence of any other form is left to the
judges, also when it is true.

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

VERSION = "brief-confirmation/3"  # recorded with every source check

DIRECTION = {
    **dict.fromkeys("reduziert gesenkt gekürzt verringert sinkt sinken sank sanken".split(), -1),
    **dict.fromkeys("erhöht angehoben steigt steigen stieg stiegen".split(), 1),
}

# The fixed forms. Capitals are slots, lower case is the word itself; a sentence must match one form
# from its first word to its last. Add a form only for a whole sentence, with a true claim and its
# mutations in test_brief_confirmation.
_LABEL = r"(?: \( NAME \)| QUOTE NAME QUOTE)?"
_CODE = rf"position NUMBER{_LABEL}"
_NAMED = r"NAME(?: \( (?:position )?NUMBER \))?"
_IS = "(?:wird|werden|wurde|wurden)"
_TURNED = "(?:reduziert|gesenkt|gekürzt|verringert|erhöht|angehoben)"
_TURNS = "(?:sinkt|sinken|sank|sanken|steigt|steigen|stieg|stiegen)"
_TARIFF = "(?:der tarif|die taxpunkte)"
_OF = rf"(?:(?:der|für|für die) {_CODE}|(?:der|des) {_NAMED})"
_ITS_TARIFF = rf"{_TARIFF} {_OF}"
_SUBJECT = rf"(?:(?:die )?{_CODE}|(?:der|die|das) {_NAMED}|{_ITS_TARIFF})"
_FIRST = rf"(?:{_SUBJECT}|{_TARIFF} von {_CODE})"  # "von" only where no verb stands before it
_BY = rf"(?:(?:DIFFERENCE )?STEP {_TURNED}|DIFFERENCE {_TURNED} , STEP)"
_NOTE = r"(?: \( (?:DIFFERENCE|EDITION) \))?"
_AT = "(?:bei|bei der|zur)"
_LIST = rf"NUMBER{_LABEL}(?: , NUMBER{_LABEL})*(?: und NUMBER{_LABEL})?"
_WHEN = "(?:DATE|in der EDITION)"
STEPS = (  # one position and its step
    rf"{_FIRST} {_IS}(?: DATE)? {_BY}{_NOTE}",
    rf"(?:DATE|SOURCE) {_IS} {_SUBJECT} {_BY}{_NOTE}",
    rf"{_FIRST} {_TURNS}(?: DATE)? STEP{_NOTE}",
    rf"(?:DATE|SOURCE) {_TURNS} {_SUBJECT} STEP{_NOTE}",
    rf"{_AT} {_CODE} {_IS} {_TARIFF}(?: DATE)? {_BY}",
    rf"{_AT} position NUMBER {_IS} (?:der|die|das) NAME(?: DATE)? {_BY}",
    rf"(?:zur )?{_CODE} : (?:{_TARIFF}|(?:der|die|das) NAME) {_IS}(?: DATE)? {_BY}",
    rf"{_CODE} : taxpunkte STEP {_TURNED}",
    rf"(?:position )?NUMBER{_LABEL} : STEP",
)
PAIR = (  # two tariffs side by side, each with its own step: "der Tarif" is no object of a verb
    rf"(?:(?:DATE|SOURCE) {_IS} {_ITS_TARIFF}|{_ITS_TARIFF} {_IS}) STEP {_TURNED} "
    rf"und der tarif {_OF} STEP {_TURNED}",
    rf"{_ITS_TARIFF} {_TURNS} STEP (?:,|und) der tarif {_OF} {_TURNS} STEP",
)
CHANGES = (  # the positions changed, and when
    rf"die (?:änderung|änderungen) (?:der|von) (?:position|positionen) {_LIST} (?:tritt|treten) DATE in kraft",
    r"die (?:änderung|änderungen)(?: der positionen)? (?:tritt|treten) DATE in kraft(?: \( EDITION \))?",
    rf"die position NUMBER{_LABEL} {_IS} {_WHEN} geändert",
    rf"die positionen {_LIST} {_IS} {_WHEN} geändert",
    rf"{_ITS_TARIFF} {_IS} {_WHEN} geändert",
    rf"die tarife von {_CODE} und von {_CODE} {_IS} {_WHEN} geändert",
    rf"für {_CODE} und für {_CODE} {_IS} {_WHEN} der tarif geändert",
)
KEPT = (rf"{_ITS_TARIFF} (?:bleibt|bleiben|blieb|blieben) unverändert",)
VOCABULARY = frozenset(re.findall("[a-zäöü]+", " ".join(STEPS + PAIR + CHANGES + KEPT)))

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
MARKS = frozenset(",:()")
QUOTES = frozenset("«»„“”\"")
SENTENCE_MARKS = frozenset(".;")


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
    kind: str  # the slot it fills (capitals), or "word", "mark" and "end"
    text: str
    value: object = None

    @property
    def symbol(self) -> str:
        """How the forms write it."""
        return self.kind if self.kind.isupper() else self.text.lower()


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
    """The claim as tokens: the facts' forms as slots, everything else as it stands."""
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
            take("STEP", step.end(), (pe._decimal(step[1]), pe._decimal(step[2])))
        elif m := DIFFERENCE.match(text, at):
            take("DIFFERENCE", m.end(), pe._decimal(m[1]))
        elif m := DATE.match(text, at):
            take("DATE", m.end(), _iso(m.groups()))
        elif m := ATTRIBUTION.match(text, at):
            take("SOURCE", m.end(), m[1])
        elif m := EDITION.match(text, at):
            take("EDITION", m.end(), m[1])
        elif m := NUMBER.match(text, at):
            if m[0] not in {p["bag_code"] for p in positions}:
                raise _Refused(m[0], "not a selected position")
            take("NUMBER", m.end(), m[0])
        elif found := _designation(text, at, positions):
            take("NAME", found[0], found[1])
        elif m := ABBREVIATED.match(text, at):
            tokens.append(_Token("word", "position"))
            at = m.end()
        elif m := WORD.match(text, at):
            take("word", m.end())
        elif text[at] in QUOTES:
            take("QUOTE", at + 1)
        elif text[at] in MARKS:
            take("mark", at + 1)
        elif text[at] in SENTENCE_MARKS:
            take("end", at + 1)
        else:
            end = re.compile(r"\S+").match(text, at).end()
            raise _Refused(text[at:end], "not a fact of the brief")
    for t in tokens:
        if t.kind == "word" and t.text.lower() not in VOCABULARY:
            raise _Refused(t.text, "not a word of the fixed forms")
    return tokens


def _sentences(tokens: Sequence[_Token]) -> list[list[_Token]]:
    """The claim's sentences: a full stop or a semicolon ends one."""
    out: list[list[_Token]] = [[]]
    for token in tokens:
        if token.kind == "end":
            out.append([])
        else:
            out[-1].append(token)
    return [s for s in out if s]


def _named(clause: Sequence[_Token]) -> list[str]:
    """The selected positions a clause names, by number or designation. A designation must be that
    of its own number: the only one of the clause, or in a list the one right before it."""
    numbers = [t.value for t in clause if t.kind == "NUMBER"]
    if len(set(numbers)) != len(numbers):
        raise _Refused(numbers[0], "names one position twice")
    own = numbers[0] if len(numbers) == 1 else None
    for t in clause:
        if t.kind == "NUMBER":
            own = t.value
        elif t.kind == "NAME" and numbers and own not in t.value:
            raise _Refused(t.text, "the designation of another position")
        elif t.kind == "NAME" and not numbers:
            if len(t.value) != 1:
                raise _Refused(t.text, "a designation several positions share")
            return list(t.value)
    return numbers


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


def fixed_form(position: Mapping) -> str | None:
    """The position's one officially confirmed tax-point step as a sentence ``confirm`` reads, or
    None when the brief has none: not confirmed, no value before or after, or several steps."""
    steps = pe._edition_steps(position)
    if not officially_confirmed(position) or len(steps) != 1 or None in steps[0][:2]:
        return None
    ((before, after, _),) = steps
    verb = "sinkt" if pe._decimal(after) < pe._decimal(before) else "steigt"
    return f"Die Position {position['bag_code']} {verb} von {before} TP auf {after} TP."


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


def _step_edition(clause: Sequence[_Token], position: Mapping) -> str:
    """The edition whose amendment prints the one step of ``clause`` for ``position``."""
    step = next(t for t in clause if t.kind == "STEP")
    a, b = step.value
    found = [
        e
        for x, y, e in pe._edition_steps(position)
        if e and a != b and (pe._decimal(x), pe._decimal(y)) == (a, b)
    ]
    if len(found) != 1:
        raise _Refused(step.text, f"not a step of one edition for {position['bag_code']}")
    for t in clause:
        turn = DIRECTION.get(t.text.lower()) if t.kind == "word" else None
        if turn and (b > a) != (turn > 0):
            raise _Refused(t.text, "the step goes the other way")
        if t.kind == "DIFFERENCE" and t.value != abs(b - a):
            raise _Refused(t.text, "not the difference of the step")
    return found[0]


def _changed_edition(position: Mapping, *, tariff: bool, kept: bool) -> str:
    """The one edition that changes ``position``: its tax points (``tariff``) or, with ``kept``,
    anything but its tax points."""
    code, dated = position["bag_code"], pe._dated_editions(position)
    if len(dated) != 1:
        raise _Refused(code, "changed by several editions or by none")
    if kept and (not pe._tariff_kept(position) or pe._edition_steps(position)):
        raise _Refused(code, f"the brief changes the tax points of {code}")
    if tariff and not pe._edition_steps(position):
        raise _Refused(code, f"the brief keeps the tax points of {code}")
    return dated[0]


def _has(forms: Sequence[str], shape: str) -> bool:
    return any(re.fullmatch(form, shape) for form in forms)


def _stated(
    sentence: list[_Token], selected: Mapping[str, Mapping], everyone: Sequence[str]
) -> list[tuple[str, str]]:
    """The (position, edition) pairs a sentence of a fixed form states."""
    shape = " ".join(t.symbol for t in sentence)
    clauses = [sentence]
    if _has(PAIR, shape):
        step = next(n for n, t in enumerate(sentence) if t.kind == "STEP")
        joint = next(n for n in range(step, len(sentence)) if sentence[n].symbol in (",", "und"))
        clauses = [sentence[:joint], sentence[joint + 1 :]]
    elif not _has(STEPS, shape):
        kept = _has(KEPT, shape)
        if not kept and not _has(CHANGES, shape):
            raise _Refused(sentence[0].text, "not a sentence of the fixed forms")
        codes = _named(sentence)
        if not codes:
            if len(everyone) > 1 and len(everyone) != len(selected):
                raise _Refused(sentence[0].text, "which position it is about is open")
            codes = list(everyone)
        tariff = not kept and any(t.symbol in ("tarif", "tarife", "taxpunkte") for t in sentence)
        return [(c, _changed_edition(selected[c], tariff=tariff, kept=kept)) for c in codes]
    return [(c, _step_edition(clause, selected[c])) for clause in clauses for c in _named(clause)]


def _sentence(
    sentence: list[_Token],
    selected: Mapping[str, Mapping],
    everyone: Sequence[str],
    editions: Sequence[str],
) -> list[tuple[str, str]]:
    """The (position, edition) pairs whose amendments make the sentence true."""
    facts = _stated(sentence, selected, everyone)
    for code, edition in facts:
        if edition not in editions:
            raise _Refused(edition, "not an edition of this question")
        for t in sentence:
            if t.kind in ("EDITION", "SOURCE") and t.value and t.value != edition:
                raise _Refused(t.text, f"not the edition that changes {code}")
            if t.kind == "SOURCE" and not _commentary_states(selected[code], edition):
                raise _Refused(t.text, f"the commentary does not state the step of {code}")
            if t.kind == "DATE" and (t.value != edition or not _date_verified(selected[code])):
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
        named = [t.value for t in tokens if t.kind == "NUMBER"]
        named += [code for t in tokens if t.kind == "NAME" for code in sorted(t.value)]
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
        tuple(t.text for t in tokens if t.kind == "NAME"),
    )
