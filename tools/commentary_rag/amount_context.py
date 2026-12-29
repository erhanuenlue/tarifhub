"""What the source says of an amount that a shown statement repeats without saying it.

Every word of «Mit dieser Massnahme sollen jährlich rund CHF 85 Millionen eingespart werden» stands in
the cited passage, so the source checks confirm it. Two things around the amount can still be lost:

* **Whose it is.** One section treats several positions, and the sentence names its subject only by
  «dieser Massnahme». Behind «1245.00 sinkt um 10 %» it reads as the saving of that cut; the source says
  it of the Auftragstaxe. The section's heading names no position, so ``attribution`` cannot tell.
* **Whether it was decided.** The Round Table recommended a cut by CHF 10.-, the department decided on
  CHF 5.-. «Der Tarif der Auftragstaxe wird um CHF 10.- reduziert» tells the proposal as the decision.

``withheld`` reads amounts only (francs and tax points), clause by clause, in the statement and in its
cited passages. A named position takes precedence over the question and preceding statements. A statement
goes if every occurrence gives the amount to a different position or only proposes it while the statement
does not say so. It says so when it calls it a proposal or an aim of the Round Table, or sets it against
the decided amount («statt um CHF 10.-»). A forecast can continue a proposal across sentence boundaries.
A separate decision cannot. Where the source leaves it open, the statement stays. It only withholds, calls no
model, and reads words and their places, not meaning.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from decimal import Decimal

import attribution
import change_evidence as ev
import product_evidence
import statement_text

RULE = "amount-context/1"
PROPOSED = "amount_proposed"
REASONS = {PROPOSED: "Die Quelle nennt diesen Betrag nur als Vorschlag, die Aussage sagt das nicht"}

_NUMBER = r"\d[\d'’]*(?:[.,]\d+)?"
_TO = r"\s*(?:bis|auf|–|-)\s*"
_MONEY = (
    re.compile(rf"(?:\bCHF|\bFr\.)\s*({_NUMBER})(?:\.[-–])?(?:{_TO}(?:CHF\s*)?({_NUMBER}))?"),
    re.compile(rf"(?<![\d.,])({_NUMBER})\s*(?:Mio\.?|Millionen|Milliarden)?\s*(?:Franken|Rappen|CHF)\b"),
)
_POINTS = (
    re.compile(rf"(?<![\d.,])(?:({_NUMBER})\s*(?:TP|Taxpunkten?)?{_TO})?({_NUMBER})\s*(?:TP|Taxpunkten?)\b"),
)
_BULLET = re.compile(r"\s*•\s*")
_CLAUSE = re.compile(r",\s+|;\s*|:\s+|\s+(?=sowie\b)")
_BACK = re.compile(
    r"\b(?:dies(?:e|er|em|en|es)?|damit|dadurch|dafür|hiermit|hierdurch|diesbezüglich)\b", re.IGNORECASE
)
# A group without its numbers («die Tarife der 10 umsatzstärksten Analysepositionen»): which positions
# are meant, the sentence leaves open.
_GROUP = re.compile(r"\b(?:\w*positionen|\w*analysen|tarife|änderungen|massnahmen)\b", re.IGNORECASE)
_PROPOSAL = re.compile(
    r"empf(?:ehl|iehl|ahl|ohl)|vorschl[aä]g|vorgeschlagen|\bschl(?:ägt|agen|ug)\b|antr[aä]g", re.IGNORECASE
)
_DECIDED = re.compile(r"entsch(?:ied|eid)|beschl(?:oss|uss|üss|iess)", re.IGNORECASE)
# a statement that keeps the proposal apart: it calls it one, or speaks of a case that may not be
_KEPT_APART = re.compile(
    rf"{_PROPOSAL.pattern}|geltend\s+gemacht|geforder|\b(?:riet|rät|rieten|forderte[n]?|fordert|geplant|vorgesehen)\b"
    r"|zur\s+Diskussion\b|\bbei\s+eine[rm]\s|\b(?:falls|würden?|wäre[n]?|hätten?|könnten?)\b",
    re.IGNORECASE,
)
# or tells it as what the Round Table aimed at
_AIM = re.compile(
    r"(?=.*\bRunde[mnrs]?\s+Tisch)"
    r"(?=.*(?:\b(?:wollten?|sollten?|strebten?|regten?|Ziele?)\b|\bange(?:regt|strebt)))",
    re.IGNORECASE | re.DOTALL,
)
# but not in a clause that tells what happens: «Der Runde Tisch wollte sparen, darum sinkt die Taxe um CHF 10.-»
_HAPPENS = re.compile(r"^(?!\s*(?:dass|damit|wonach|wenn)\b).*\b(?:wird|sinkt|senkt|kürzt)\b", re.IGNORECASE | re.DOTALL)
# or sets this one amount against the decided one: «statt um CHF 10.-», «nicht um CHF 10.-»
_WORD = r"(?:\s+[^\W\d]+)"
_NEXT = r"\s+(?=(?:CHF|Fr\.)?\s*\d)"
_AGAINST = re.compile(
    rf"(?<!\bwie\s)\b(?:(?:an)?statt{_WORD}{{0,5}}?|anstelle{_WORD}{{0,5}}?|nicht\s+um{_WORD}{{0,2}}?"
    rf"|(?:angestrebt|angeregt){_WORD}{{0,4}}?|(?:ursprünglich|angestrebte\w|angeregte\w){_WORD}{{0,3}}?){_NEXT}",
    re.IGNORECASE,
)
# «wie vom Runden Tisch empfohlen, um CHF 10.-» names the proposal and still tells it as decided
_AS_PROPOSED = re.compile(
    rf"\bwie{_WORD}{{0,5}}?\s+(?:empfohlen|vorgeschlagen|beantragt|vorgesehen),?{_WORD}{{0,2}}?{_NEXT}", re.IGNORECASE
)
# A contrast or an independent decision starts a new assertion. A proposal in the other
# half of the sentence does not qualify the amount on this side of the boundary.
_NEW_ASSERTION = re.compile(
    r"\s+(?:aber|hingegen|jedoch|obwohl|stattdessen|während)\s+|\s+(?=(?:statt|anstatt|anstelle)\b)"
    r"|,\s+(?=(?:das EDI|dann|beschlossen|entschieden|umgesetzt|tatsächlich)\b)",
    re.IGNORECASE,
)
_ACTUAL = re.compile(
    r"\b(?:trotz|entgegen|auf|gemäss|entsprechend|nach|laut)\s+(?:(?:der|dem|einer|einem)\s+)?"
    r"(?:Empfehlung|Vorschlag|Antrag)|\b(?:beschloss|entschied|beschlossen|entschieden|umgesetzt)\b",
    re.IGNORECASE,
)
# A recommendation can be the object of an implementation or a refusal.
_IMPLEMENTED = re.compile(
    r"\b(?:setzt(?:en?)?\b.*\bum(?!\s*(?:CHF|Fr\.|\d))|tritt\b.*\bin Kraft|umgesetzt|beschlossen|vollzogen)\b",
    re.IGNORECASE,
)
_REJECTED = re.compile(
    r"\b(?:gegen|abgelehnt|verworfen|nicht (?:um(?!\s*(?:CHF|Fr\.|\d))|in Kraft|umgesetzt|beschlossen|vollzogen))\b",
    re.IGNORECASE,
)
# «... gesenkt, wie empfohlen» reports an actual cut, unlike «eine Senkung wurde empfohlen».
_POSTSCRIPT = re.compile(
    r"\b(?:reduziert|gesenkt|gekürzt|senkt|kürzt|sinkt|senkte|kürzte)\b.*(?:,\s*wie\b|\()"
    r".*(?:empfohlen|vorgeschlagen|Empfehlung|Vorschlag)",
    re.IGNORECASE,
)
_FORECAST = re.compile(r"\b(?:soll(?:en|te[n]?)?|werde|sei|Ziel|angestrebt\w*|erwartet\w*|geschätzt\w*)\b", re.IGNORECASE)
_CONDITIONAL = re.compile(r"\b(?:würden?|wären?|hätten?|könnten?)\b", re.IGNORECASE)
_EXPECTED = re.compile(r"\b(?:rechnet(?:en?)? mit|warnte[n]?,?\s+.*\bgefährde[n]?\b)", re.IGNORECASE)
# The sentence can start with a different fee, then return to the tariff being explained.
_TARIFF = re.compile(
    r"\s+(?=(?:steigt|stieg|sinkt|sank|ergab|ergibt|beträgt|betrug)\s+der Tarif\b)", re.IGNORECASE
)
_FEE = re.compile(r"\bfees? for service\b|gebühr", re.IGNORECASE)
_RISES = re.compile(r"steig|stieg|erhöh|\bmehr|\banheb|angehoben|\banhebung|zusätzlich", re.IGNORECASE)
_FALLS = re.compile(r"verringer|sink|senk|sank|sunken|reduz|reduk|kürz|tiefer|weniger", re.IGNORECASE)

Amount = tuple[str, Decimal]


def withheld(
    claims: Sequence[Mapping],
    rows: Sequence[Mapping],
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
) -> dict[int, attribution.Held]:
    """The released statements whose amount the source gives to another position or prints as a
    proposal only, by index. ``rows`` are the gate's decisions so far, ``records`` the complete
    passages. What is withheld lends the ones after it nothing: a reader does not see it."""
    known = attribution.names(records)
    asked = frozenset(p["bag_code"] for p in positions)

    def names(text: str) -> frozenset[str]:
        return attribution._named(text, positions, known)

    steps = _steps(positions)
    before, last, out = asked, "", {}
    hidden = frozenset()
    for row in rows:
        if row["where"] != "claims":
            continue
        claim = claims[row["index"]]
        text, citations = claim["text"], claim.get("citations") or []
        if not row["released"]:
            if (row.get("diagnosis") or {}).get("rule") in (RULE, statement_text.RULE):
                hidden = names(text) or hidden
            continue
        named = names(text)
        if row["confirmed_by"] != "brief":  # that one the code holds against the position's own record
            sources = [records[pid]["text"] for pid in citations if pid in records]
            # A demonstrative may refer to a subject that the two product checks just hid.
            # Keep the original attribution vetoes intact and check only the newly lost link.
            if hidden and hidden != before and not named and _BACK.match(text.lstrip()):
                out[row["index"]] = attribution.Held(attribution.UNCLEAR_SUBJECT, tuple(sorted(before)), {}, rule=RULE)
                continue
            owners = _others(text, sources, names, asked, before, steps)
            cause = attribution.UNCLEAR_SUBJECT if owners else None
            previous = last if _BACK.search(text) or not named else ""
            # For an explicit subject, keep the specific proposal reason when both apply.
            if (not cause or named) and _only_proposed(text, sources, previous):
                cause = PROPOSED
            if cause:
                hidden = named or hidden
                read = {pid: sorted(owners) for pid in citations}
                out[row["index"]] = attribution.Held(cause, tuple(sorted(before)), read, rule=RULE)
                continue
        if named:
            hidden = frozenset()
        before, last = named or before, text
    return out


def _others(  # noqa: PLR0913 - one statement, its passages and what is known around it
    text: str,
    sources: Sequence[str],
    names: Callable[[str], frozenset[str]],
    asked: frozenset[str],
    before: frozenset[str],
    steps: frozenset[tuple[str, Amount, bool]],
) -> frozenset[str]:
    """The source positions of an amount assigned to a different subject, or an empty set
    when there is no such amount. The asked positions' own tariff change is theirs,
    whoever else it belongs to, where the sentence gives its direction: ``steps``."""
    for sentence in _sentences(text):
        for part in _TARIFF.split(sentence):
            # A stated subject takes precedence, even if the question names both positions.
            named = names(part)
            subjects = named or (asked | before)
            before = named or before
            for clause in _CLAUSE.split(part):
                rises, falls = (bool(rule.search(clause)) for rule in (_RISES, _FALLS))
                own = {amount for code, amount, up in steps if code in subjects and rises != falls and up == rises}
                for amount in _amounts(clause) - own:
                    owners = [_owner(said, names) for said in _said(amount, sources)]
                    if owners and all(of and not of & subjects for of in owners):
                        return frozenset().union(*owners)
    return frozenset()


def _steps(positions: Sequence[Mapping]) -> frozenset[tuple[str, Amount, bool]]:
    """By how many tax points the tariffs of the positions change, and whether they rise."""
    out = set()
    for position in positions:
        for step in product_evidence._steps(position):
            old, new = (product_evidence._decimal(value) for value in step)
            if old is not None and new is not None:
                out.add((position["bag_code"], ("TP", abs(new - old).normalize()), new > old))
    return frozenset(out)


def _owner(said: Sequence[str], names: Callable[[str], frozenset[str]]) -> frozenset[str]:
    """The positions the clause of the amount names; where it names none, as the total of two does
    («was einer totalen Vergütung von CHF 81.- entspricht»), those of the clauses before it. None
    where a group comes first."""
    if named := names(said[-1]):
        return frozenset() if _GROUP.search(said[-1]) else named
    out: frozenset[str] = frozenset()
    for clause in reversed(said):
        if _GROUP.search(clause):
            break
        out |= names(clause)
    return out


def _only_proposed(text: str, sources: Sequence[str], previous: str) -> bool:
    """Read each mention in its own assertion, including a contrast with the decision.
    The upper end of a fee range is not an alternative decision about a tariff cut."""
    proposal = bool(_KEPT_APART.search(previous))
    for sentence in _sentences(text):
        apart = _set_apart(sentence)
        for part in _NEW_ASSERTION.split(sentence):
            if _reports_proposal(part):
                proposal = True
                continue
            if proposal and _FORECAST.search(part) and not _ACTUAL.search(part):
                continue
            proposal = False
            for clause in _CLAUSE.split(part):
                for amount in _amounts(clause) - apart:
                    places = [" ".join(said) for said in _said(amount, sources)]
                    if _FALLS.search(clause) and not _FEE.search(clause):
                        places = [p for p in places if not (_FEE.search(p) and not _FALLS.search(p))]
                    if places and all(_PROPOSAL.search(p) and not _DECIDED.search(p) for p in places):
                        return True
    return False


def _reports_proposal(part: str) -> bool:
    """A proposal word must describe the amount, not the reason a decision was made."""
    if _REJECTED.search(part):
        return True
    if _IMPLEMENTED.search(part):
        return False
    if _EXPECTED.search(part) and not _HAPPENS.search(part):
        return True
    if (_FORECAST.search(part) or _CONDITIONAL.search(part)) and _KEPT_APART.search(part):
        return True
    if _AS_PROPOSED.search(part) or _ACTUAL.search(part):
        return False
    if _POSTSCRIPT.search(part):
        return False
    return bool(_KEPT_APART.search(part))


def _set_apart(text: str) -> set[Amount]:
    """The amounts a sentence tells as an aim of the Round Table or sets against the decided one."""
    out = set()
    for sentence in _sentences(text):
        if _AIM.search(sentence):
            out = out.union(*(_amounts(c) for c in _CLAUSE.split(sentence) if not _HAPPENS.search(c)))
        for m in _AGAINST.finditer(sentence):
            out |= _amounts(sentence[m.end() :], first=True)
    return out


def _said(amount: Amount, sources: Sequence[str]) -> Iterator[list[str]]:
    """For each clause of the sources that prints ``amount``: its sentence up to there, clause by
    clause, behind the sentence before it where it refers back to that one."""
    for source in sources:
        sentences = [_CLAUSE.split(s) for s in _sentences(source)]
        for n, clauses in enumerate(sentences):
            for m, clause in enumerate(clauses):
                if amount in _amounts(clause):
                    said = clauses[: m + 1]
                    back = n and _BACK.search(" ".join(said))
                    yield [" ".join(sentences[n - 1]), *said] if back else said


def _sentences(text: str) -> list[str]:
    parts = [p for p in _BULLET.split(text) if p.strip()]
    return [p[a:b] for p in parts for a, b in attribution._cut(p, attribution._SENTENCE, (0, len(p)))]


def _amounts(text: str, *, first: bool = False) -> set[Amount]:
    """The amounts in francs and in tax points, or only the one the text begins with; a number of a
    position's form is one only beside its unit («1368.00 TP»)."""
    out = set()
    for unit, rules in (("CHF", _MONEY), ("TP", _POINTS)):
        for rule in rules:
            for m in filter(None, [rule.match(text)]) if first else rule.finditer(text):
                for n, written in enumerate(m.groups(), 1):
                    beside = unit == "CHF" or n == len(m.groups())
                    if written and (beside or not ev.CODE.fullmatch(written)):
                        value = re.sub(r"['’]", "", written).replace(",", ".")
                        out.add((unit, Decimal(value).normalize()))
    return out
