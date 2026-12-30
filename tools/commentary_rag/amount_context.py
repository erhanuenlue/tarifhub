"""Check the subjects of franc and tax point amounts, and how a proposal is reported.

Every occurrence in the cited passages has an owner, a group or a total. Each amount in
the statement must fit its subject. For a proposal the statement must also use one of a
few known forms. This deliberately withholds some correct paraphrases. A statement can
inherit a subject from its neighbour, but never the fact that an amount was proposed.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

import attribution
import change_evidence as ev
import product_evidence

RULE = "amount-context/1"
PROPOSED = "amount_proposed"
REASONS = {PROPOSED: "Die Quelle nennt diesen Betrag nur als Vorschlag, die Aussage sagt das nicht eindeutig"}

_NUMBER = r"\d[\d'’]*(?:[.,]\d+)?"
_TO = r"\s*(?:bis|auf|–|-)\s*"
_MONEY = (
    re.compile(rf"(?:\bCHF|\bFr\.)\s*({_NUMBER})(?:\.[-–])?(?:{_TO}(?:CHF\s*)?({_NUMBER}))?", re.I),
    re.compile(rf"(?<![\d.,])({_NUMBER})(?:\.[-–])?\s*(?:Mio\.?|Millionen|Milliarden)?\s*"
               r"(?:(?:Schweizer\s+)?Franken\b|Rappen\b|CHF\b|Fr\.)", re.I),
)
_POINTS = (
    re.compile(rf"(?<![\d.,])(?:({_NUMBER})\s*(?:TP|Taxpunkten?)?{_TO})?({_NUMBER})\s*(?:TP|Taxpunkten?)\b", re.I),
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
_RISES = re.compile(r"steig|stieg|erhöh|\bmehr|\banheb|angehoben|\banhebung|zusätzlich", re.IGNORECASE)
_FALLS = re.compile(r"verringer|sink|senk|sank|sunken|reduz|reduk|kürz|tiefer|weniger", re.IGNORECASE)

Amount = tuple[str, Decimal | tuple[int, int]]
Steps = frozenset[tuple[str, Amount, bool]]

_PIECE = re.compile(
    r",(?!\d)|[;:()\[\]]|\s+[-–]\s+|(?=\b(?:und|sowie|beziehungsweise|oder|aber|jedoch|während|sondern|statt)\b|\bbzw\.)", re.I
)
_JOIN = re.compile(r"^(?:und|sowie|oder)\b", re.I)
_TOTAL = re.compile(r"\b(?:insgesamt|total\w*|gesamt\w*|zusammen)\b", re.I)
_PLURAL = re.compile(r"\b(?:\w*positionen|\w*analysen|massnahmen|tarife|zuschläge|änderungen|kostenvolumen)\b", re.I)
_SINGLE = re.compile(r"\b(?:der|die|dieser?|den)\s+(?:Position|Analyse|Auftragstaxe|Taxe|Tarifs?)\b", re.I)
_FEE = re.compile(r"\bfees?\b|gebühr", re.I)
_RANGE = re.compile(r"(?:CHF\s*)?\b8(?:\.-)?\s*(?:CHF\s*)?(?:bis|–|-)\s*(?:CHF\s*)?10\b(?:\.[-–])?(?:\s*Franken)?", re.I)
_REPORT = re.compile(
    r"\b(?:empfahl|empfiehlt|schl(?:ug|ägt)\b.*\bvor|hat(?:te)?\b.*\b(?:empfohlen|vorgeschlagen)|"
    r"(?:wurde|war)\s+(?:empfohlen|vorgeschlagen)|(?:empfohlen|vorgeschlagen)\s+(?:wurde|war))\b", re.I
)
_CONDITION = re.compile(r"\bbei eine[rm] (?:Reduktion|Kürzung|Senkung)\b.*?\bum\s+(?:rund\s+)?(?:CHF\s*)?\d", re.I)
_SUBJUNCTIVE = re.compile(r"\b(?:könne|könnten?|würden?|wären?|sei|seien|hätten?|müsse|müssten?)\b", re.I)
_FORECAST = re.compile(r"\b(?:soll|sollen|sollten?|erwartet\w*|angestrebt\w*|geschätzt)\b", re.I)
_DECISION = re.compile(
    r"\b(?:EDI|Departement|Bundesrat|Bund|BAG|Behörde\w*|entsch(?:ied|eid)\w*|beschl(?:oss|uss|üss|iess)\w*|"
    r"umsetz\w*|umgesetzt|setzte?n?|folgte?n?|übernahm\w*|übernommen|befolgt\w*|gilt|gelten|Kraft|vollzogen|"
    r"eingeführt|verfügt\w*|genehmigt\w*|angenommen|tatsächlich|wird|wurden|auf\s+(?:rund\s+)?(?:CHF|\d+))\b", re.I
)
_WORD = re.compile(r"[^\W\d_]+")
_WORDS = frozenset("""der die das den dem des ein eine einer einen einem eines er sie es und oder um von vom im in am ab per bei mit mittels durch
etwa rund ungefähr ca zum zur zu so damit dadurch dabei deshalb darum daher dazu zudem für beispiel beispielsweise als nicht auch pro
runde runder runden tisch tisches kostendämpfung gesundheitswesen empfahl empfiehlt empfohlen hat hatte schlug schlägt vor vorgeschlagen
tarif tarifs auftragstaxe taxe position reduktion senkung kürzung verringerung reduzieren senken kürzen anpassung anpassen anzupassen überprüfen überprüfung
entsprechend einsparung einsparungen einzusparen sparen eingespart jährlich jährliche jährlichen jahr jahre millionen mio chf franken tp taxpunkte taxpunkten
soll sollen sollte sollten betragen bringen massnahme massnahmen dieser diese dieses juli januar medienmitteilung oktober ursprünglich mitglieder werden
auf verzicht erwartet erwartete erwarteten angestrebt angestrebten geschätzt wobei keine bezahlung ärzte ärztinnen fees for service höheren entschädigungen laboratorien führen führt sicherzustellen dass""".split())
Names = Callable[[str], frozenset[str]]


@dataclass(frozen=True)
class Place:
    owners: frozenset[str]
    proposed: bool
    total: bool
    words: frozenset[str]


def _owner(amount: Amount, said: Sequence[str], names: Names) -> frozenset[str]:
    """Prefer the last name before this occurrence. Joined codes own the amount together.
    If the clause has no subject, look back through the sentence, stopping at a group."""
    clause = said[-1]
    end = next(m.start() for m in re.finditer(r"\s+|$", clause) if amount in _amounts(clause[:m.start()]))
    before = clause[:end]
    if _GROUP.search(before):
        return frozenset()
    if names(before):
        # Keep numbers linked by «und» in a single unit.
        for start in reversed(list(re.finditer(r"\S+(?:\s+und\s+\S+)*", before))):
            if nearest := names(before[start.start():]):
                return nearest
    if named := names(clause):
        return named
    owners = frozenset()
    for previous in reversed(said[:-1]):
        if _GROUP.search(previous):
            break
        owners |= names(previous)
    return owners


def _words(text: str) -> frozenset[str]:
    return frozenset(_WORD.findall(text.lower()))


def _places(sources: Sequence[str], names: Names) -> dict[Amount, list[Place]]:
    """Keep separate occurrences, including the two different savings of CHF 42.5 million."""
    out = {}
    for amount in set().union(*map(_amounts, sources)):
        for said in _said(amount, sources):
            text = " ".join(said)
            proposed = bool(_PROPOSAL.search(text) and not _DECIDED.search(text))
            total = bool(re.search(r"\btotal\w*", said[-1], re.I))
            place = Place(_owner(amount, said, names), proposed, total, _words(text))
            out.setdefault(amount, []).append(place)
    return out


def _form(sentence: str, source: frozenset[str], follows: bool) -> str | None:
    """Only a report or its next forecast can introduce another forecast."""
    words = _words(sentence)
    if _DECISION.search(sentence):
        return None
    if "wurde" in words and not re.search(r"\b(?:wurde empfohlen|empfohlen wurde)\b", sentence, re.I):
        return None
    condition = _CONDITION.search(sentence)
    if condition and _SUBJUNCTIVE.search(sentence.rsplit(",", 1)[-1]):
        # A condition cannot cover an amount in a new part of the sentence.
        if any(_amounts(part) for part in _PIECE.split(sentence[condition.end():])[1:]):
            return None
        return "condition"
    if not words <= _WORDS | source | {"wurde"}:
        return None
    forecast = _FORECAST.search(sentence)
    if words & {"werden", "eingespart"} and not forecast:
        return None
    if _REPORT.search(sentence):
        return "report"
    return "forecast" if follows and forecast else None


def _fits(place: Place, candidates: frozenset[str], named: frozenset[str], sentence: str) -> bool:
    if place.total:
        return bool(_TOTAL.search(sentence) and (named == place.owners if named else not _SINGLE.search(sentence)))
    if not place.owners:
        return bool(not named and _PLURAL.search(sentence) and not _SINGLE.search(sentence))
    return bool(candidates and candidates <= place.owners)


def _matches(
    sentence: str, names: Names, before: frozenset[str], places: Mapping[Amount, list[Place]], steps: Steps
) -> bool:
    """Read direction once for the sentence. Each piece can name a new subject."""
    rises, falls = (bool(rule.search(sentence)) for rule in (_RISES, _FALLS))
    named = names(sentence)
    left = pending = frozenset()
    for piece in _PIECE.split(sentence):
        here = names(piece)
        amounts = _amounts(piece)
        # Two names joined before a shared figure both need to own it.
        if here and _JOIN.match(piece):
            here |= pending
        # In «wegen der Auftragstaxe ... 4707.10 und 4707.20» only the last
        # name before the conjunction belongs to the pair.
        pending = names(piece.rstrip().rpartition(" ")[2]) if here and not amounts else frozenset()
        left = here or left
        candidates = left or named or before
        for amount in amounts:
            if amount not in places:
                # The number guard covers absent amounts. The upper and lower bounds of
                # a fee range alone cannot establish a separate amount.
                if ("CHF", (8, 10)) in places and amount in (("CHF", 8), ("CHF", 10)):
                    return False
                continue
            directions = {up for code, value, up in steps if value == amount and code in candidates}
            if directions and rises != falls and directions != {rises}:
                return False
            if len(candidates) == 1 and rises != falls and directions == {rises}:
                continue
            if not any(_fits(p, candidates, named, sentence) for p in places.get(amount, ())):
                return False
    return True


def _cause(
    text: str, sources: Sequence[str], names: Names, before: frozenset[str], steps: Steps
) -> str | None:
    """A separate statement must establish a proposal again, even if its neighbour did."""
    if not _amounts(text):
        return None
    places = _places(sources, names)
    foreign = proposed = invalid = follows = False
    vocabulary = frozenset()
    for sentence in _sentences(text):
        amounts = _amounts(sentence)
        only = [a for a in amounts if a in places and all(p.proposed for p in places[a])]
        source = frozenset().union(*(p.words for a in only for p in places[a]))
        vocabulary |= source - {"sind", "waren", "lag", "lagen", "liegt", "liegen", "reduziert"}
        form = _form(sentence, vocabulary, follows)
        if not amounts and follows and _FORECAST.search(sentence) and not _DECISION.search(sentence):
            # A forecast without an amount can connect the report to the next forecast.
            form = "forecast"
        if only:
            proposed = True
            invalid |= not form
        elif proposed and not form and not any(not p.proposed for a in amounts for p in places.get(a, ())):
            invalid = True
        follows = form in ("report", "forecast")
        foreign |= not _matches(sentence, names, before, places, steps)
        before = names(sentence) or before
    if foreign and not (proposed and names(text)):
        return attribution.UNCLEAR_SUBJECT
    return PROPOSED if invalid or foreign else None


def withheld(
    claims: Sequence[Mapping],
    rows: Sequence[Mapping],
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
) -> dict[int, attribution.Held]:
    """Check only visible claims that still depend on model judgements."""
    known = attribution.names(records)
    known["Taxe"] = "4700.00"

    def names(text: str) -> frozenset[str]:
        return attribution._named(text, positions, known)

    asked = frozenset(p["bag_code"] for p in positions)
    steps = _steps(positions)
    before, out = frozenset(), {}
    for row in rows:
        if row["where"] != "claims" or not row["released"]:
            continue
        index = row["index"]
        claim = claims[index]
        text = claim["text"]
        if row["confirmed_by"] != "brief":
            sources = [records[p]["text"] for p in claim.get("citations") or [] if p in records]
            if cause := _cause(text, sources, names, asked | before, steps):
                out[index] = attribution.Held(cause, tuple(sorted(asked | before)), rule=RULE)
                continue
        before = names(text) or before
    return out


def _steps(positions: Sequence[Mapping]) -> Steps:
    """By how many tax points the tariffs of the positions change, and whether they rise."""
    out = set()
    for position in positions:
        for step in product_evidence._steps(position):
            old, new = (product_evidence._decimal(value) for value in step)
            if old is not None and new is not None:
                out.add((position["bag_code"], ("TP", abs(new - old).normalize()), new > old))
    return frozenset(out)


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


def _amounts(text: str) -> set[Amount]:
    """The amounts in francs and in tax points, including a position number only
    beside its unit («1368.00 TP»)."""
    out = set()
    if _FEE.search(text):
        text, ranges = _RANGE.subn(" ", text)
        if ranges:
            out.add(("CHF", (8, 10)))
    for unit, rules in (("CHF", _MONEY), ("TP", _POINTS)):
        for rule in rules:
            for m in rule.finditer(text):
                for n, written in enumerate(m.groups(), 1):
                    beside = unit == "CHF" or n == len(m.groups())
                    if written and (beside or not ev.CODE.fullmatch(written)):
                        value = re.sub(r"['’]", "", written).replace(",", ".")
                        out.add((unit, Decimal(value).normalize()))
    return out
