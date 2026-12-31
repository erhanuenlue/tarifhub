"""The Change Analyst's evidence for a fresh answer: the brief's verified sources come first.

Used only by the product path of ``analyst_api`` (ADR-030). The research loop of
``evidence_agent`` (ADR-026), its prompts, bounds, checks and books stay as they are.

Why: the fixed top 5 of a fresh ranking can miss the commentary passages the brief has already
verified (D1 misses section 2.5), and a local model may never search. So the product path
- seeds the initial passages with the commentary passages the brief anchors to each position
  (``seed``), best first, one position at a time;
- runs a bounded follow-up search with the agent's own search tool, within its two rounds, for a
  selected position that no supplied passage names (``uncovered``, ``follow_up``,
  ``assemble``);
- states the brief's verified official changes beside the question (``facts``); and
- checks the answer before it is shown (``verify``): a negative statement that the verified
  evidence contradicts, a tax-point step the brief does not have, or a reason for a position
  whose reason the brief leaves open, taken from passages that do not name it, is withheld with
  its reason and never rewritten; per position it reports whether the official change, the
  commentary and an open reason come out as the brief has them.

The checks key on position numbers (and short designations) and on a few German cue words near a
negation; they are a guard against the contradiction seen on D1, not a judgement of correctness.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from itertools import combinations
from typing import TYPE_CHECKING

import change_evidence as ev
import evidence_search

if TYPE_CHECKING:
    from passage_links import InForce

# the agent condition's initial passages (evidence_agent.CONDITIONS["agent"]): run_case refuses more,
# so a continuation and the date of a change take places among the five
MAX_INITIAL = 5
CANDIDATES = 10  # seeded passages the five places are chosen from (assemble)
MAX_FOLLOW_UPS = 2  # follow-up searches use the loop's own two search rounds
PER_POSITION = 3  # passages one follow-up may add, best first, each naming its position
SHORT_DESIGNATION = (
    40  # a designation up to this length also names its position in a text
)
SHOWN_DESIGNATION = 60  # a designation is shortened to this length in the facts

NEGATIONS = frozenset(
    {
        "kein",
        "keine",
        "keinen",
        "keinem",
        "keiner",
        "keines",
        "nicht",
        "nichts",
        "fehlt",
        "fehlen",
        "fehlende",
        "fehlenden",
        "ohne",
        "weder",
    }
)
# Cue stems by what a negative statement denies, with how many words before (and after) a
# negation may stand. Checked in this order; the first contradiction found names the statement.
CUES = (
    ("change", ("änder", "geändert", "anpassung", "angepasst"), 3, 0),
    ("relationship", ("zusammenhang", "zusammenhäng", "verknüpf"), 5, 3),
    ("reason", ("begründ", "grund", "warum", "weshalb", "anlass"), 5, 3),
    ("validity", ("gültigkeit", "inkraft"), 5, 3),
    (
        "mention",
        (
            "erwähn",
            "genannt",
            "nennt",
            "nennen",
            "nennung",
            "bezieht",
            "bezug",
            "kommt",
            "betroffen",
            "hinweis",
        ),
        5,
        3,
    ),
)
REASONS = (
    "weil",
    "aufgrund",
    "wegen",
    "deshalb",
    "daher",
    "begründet",
    "begründung",
    "grund",
)
NUMBER = r"\d+(?:[.,]\d+)?"
UNIT = r"(?:TP|Taxpunkt(?:en?)?)"  # an amount's unit, in either form of a step
# the hyphens and dashes (a character class's content): the hyphen-minus, U+2010 to U+2015, the
# minus sign, and the small and the full-width hyphen-minus
DASHES = (
    "\\-\N{HYPHEN}-\N{HORIZONTAL BAR}\N{MINUS SIGN}\N{SMALL HYPHEN-MINUS}"
    "\N{FULLWIDTH HYPHEN-MINUS}"
)
HYPHEN = f"[{DASHES}]"
SIGNS = "+-\N{MINUS SIGN}"  # a sign that may stand directly before an amount
Readings = tuple[str, ...]  # the values an amount of a stated step may have (_amount)
# an amount of a step as written, with the signs, hyphens or dashes before it and any space after
# them: whether they are its sign, _amount decides
SIGNED = rf"(?:[+{DASHES}][\s+{DASHES}]*)?{NUMBER}"
STEPS = (  # "von 21.6 TP auf 16.6 TP", "Von 21.6 Taxpunkten auf 16.6", "21.6 Taxpunkte → 16.6"
    re.compile(rf"von\s+({SIGNED})\s*{UNIT}?\s+auf\s+({SIGNED})", re.IGNORECASE),
    re.compile(rf"({SIGNED})\s*(?:{UNIT}\s*)?(?:→|{HYPHEN}>)\s*({SIGNED})", re.IGNORECASE),
)
# two tax-point amounts joined by a hyphen or dash ("21.6-16.6 TP", "21.6 TP – 16.6 TP"): a
# range, a difference or a step, the mark leaves open which. The second carries the unit, which
# the first shares or repeats; a position number is no amount ("16.6 TP – 1368.00 steigt"), nor is
# a number that starts inside another, and a count or a date after a dash ("16.6 TP – 3 weitere
# Positionen", "16.6 TP – 1. Juli 2026") joins nothing
_TP_AMOUNT = rf"(?<![\d.,])(?!{ev.CODE.pattern}){NUMBER}"
JOINED_AMOUNTS = re.compile(
    rf"{_TP_AMOUNT}\s*(?:{UNIT}\s*)?{HYPHEN}\s*{_TP_AMOUNT}\s*{UNIT}\b", re.IGNORECASE
)
# what makes a pair of numbers a tax-point step: a TP unit or a word of a rise or fall in its
# sentence part ("sinkt", "Erhöhung"); a corrected legal reference ("SR 11.11 → 811.11") is none
_RISE_OR_FALL = r"sink|senk|sunken|steig|stieg|erhöh|reduz|reduk"
TP_CONTEXT = re.compile(rf"\bTP\b|taxpunkt|{_RISE_OR_FALL}", re.IGNORECASE)
# a word of a change ("Senkung", "geändert", "angepasst"): a sentence part without one that dates
# something before the compared editions dates the state before the change
CHANGE_WORD = re.compile(rf"{_RISE_OR_FALL}|änder|anpass|angepasst|berichtig", re.IGNORECASE)
CODE = ev.CODE  # one position-number pattern for the reader, the brief and this check
# where one statement of a step ends and the next begins: after a stated step at a comma (a
# decimal comma has no space after it), "und" or "sowie"; always at a semicolon or a sentence end
STEP_BOUNDARY = re.compile(r",\s+|\s+(?:und|sowie)\s+")
# a sentence end is not the period of a day ("per 1. Juli 2026")
HARD_BOUNDARY = re.compile(r";\s*|(?<!\b\d\.)(?<!\b\d\d\.)(?<=[.!?])\s+(?=[A-ZÄÖÜ«(])")
# what may stand between two positions named together ("die Positionen 4700.00 und 1368.00",
# "4700.00 (Auftragstaxe) bzw. 1368.00")
JOINED = re.compile(
    r"(?:[\s,()]|\b(?:und|sowie|oder|bzw|beziehungsweise|der|die|den|des|pos|position|positionen)"
    r"\b\.?)*",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class FollowUp:
    """One follow-up search for a position no supplied passage named."""

    position: str
    query: str
    outcome: str
    returned: tuple[str, ...]  # what the search tool returned, best first
    added: tuple[
        str, ...
    ]  # of those, the passages that name the position, at most PER_POSITION
    record: dict  # the search tool's publishable record


def short(designation: str | None, most: int = SHOWN_DESIGNATION) -> str:
    """A designation cut at a word boundary to ``most`` characters, marked when cut."""
    text = (designation or "").strip()
    if len(text) <= most:
        return text
    return text[: text.rfind(" ", 0, most)].rstrip() + " …"


def names(text: str, position: Mapping) -> bool:
    """The text names the position by its number, or by a short designation."""
    if re.search(rf"(?<![\d.]){re.escape(position['bag_code'])}(?![\d])", text):
        return True
    designation = (position.get("designation") or "").strip()
    return (
        6 <= len(designation) <= SHORT_DESIGNATION
        and designation.casefold() in text.casefold()
    )


def _mentions(
    text: str, positions: Sequence[Mapping]
) -> list[tuple[int, int, Mapping]]:
    """Where the text names each position (start, end): by number, or by a short designation
    (as names()). Offsets point into the text itself, also where casefolding changes its length
    ("ß")."""
    folded, origin = "", []
    for i, ch in enumerate(text):
        folded += ch.casefold()
        origin += [i] * len(ch.casefold())
    origin.append(len(text))
    found = []
    for p in positions:
        number = rf"(?<![\d.]){re.escape(p['bag_code'])}(?![\d])"
        found += [(m.start(), m.end(), p) for m in re.finditer(number, text)]
        designation = (p.get("designation") or "").strip().casefold()
        if 6 <= len(designation) <= SHORT_DESIGNATION:
            start = folded.find(designation)
            while start >= 0:
                found.append((origin[start], origin[start + len(designation)], p))
                start = folded.find(designation, start + 1)
    return found


# a number followed by its unit is an amount, never a position number ("1620.00 TP")
AMOUNT = re.compile(rf"{NUMBER}\s*(?:TP|Taxpunkten?)\b")
# words of a designation that say nothing about which position is meant
_COMMON = frozenset({"position", "positionen", "taxpunkte", "taxpunkten", "tarif"})


def _subjects(text: str, positions: Sequence[Mapping]) -> list[tuple[int, int, Mapping]]:
    """Every position the text names (start, end, position): a selected one by number or short
    designation, any other position number as a position of its own (it has no record here). A
    number inside an amount or a stated step is no position."""
    amounts = [m.span() for m in AMOUNT.finditer(text)]
    amounts += [m.span() for rule in STEPS for m in rule.finditer(text)]

    def inside(at: int) -> bool:
        return any(a <= at < b for a, b in amounts)

    selected = {p["bag_code"] for p in positions}
    found = [m for m in _mentions(text, positions) if not inside(m[0])]
    found += [
        (m.start(), m.end(), {"bag_code": m.group(0)})
        for m in CODE.finditer(text)
        if m.group(0) not in selected and not inside(m.start())
    ]
    return sorted(found, key=lambda m: m[:2])


def _designated(text: str, positions: Sequence[Mapping]) -> list[Mapping]:
    """The one selected position a word of whose designation the text uses (six letters or more,
    also inflected: "des Screenings"); none when no or several positions match."""

    def words(s: str) -> set[str]:
        return set(re.findall(r"[^\W\d_]{6,}", s.casefold())) - _COMMON

    used = words(text)
    found = [
        p
        for p in positions
        if any(u.startswith(w) for u in used for w in words(p.get("designation") or ""))
    ]
    return found if len(found) == 1 else []


def _amount(text: str, at: int, written: str) -> Readings:
    """The readings of an amount of a stated step. A sign written directly before it is part of it
    ("-21.6"; "+21.6" is 21.6). Marks that may be a sign or a dash (set apart from the number by a
    space, more than one, or a dash other than the hyphen-minus and the minus sign) give two
    readings, the bare number and its negative. A mark joined to the word or number before it
    ("19.0-21.6": a range or a difference) gives none: the amount is unknown."""
    marks, number = re.fullmatch(rf"(.*?)({NUMBER})", written, re.DOTALL).groups()
    if not marks:
        return (number,)
    before = text[at - 1] if at else " "
    if before.isalnum() or before in ".,":
        return ()
    if len(marks) == 1 and marks in SIGNS:
        return (number,) if marks == "+" else ("-" + number,)
    return (number, "-" + number)


def _paired_steps(
    text: str, positions: Sequence[Mapping]
) -> tuple[list[tuple[int, tuple[Readings, Readings], Mapping]], bool]:
    """Each tax-point step the text states, where it starts and the one position it is asserted
    for, and whether the wording leaves the position of a step open (then that step is not
    checkable). Each amount of a step is given by its readings (_amount).

    Positions named together ("die Positionen 4700.00 und 1368.00") form a group; steps stated one
    after the other form a run, which a comma, "und" or "sowie" after a step ends. A run belongs to
    the group named last before it, within its sentence part (a semicolon or a sentence end
    closes one). As many positions as steps pair in order (also "... beziehungsweise ..."); one
    step holds for each position of its group ("beide"); one position takes every step. A run
    whose group already took an earlier run (or that has none before it) takes the one selected
    position whose designation word its own words use, else that group, else the group named
    right after it, else the one position the whole text names (the one selected position when
    the text names none). Anything else leaves it open. A group named inside parentheses ("4700.00
    (nicht zu verwechseln mit 1368.00)") is an aside: it takes a run only when no other group can.
    A pair of numbers is a step only where its sentence part speaks of tax points or of a rise or
    fall (TP_CONTEXT).
    """
    hard = [m.end() for m in HARD_BOUNDARY.finditer(text)]
    bounds = [0, *hard, len(text)]
    context = [bool(TP_CONTEXT.search(text[a:b])) for a, b in zip(bounds, bounds[1:])]

    def part(at: int) -> int:
        return sum(1 for h in hard if h <= at)

    def aside(at: int) -> bool:
        return text.count("(", 0, at) > text.count(")", 0, at)

    groups: list[list] = []  # [start, end, positions, part, aside]
    for start, end, p in _subjects(text, positions):
        last = groups[-1] if groups else None
        if last and last[3] == part(start) and JOINED.fullmatch(text[last[1] : max(start, last[1])]):
            last[1] = max(last[1], end)
            if all(q["bag_code"] != p["bag_code"] for q in last[2]):
                last[2].append(p)
        else:
            groups.append([start, end, [p], part(start), aside(start)])
    soft = [m.start() for m in STEP_BOUNDARY.finditer(text)]
    runs: list[list] = []  # [start, end, steps, part]
    for m in sorted((m for rule in STEPS for m in rule.finditer(text)), key=lambda m: m.start()):
        if not context[part(m.start())]:
            continue
        step = (m.start(), (_amount(text, m.start(1), m[1]), _amount(text, m.start(2), m[2])))
        last = runs[-1] if runs else None
        if (
            last
            and last[3] == part(m.start())
            and not any(last[1] <= g[0] < m.start() for g in groups)
            and not any(last[1] <= s < m.start() for s in soft)
        ):
            last[1] = m.end()
            last[2].append(step)
        else:
            runs.append([m.start(), m.end(), [step], part(m.start())])
    everyone = list({p["bag_code"]: p for g in groups for p in g[2]}.values()) or list(positions)
    paired: list[tuple[int, tuple[Readings, Readings], Mapping]] = []
    left_open = False
    for n, (start, _, steps, where) in enumerate(runs):
        before = [g for g in groups if g[3] == where and g[1] <= start]
        before = [g for g in before if not g[4]] or before
        after = [
            g
            for g in groups
            if g[3] == where
            and g[0] >= start
            and all(r[0] > g[0] for r in runs[n + 1 :] if r[3] == where)
        ]
        after = [g for g in after if not g[4]] or after
        own = before and not any(r[0] >= before[-1][1] for r in runs[:n])
        if own:
            named = before[-1][2]
        else:
            since = max([r[1] for r in runs[:n] if r[3] == where] + [0])
            named = (
                _designated(text[since : runs[n][1]], positions)
                or (before[-1][2] if before else [])
                or (after[0][2] if after else [])
                or (everyone if len(everyone) == 1 else [])
            )
        if len(named) == len(steps):
            paired += [(at, step, p) for (at, step), p in zip(steps, named, strict=True)]
        elif len(steps) == 1:
            paired += [(*steps[0], p) for p in named]
        elif len(named) == 1:
            paired += [(at, step, named[0]) for at, step in steps]
        else:
            left_open = True
        left_open = left_open or not named
    return paired, left_open


def _numbered(text: str, position: Mapping) -> bool:
    return bool(
        re.search(rf"(?<![\d.]){re.escape(position['bag_code'])}(?![\d])", text)
    )


def _steps(position: Mapping) -> list[tuple[str, str]]:
    return [
        (c["from_value"], c["to_value"])
        for c in position.get("changes") or []
        if c.get("field") == "tax_points"
    ]


_EXPECTED_STEP = re.compile(rf"^\s*({NUMBER})\s*->\s*({NUMBER})\s*$")


def _edition_steps(position: Mapping) -> list[tuple[str | None, str | None, str | None]]:
    """The position's own edition steps, each with the edition that applies it (the effective date
    it carries): every edition's own step from the frozen records (the brief's tax_point_steps, an
    edition between the two compared ones included, however its amendment prints the values); a
    brief built without them gives the steps its amendment checks print, else the net change where
    one edition alone applies the position's change. A net change across several editions is no
    edition's step: it carries no edition and no date (_has_step still has it)."""
    found = [
        (s["from_value"], s["to_value"], s["edition"])
        for s in position.get("tax_point_steps") or []
    ] or [
        (m[1], m[2], c.get("edition"))
        for c in position.get("checks") or []
        if c.get("source") == "official_amendment"
        and (m := _EXPECTED_STEP.match(str(c.get("expected") or "")))
    ]
    if found:
        return found
    editions = _change_editions(position)
    return [(a, b, editions[0]) for a, b in _steps(position)] if len(editions) == 1 else []


def _change_editions(position: Mapping) -> list[str]:
    """The editions from which the brief applies the position's change: each edition whose
    amendment the brief checks for it, and the later edition's effective date (none for a removed
    position the later edition no longer lists)."""
    found = {
        c.get("edition")
        for c in position.get("checks") or []
        if c.get("source") == "official_amendment" and c.get("edition")
    } | {s["edition"] for s in position.get("tax_point_steps") or []}
    if position.get("valid_from"):
        found.add(position["valid_from"])
    return sorted(found)


def _has_step(position: Mapping, a: str | None, b: str | None) -> bool:
    """The brief has the step a → b for the position: an edition's own step, or the net change
    across the compared editions (an absent value matches no number)."""
    stated = (_decimal(a), _decimal(b))
    known = [(x, y) for x, y, _ in _edition_steps(position)] + _steps(position)
    return None not in stated and any(stated == (_decimal(x), _decimal(y)) for x, y in known)


def _dated_editions(position: Mapping) -> list[str]:
    """The editions from which the brief applies the position's change, for a date stated without
    a step: those of its own edition steps; for a text change, or a change that no edition step
    dates, the editions of _change_editions as well."""
    own = {e for *_, e in _edition_steps(position) if e}
    if own and not position.get("text_changes"):
        return sorted(own)
    return sorted(own | set(_change_editions(position)))


def _has(text: str, value: str) -> bool:
    whole, _, part = str(value).partition(".")
    pattern = re.escape(whole) + (rf"[.,]{re.escape(part)}" if part else "")
    return bool(re.search(rf"(?<![\d.,]){pattern}(?![\d])", text))


def _priority(position: Mapping, anchor: Mapping, text: str) -> int:
    states = any(_has(text, a) and _has(text, b) for a, b in _steps(position))
    noted = any(n and n[:60] in text for n in position.get("notes") or [])
    return (
        4 * states
        + 2 * (anchor.get("match") == "number")
        + (anchor.get("part") == "sentence")
        + noted
    )


def _of_others(code: str, record: Mapping) -> bool:
    """Whether the passage stands in a section whose heading names positions, but not this one. A
    heading that names no position belongs to nobody else."""
    named = re.findall(r"\b\d{4}\.\d{2}\b", record.get("section_title") or "")
    return bool(named) and code not in named


def seed(  # noqa: PLR0913 - the positions, their passages and two ways to order them
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
    editions: Sequence[str],
    limit: int = MAX_INITIAL,
    first: Sequence[Sequence[str]] | None = None,
    own_first: bool = False,
) -> list[str]:
    """The commentary passages to start from, taken one position at a time until `limit`, so
    every selected position keeps its own evidence within the budget whatever the order.

    Per position: first the passages in `first` (a persisted comparison's reason and statement
    sentences, from the section reading), then the brief's anchors, best first: a sentence stating
    the position's own step, then one the brief notes, then by number before designation and
    sentence before heading.

    `own_first` keeps that order and puts the passages of sections headed with other positions
    behind the rest. The section reading links a sentence to every position it states a reason for,
    so for 4700.00 it linked three of section 2.5, «Position 1368.00», and they took the places of
    section 2.4, where the reasons for 4700.00 stand."""
    queues = []
    for n, position in enumerate(positions):
        best: dict[str, tuple] = {}
        anchors = [
            *(position.get("commentary") or []),
            *(position.get("content") or []),
        ]
        for k, anchor in enumerate(anchors):
            pid = anchor.get("passage_id")
            if pid not in records or records[pid]["edition"] not in editions:
                continue
            key = (
                -_priority(position, anchor, records[pid]["text"]),
                records[pid]["page"],
                k,
            )
            best[pid] = min(best.get(pid, key), key)
        anchored = [pid for pid, _ in sorted(best.items(), key=lambda item: item[1])]
        given = [pid for pid in (first[n] if first else ()) if pid in records]
        queue = list(dict.fromkeys([*given, *anchored]))
        if own_first:
            queue.sort(key=lambda pid: _of_others(position["bag_code"], records[pid]))
        queues.append(queue)
    chosen: list[str] = []
    while len(chosen) < limit and any(queues):
        for queue in queues:
            while queue and queue[0] in chosen:
                queue.pop(0)
            if queue and len(chosen) < limit:
                chosen.append(queue.pop(0))
    return chosen


def uncovered(
    positions: Sequence[Mapping],
    supplied: Sequence[str],
    records: Mapping[str, Mapping],
) -> list[Mapping]:
    """The selected positions that no supplied passage names or carries by content (the
    brief's content anchors: section 4.1 for 6107.35)."""
    return [
        p
        for p in positions
        if not any(
            names(records[pid]["text"], p) or pid in _content_ids(p) for pid in supplied
        )
    ]


def _anchored(position: Mapping) -> set[str]:
    """The passages the brief anchors to the position, by commentary or by content."""
    return {
        a.get("passage_id")
        for a in [*(position.get("commentary") or []), *(position.get("content") or [])]
    }


def _content_ids(position: Mapping) -> set[str]:
    """The passages the brief links to the position by the content of its text change."""
    return {a.get("passage_id") for a in position.get("content") or []}


def _carried(position: Mapping) -> str:
    """Where the brief finds the position's text change by content, for the facts."""
    content = position.get("content") or []
    sections = list(dict.fromkeys((a["section"], a["page"]) for a in content))
    words = ", ".join(sorted({w for a in content for w in a.get("matched") or []}))
    where = ", ".join(f"{s} (S. {p})" for s, p in sections)
    verb = "beschreiben" if len(sections) > 1 else "beschreibt"
    plural = "Abschnitte" if len(sections) > 1 else "Abschnitt"
    return f"{plural} {where} {verb} die Änderung über ihren Inhalt («{words}»)"


def follow_up(  # noqa: PLR0913 - the search tool takes its bounds by keyword
    positions: Sequence[Mapping],
    supplied: Sequence[str],
    editions: Sequence[str],
    *,
    retriever,
    records: Mapping[str, Mapping],
    limits: evidence_search.SearchLimits,
    rounds: int = MAX_FOLLOW_UPS,
) -> list[FollowUp]:
    """One search per position, in the order selected, with the agent's search tool and at most
    ``rounds`` of them; only returned passages that name the position are added."""
    state = evidence_search.SearchState(
        permitted=tuple(editions), supplied=tuple(supplied)
    )
    done = []
    for position in positions[: max(0, rounds)]:
        code = position["bag_code"]
        designation = (position.get("designation") or "").strip()
        query = (
            f"{code} {designation}"
            if 6 <= len(designation) <= SHORT_DESIGNATION
            else code
        )
        result = evidence_search.search_commentary(
            {
                "query": query,
                "seeking": f"Kommentarstellen, die die Position {code} nennen",
            },
            state,
            retriever=retriever,
            passages=records,
            limits=limits,
        )
        added = tuple(
            pid for pid in result.passages if names(records[pid]["text"], position)
        )[:PER_POSITION]
        done.append(
            FollowUp(code, query, result.outcome, result.passages, added, result.record)
        )
        # only what is added counts as supplied for the next follow-up
        state = replace(result.state, supplied=state.supplied + added)
    return done


def linking(
    positions: Sequence[Mapping], seeded: Sequence[str], records: Mapping[str, Mapping]
) -> list[str]:
    """The seeded passages that document a link between two of the selected positions."""
    pairs = list(combinations(positions, 2))
    return [p for p in seeded if any(_link(records[p]["text"], *pair) for pair in pairs)]


def assemble(  # noqa: PLR0913 - the selected positions and their passages by keyword
    seeded: Sequence[str],
    follow_ups: Sequence[FollowUp],
    ranking: Sequence[str],
    limit: int = MAX_INITIAL,
    *,
    positions: Sequence[Mapping],
    first: Sequence[Sequence[str]] | None = None,
    validity: Sequence[str | None] = (),
    continued: Mapping[str, str] | None = None,
    linking: Sequence[str] = (),
) -> list[tuple[str, str]]:
    """The initial passages with how each came, ``limit`` in all. Their places go, in this order,

    1. to one seeded passage of each position and the passages that date the positions' changes
       (``validity``, passage_links.validity), chosen together so that as many dates as possible
       fit (``_own_and_dates``);
    2. to the first follow-up find of a position without a seeded passage;
    3. to the passages that link two selected positions (``linking``), the remaining follow-up
       finds, the seed's tail and the fresh ranking.

    So follow-up finds never push out a position's only verified passage or its date. Where the
    selection needs more than ``limit`` places, each position keeps a passage of its own and the
    last positions' dates are left out.

    A passage that ends its page in an open sentence and the one that continues it (``continued``,
    passage_links.continuations) are supplied together, in reading order, or not at all. Both
    count; where only one place is left, the next passage takes it.

    A seeded passage belongs to a position when ``seed`` took it from that position's ``first``
    passages or the brief's anchors. Listed by origin: the brief's passages in seed order, the
    dates, the follow-ups' finds, then the ranking's."""
    continued = continued or {}
    begun = {after: pid for pid, after in continued.items()}
    found: dict[str, list[str]] = {}
    for done in follow_ups:
        found.setdefault(done.position, []).extend(
            pid for pid in done.added if pid not in seeded
        )
    adds = list(dict.fromkeys(pid for finds in found.values() for pid in finds))
    dates = list(dict.fromkeys(pid for pid in validity if pid))

    def unit(pid: str) -> list[str]:
        """The passage with the one it goes on from and the one that continues it."""
        group = [pid]
        while (before := begun.get(group[0])) and before not in group:
            group.insert(0, before)
        while (after := continued.get(group[-1])) and after not in group:
            group.append(after)
        return group

    anchored = []
    for n, position in enumerate(positions):
        own = {*(first[n] if first else ()), *_anchored(position)}
        anchored.append([pid for pid in seeded if pid in own])
    taken = _own_and_dates(seeded, [q for q in anchored if q], dates, unit, limit)

    def take(pid: str) -> bool:
        group = {*unit(pid)}
        if len(taken | group) > limit:
            return False
        taken.update(group)
        return True

    for position, queue in zip(positions, anchored, strict=True):
        finds = found.get(position["bag_code"], [])
        if not queue and not taken & set(finds):
            any(take(pid) for pid in finds)  # the best one that fits
    ranked = [pid for pid in dict.fromkeys(ranking) if pid not in {*seeded, *dates, *adds}]
    for pid in [*linking, *adds, *seeded, *ranked]:
        take(pid)
    origins = [(seeded, "brief"), (dates, "validity"), (adds, "followup"), (ranked, "initial")]
    origin = {pid: how for pids, how in reversed(origins) for pid in pids}
    # a passage of the brief that dates a change stays in its place and is named for the date
    origin |= dict.fromkeys(dates, "validity")
    chosen: dict[str, str] = {}
    for pid in dict.fromkeys(pid for pids, _ in origins for pid in pids):
        if pid in taken and pid not in chosen:
            group = unit(pid)
            for p in group:  # the beginning of a passage's text comes as the passage does
                begins = group.index(p) < group.index(pid)
                chosen[p] = origin.get(p, origin[pid] if begins else "continuation")
    return list(chosen.items())


def _own_and_dates(
    seeded: Sequence[str],
    queues: Sequence[Sequence[str]],
    dates: Sequence[str],
    unit: Callable[[str], list[str]],
    limit: int,
) -> set[str]:
    """The places of the positions' own passages (one of each queue) and of the dates: as many
    positions as possible have a passage, then as many dates as possible fit, then each position's
    passage is its best one. Every choice of seeded passages is tried (``seed`` gives at most ten)."""
    chosen: tuple[tuple, set[str]] | None = None
    for size in range(min(len(seeded), limit) + 1):
        for own in combinations(seeded, size):
            places = {p for pid in own for p in unit(pid)}
            if len(places) > limit:
                continue
            ranks = [
                next((n for n, pid in enumerate(queue) if pid in places), None) for queue in queues
            ]
            # the dates that take the fewest places first, then in the order selected
            for pid in sorted(dates, key=lambda d: len({*unit(d)} - places)):
                if len(places | {*unit(pid)}) <= limit:
                    places |= {*unit(pid)}
            key = (
                sum(rank is None for rank in ranks),
                -sum(pid in places for pid in dates),
                [len(seeded) if rank is None else rank for rank in ranks],
                size,
            )
            if chosen is None or key < chosen[0]:
                chosen = key, places
    return chosen[1] if chosen else set()


def _amendment_page(position: Mapping) -> int | None:
    pages = [
        c.get("page")
        for c in position.get("checks") or []
        if c.get("source") == "official_amendment" and c.get("status") == "confirmed"
    ]
    return pages[0] if pages else None


def _coverage(position: Mapping, part: str) -> str | None:
    for item in position.get("coverage") or []:
        if item.get("part") == part:
            return item.get("status")
    return None


def _summary(position: Mapping, excerpts: Mapping[str, Sequence]) -> str:
    """The position's official change and the amendment's page, as the checks' reasons give it."""
    page = _amendment_page(position)
    return _changes(position, excerpts) + (f"; Änderungsdokument S. {page}" if page else "")


def _changes(position: Mapping, excerpts: Mapping[str, Sequence]) -> str:
    """The position's change as the brief has it, without its source."""
    parts = [
        f"Taxpunkte {a if a is not None else 'neu'} → {b if b is not None else 'entfällt'}"
        for a, b in _steps(position)
    ]
    if not parts and position.get("status") == "unchanged":
        parts.append("Taxpunkte unverändert")
    for change in position.get("changes") or []:
        if change.get("field") != "tax_points":
            parts.append(
                f"{change['field']} {change['from_value']} → {change['to_value']}"
            )
    texts = position.get("text_changes") or []
    shown = list(excerpts.get(position["bag_code"], [])) or [
        (t.get("from_text"), t.get("to_text")) for t in texts
    ]
    for change, (before, after) in zip(texts, shown, strict=False):
        parts.append(
            f"Text der Spalte {change['column']} geändert: «{before}» → «{after}»"
        )
    if not parts:
        parts.append(f"Status {position.get('status')}")
    return "; ".join(parts)


# a sentence ends at . ! or ? before a capital, never at the period of a day ("per 1. Juli 2025")
# Abbreviations of the commentary that end in a full stop but end no sentence ("Pos.-Nr.",
# "Vitamin B12 bzw. Cobalamin", "Art. 13", "S. 25"); a sentence never ends after one of them.
ABBREVIATIONS = (
    "Abs", "Art", "Bst", "Kap", "Nr", "Pos", "S", "Ziff", "bspw", "bzw", "ca", "d.h", "gem",
    "inkl", "lit", "resp", "sog", "u.a", "vgl", "z.B",
)
_AFTER_ABBREVIATION = "".join(rf"(?<!\b{re.escape(a)}\.)" for a in ABBREVIATIONS)
# A sentence ends at ".", "!" or "?" before a capital, a quote, a bracket or a number (a list of
# numbers after a sentence starts a piece of its own), but not after an ordinal ("1. Juli") or an
# abbreviation. A bullet ("•") ends the piece before it too (Codex review of #178, finding 2).
SENTENCE_END = re.compile(
    rf"(?<!\b\d\.)(?<!\b\d\d\.){_AFTER_ABBREVIATION}(?<=[.!?])\s+(?=[A-ZÄÖÜ«(\d])|\s*•\s*"
)
_POSITION_NUMBER = re.compile(r"\b\d{4}\.\d{2}\b")
# a table row read as text: a position number followed by a bare figure of its next column
_TABLE_ROW = re.compile(r"\b\d{4}\.\d{2}\s+\d{1,3}(?=\s|$)")
_ENDS_ABBREVIATED = re.compile(rf"\b(?:{'|'.join(re.escape(a) for a in ABBREVIATIONS)})\.$")


def whole_sentence(text: str) -> bool:
    """The piece is one whole sentence of prose (issue #175, point 2): it starts with a capital or
    a quote, ends with a full stop, "!" or "?" (an abbreviation's stop does not count), holds no
    table row and is mostly words, not a list of numbers. Its quotation marks are balanced: a
    piece cut inside a quoted title is no sentence (Codex review of #178, finding 3)."""
    piece = text.strip()
    tokens = piece.split()
    words = [t for t in tokens if re.search(r"[A-Za-zÄÖÜäöüß]{2}", t)]
    return (
        bool(re.match(r"[A-ZÄÖÜ«„]", piece))
        and bool(re.search(r"[.!?][»“\")]?$", piece))
        and not _ENDS_ABBREVIATED.search(piece)
        and not _TABLE_ROW.search(piece)
        and len(_POSITION_NUMBER.findall(piece)) * 2 <= len(words)
        and len(words) * 2 > len(tokens)
        and piece.count("«") == piece.count("»")
        and piece.count("„") == piece.count("“")
    )


NOT_A_GAP = (
    "Ein so belegter Zusammenhang ist keine Lücke und kein offener Prüfpunkt: nenne ihn nicht in "
    "missing_evidence. missing_evidence darf leer sein, wenn nichts anderes fehlt."
)


def _link(text: str, p: Mapping, q: Mapping) -> str | None:
    """The first whole sentence of the text that names both positions."""
    return next(
        (
            s.strip()
            for s in SENTENCE_END.split(text)
            if whole_sentence(s) and names(s, p) and names(s, q)
        ),
        None,
    )


def _documented_links(
    positions: Sequence[Mapping], passages: Sequence[Mapping]
) -> list[str]:
    """Per pair of selected positions, each supplied passage with a whole sentence
    (``whole_sentence``) that names both (``names``, as the check of a denied relationship reads
    them), quoted; then that such a link is no gap (issue #175: the local model listed a link one
    passage states as missing). A list of numbers or a table row that names both is no sentence
    and documents no link."""
    lines = []
    for p, q in combinations(positions, 2):
        for passage in passages:
            sentence = _link(passage["text"], p, q)
            if sentence:
                lines.append(
                    f"Belegter Zusammenhang: Passage {passage['passage_id']} nennt "
                    f"{p['bag_code']} und {q['bag_code']} zusammen: «{sentence}»"
                )
    return [*lines, NOT_A_GAP] if lines else []


ONLY_PASSAGES = (
    "Stütze Aussagen zu Zusammenhang, Begründung und Gültigkeit nur auf die Passagen; was sie "
    "nicht belegen, nenne in missing_evidence."
)
# How a statement is written (issues #184 and #189): the release gate reads each statement against
# its citations, so a source belongs in them and not in the text; what the passage restricts, a
# statement that leaves it out does not say; a reason holds for what the passage ties it to.
FIXED_FORM = (
    "Nenne die amtliche Änderung einer Position genau mit ihrem Satz in fester Form, als eigene "
    "Aussage und ohne jeden Zusatz im Text: keine Quelle, keine Seite, kein Datum, keine "
    "Begründung. Zitiere dazu die Passage, die diesen Schritt nennt; nennt ihn keine, lass die "
    "Zitierung leer."
)
CITE_THE_DATE = "Zitiere für das Inkrafttreten diese Passage."
RULES = (
    "Schreibe keine Quellenangabe in den Text einer Aussage: keine Passagen-ID, keine Seitenzahl, "
    "keine Abschnittsnummer, kein Datum der Ausgabe und keinen Dokumenttitel. Die Zitierung nennt "
    "die Quelle. Wo die Ausgabe wichtig ist, sage «in der neuen Ausgabe» oder «zuvor».",
    "Gib Einschränkungen, Bedingungen und Vorbehalte der Passagen mit wieder (etwa «im "
    "Zusammenhang mit …», «bei rund der Hälfte», «vorsichtig geschätzt», «scheint plausibel», "
    "«häufig», «etwa mittels»); ohne sie sagt die Aussage mehr als die Passage.",
    "Verbinde eine Begründung, einen Zweck oder eine Folge nur mit dem, worauf die Passage sie "
    "bezieht; Begründungen für verschiedene Dinge gehören in getrennte Aussagen, was zum selben "
    "Gegenstand gehört, in eine.",
)


def facts_version() -> str:
    """The version of the facts' constant texts, recorded with every run: the number of their
    layout and a hash of their wording."""
    said = "\n".join([ONLY_PASSAGES, NOT_A_GAP, FIXED_FORM, CITE_THE_DATE, *RULES])
    return f"facts/2 {hashlib.sha256(said.encode()).hexdigest()[:12]}"


def _unconfirmed_officially(position: Mapping) -> str | None:
    """What the brief says about an official source that contradicts the position's change or
    leaves it open (the amendment, the full lists), or None when neither is the case."""
    said = [
        item.get("detail") or ("Widerspruch." if item["status"] == "conflict" else "Offen.")
        for item in position.get("coverage") or []
        if item.get("part") in ("official_amendment", "list_pdf")
        and item.get("status") in ("conflict", "open")
    ]
    return " ".join(said) or None


def _fact(position: Mapping, excerpts: Mapping[str, Sequence]) -> str:
    """One position's line of the facts: its change, and what the commentary says of it."""
    designation = short(position.get("designation"))
    line = f"- {position['bag_code']}" + (f" ({designation})" if designation else "")
    line += f": {_changes(position, excerpts)}."
    if not position.get("commentary") and position.get("content"):
        line += f" Keine Kommentarstelle nennt diese Position; {_carried(position)}."
    elif not position.get("commentary"):
        line += " Keine Kommentarstelle nennt diese Position"
        line += (
            "; ihre Begründung ist offen." if _coverage(position, "reason") == "open" else "."
        )
    return line


def _forms(positions: Sequence[Mapping]) -> list[str]:
    """Each officially confirmed step as the one sentence the code confirms in an answer."""
    import brief_confirmation  # noqa: PLC0415 - it reads this module's steps

    forms = [form for p in positions if (form := brief_confirmation.fixed_form(p))]
    return [*(f"Satz in fester Form: «{form}»" for form in forms), FIXED_FORM] if forms else []


def _date_line(date: InForce) -> str:
    """Where a supplied passage says from when a change applies, in its own words."""
    of = "der Position" if len(date.positions) == 1 else "der Positionen"
    tied = f" {of} {' und '.join(date.positions)}" if date.positions else ""
    return (
        f"Belegtes Inkrafttreten{tied}: Passage {date.passage_id} (Abschnitt {date.section}) nennt "
        f"«{date.sentence}» {CITE_THE_DATE}"
    )


def facts(
    positions: Sequence[Mapping],
    excerpts: Mapping[str, Sequence],
    follow_ups: Sequence[FollowUp],
    *,
    passages: Sequence[Mapping] = (),
    in_force: Sequence[InForce] = (),
) -> str:
    """The brief's verified official changes, stated beside the question (German), each confirmed
    step also as the sentence the code confirms (``brief_confirmation.fixed_form``); then when the
    changes apply by the supplied passages (``in_force``, passage_links), how a statement is
    written (``RULES``) and the links the supplied ``passages`` document between the selected
    positions. Nothing for no position. A change whose official confirmation is in conflict or open
    is stated apart and never called verified: its values come from the frozen records, and the
    brief's own words say what is unresolved."""
    if not positions:
        return ""
    doubts = {p["bag_code"]: _unconfirmed_officially(p) for p in positions}
    verified = [p for p in positions if not doubts[p["bag_code"]]]
    lines = []
    if verified:
        lines.append(
            "Verifizierte Angaben des Briefs (deterministisch aus den amtlichen Dokumenten "
            "geprüft; sie sind keine Passagen und werden nicht zitiert):"
        )
        lines += [_fact(p, excerpts) for p in verified]
        lines += _forms(verified)
        lines.append(f"Widersprich diesen Angaben nicht. {ONLY_PASSAGES}")
    if len(verified) < len(positions):
        lines.append(
            "Nicht amtlich bestätigte Angaben des Briefs (aus den eingefrorenen Fassungen; sie sind "
            "keine Passagen und werden nicht zitiert; stelle sie nicht als gesichert dar):"
        )
        lines += [
            f"{_fact(p, excerpts)} Stand der amtlichen Prüfung: {doubts[p['bag_code']]}"
            for p in positions
            if doubts[p["bag_code"]]
        ]
        if not verified:
            lines.append(ONLY_PASSAGES)
    lines += [*map(_date_line, in_force), *RULES]
    # the service's follow-ups are no verified fact and no evidence: said apart (review S6)
    for done in follow_ups:
        lines.append(
            f"Nachsuche des Dienstes (nicht des Modells) nach «{done.query}»: "
            + (
                f"{len(done.added)} Kommentarstelle(n), die die Position nennen, wurden ergänzt."
                if done.added
                else "fand keine Kommentarstelle, die die Position nennt; das ist keine "
                "verifizierte Angabe und kein Beleg."
            )
        )
    return "\n".join([*lines, *_documented_links(positions, passages)])


def _words(text: str) -> list[str]:
    return re.findall(r"\d+(?:\.\d+)*|\w+", text.casefold())


MENTION_REACH = 4  # words between a mention verb and the position it denies


def _near(
    words: list[str], stems: tuple[str, ...], position: Mapping, reach: int
) -> bool:
    """The position's number (or one-word designation) stands within ``reach`` words of a cue."""
    own = {
        position["bag_code"].casefold(),
        (position.get("designation") or "").casefold(),
    }
    cues = [
        n
        for n, w in enumerate(words)
        if any(w.startswith(s) or (len(s) > 5 and s in w) for s in stems)
    ]
    spots = [n for n, w in enumerate(words) if w in own]
    return any(abs(c - s) <= reach for c in cues for s in spots)


QUESTIONS = frozenset(
    {
        "welche",
        "welcher",
        "welches",
        "welchen",
        "wie",
        "ob",
        "was",
        "warum",
        "wann",
        "wer",
        "wo",
        "weshalb",
        "wieso",
    }
)


def _negated(words: list[str], stems: tuple[str, ...], before: int, after: int) -> bool:
    """A cue word with a negation near it; a negation followed by a question word ("nennen nicht,
    welche ...") names an open question, not a denial."""
    for n, word in enumerate(words):
        if any(word.startswith(s) or (len(s) > 5 and s in word) for s in stems):
            for m in range(max(0, n - before), min(len(words), n + 1 + after)):
                if m == n or words[m] not in NEGATIONS:
                    continue
                if m + 1 < len(words) and words[m + 1] in QUESTIONS:
                    continue
                return True
    return False


def _decimal(value: str | None) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(value.replace(",", ".")).normalize()
    except InvalidOperation:
        return None


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ«(])", text) if s.strip()]


TARIFF = ("tarif", "taxpunkt")
# A claim about from when a change applies (UC3): its citations are checked against the position.
VALIDITY_CLAIM = re.compile(
    r"in kraft|inkrafttret|gültig|gilt ab|gelten ab|anwendbar ab", re.IGNORECASE
)
# Words that make a denied change about more than the tariff ("keine Änderung der Texte oder
# Tarifpunkte"): such a denial is checked against the text changes too.
TEXTUAL = (
    "text",
    "spalte",
    "wortlaut",
    "formulierung",
    "limitation",
    "bemerkung",
    "kumulierbar",
    "verweis",
)
# A demonstrative that points back to the position the claim named before ("Die Passagen belegen
# keine Änderung dieser Position."): a denied change in such a sentence concerns that position.
ANAPHORA = re.compile(
    r"\b(?:diese[rsnm]?|derselben|dieselbe)\s+Position\b", re.IGNORECASE
)
CHANGE_STEMS = CUES[0][1]
CHANGE_VERBS = ("geändert", "verändert", "angepasst", "ändert", "änderte")


def denies_change(words: list[str]) -> bool:
    """A sentence denies a change: a negation just before a change word ("keine Änderung",
    "nicht geändert"), or a negated statement whose "dass" clause holds one ("Es gibt keine Belege
    dafür, dass sich ... etwas geändert hat")."""
    if _negated(words, CHANGE_STEMS, 3, 0):
        return True
    for n, word in enumerate(words):
        if word not in NEGATIONS or (n + 1 < len(words) and words[n + 1] in QUESTIONS):
            continue
        rest = words[n + 1 :]
        if "dass" in rest:
            # only a change verb denies the change itself; a change noun ("dass die Änderung im
            # Rahmen des Handbuchs erfolgt ist") is a property of the change, an open point
            clause = rest[rest.index("dass") + 1 :]
            if any(w.startswith(CHANGE_VERBS) for w in clause):
                return True
    return False


def _textual(words: list[str], positions: Sequence[Mapping]) -> bool:
    columns = {
        c["column"].casefold()[:10]
        for p in positions
        for c in p.get("text_changes") or []
    }
    return any(
        w.startswith(TEXTUAL) or any(w.startswith(c) for c in columns) for w in words
    )


def _changed(named: list[Mapping], *, tariff: bool) -> list[Mapping]:
    """The named positions the brief shows changed: by a tax-point step, or (unless the statement
    is about the tariff alone) by a text change or a status other than unchanged."""
    return [
        p
        for p in named
        if _steps(p)
        or (
            not tariff
            and (p.get("text_changes") or p.get("status") not in (None, "unchanged"))
        )
    ]


def _contradiction(  # noqa: PLR0913 - the evidence by keyword
    kind: str,
    named: list[Mapping],
    supplied: Sequence[str],
    records: Mapping[str, Mapping],
    *,
    excerpts: Mapping[str, Sequence] | None = None,
    tariff: bool = False,
) -> str | None:
    """Why the verified evidence contradicts a statement denying ``kind`` for ``named``; a
    denied change of the tariff (``tariff``) is checked against tax-point steps only."""
    if kind == "change":
        changed = _changed(named, tariff=tariff)
        if changed:
            return (
                "Der Brief belegt: "
                + "; ".join(
                    f"{p['bag_code']}: {_summary(p, excerpts or {})}" for p in changed
                )
                + "."
            )
    if kind == "relationship" and len(named) >= 2:
        together = []
        for p, q in combinations(named, 2):
            both = [
                pid
                for pid in supplied
                if names(records[pid]["text"], p) and names(records[pid]["text"], q)
            ]
            if not both:
                return None
            together.append(
                f"Passage {both[0]} nennt {p['bag_code']} und {q['bag_code']} zusammen"
            )
        return "; ".join(together) + "."
    if (
        kind == "reason"
        and named
        and all(_coverage(p, "reason") == "found" for p in named)
    ):
        return (
            "Der Brief findet die Begründung im eigenen Abschnitt von "
            + ", ".join(p["bag_code"] for p in named)
            + "."
        )
    if (
        kind == "validity"
        and named
        and all(_coverage(p, "in_force") == "supported" for p in named)
    ):
        return (
            "Der Brief belegt das Inkrafttreten im eigenen Abschnitt von "
            + ", ".join(p["bag_code"] for p in named)
            + "."
        )
    if kind == "mention" and named:
        where = {
            p["bag_code"]: [pid for pid in supplied if names(records[pid]["text"], p)]
            for p in named
        }
        if all(where.values()):
            return (
                "Die gelieferten Passagen nennen "
                + "; ".join(
                    f"{code} ({', '.join(pids)})" for code, pids in where.items()
                )
                + "."
            )
    return None


def _form(words: str) -> re.Pattern:
    """A statement form: these words in this order and no others, a position number at ``{a}``,
    ``{b}`` and ``{own}``, and a full stop or none at the end."""
    number = {name: f"(?P<{name}>{CODE.pattern})" for name in ("a", "b", "own")}
    return re.compile(words.replace(" ", r"\s+").format(**number) + r"\.?")


# Two statements of the three-position control (run ca-20261212T185233Z-3aeac273) are true of a
# position whose tariff stayed while its Limitationen text changed. The rules below read each as
# denying that text change, because a word about the text stands in the same sentence. A rule that
# reads the tariff's clause apart from the rest also lets false statements pass (a position only
# compared with, a second negation, a pronoun for the text, a next sentence that carries the
# denial on), so each statement has a closed form: the whole statement is these words, and the
# brief must confirm everything the form says (_link_open, _text_change_only). Any other wording
# keeps the reading of the rules below.
LINK_OPEN_TARIFF_KEPT = _form(
    "Es fehlt eine (?:direkte )?Erklärung für den (?:dokumentierten )?Zusammenhang zwischen den "
    "Änderungen bei (?:den )?Position(?:en)? {a} und {b}, (?:da|weil) (?:die )?Position {own} "
    "keine Änderung im Tarif hat"
    "(?P<editorial> und die Änderung in der Limitation (?:nur|lediglich) eine Redaktionssache ist)?"
)
TEXT_CHANGE_NOT_TARIFF = _form(
    "Es fehlt (?:eine Belegung|ein Beleg) für die Aussage, dass die Änderung in der Limitation von "
    "(?:Position )?{own} eine Änderung des Tarifs darstellt, (?:da|weil) die verifizierten Angaben "
    "besagen, dass der Tarif unverändert bleibt"
)


def _tariff_kept(position: Mapping) -> bool:
    """The brief keeps the position in the later edition and shows no tax-point step of it."""
    return position.get("status") in (None, "unchanged") and not _steps(position)


def _limitation_changed(position: Mapping) -> bool:
    """The brief shows a change of the position's Limitationen text."""
    return any(
        c["column"].casefold().startswith("limitation")
        for c in position.get("text_changes") or []
    )


def _link_open(
    text: str,
    named: Sequence[Mapping],
    supplied: Sequence[str],
    records: Mapping[str, Mapping],
) -> bool:
    """The statement has the form LINK_OPEN_TARIFF_KEPT and the brief confirms each thing it says:
    both positions changed and no supplied passage names them together, its own position is one of
    the two and kept its tariff, and (where the statement says so) the Limitationen text of that
    position changed and a supplied passage that carries this change calls it editorial."""
    m = LINK_OPEN_TARIFF_KEPT.fullmatch(text.strip())
    selected = {p["bag_code"]: p for p in named}
    if (
        not m
        or m["a"] == m["b"]
        or m["own"] not in (m["a"], m["b"])
        or not {m["a"], m["b"]} <= set(selected)
    ):
        return False
    pair, own = [selected[m["a"]], selected[m["b"]]], selected[m["own"]]
    editorial = not m["editorial"] or (
        _limitation_changed(own)
        and any(
            "redaktion" in records[pid]["text"].casefold()
            and not _negated(_words(records[pid]["text"]), ("redaktion",), 3, 0)
            for pid in supplied
            if pid in _content_ids(own)
        )
    )
    return (
        len(_changed(pair, tariff=False)) == len(pair)
        and _contradiction("relationship", pair, supplied, records) is None
        and _tariff_kept(own)
        and editorial
    )


def _text_change_only(text: str, scoped: Sequence[Mapping]) -> bool:
    """The statement has the form TEXT_CHANGE_NOT_TARIFF, is stated for its own position alone, and
    the brief confirms what it says: the Limitationen text of that position changed, its tariff did
    not."""
    m = TEXT_CHANGE_NOT_TARIFF.fullmatch(text.strip())
    return (
        bool(m)
        and [p["bag_code"] for p in scoped] == [m["own"]]
        and _limitation_changed(scoped[0])
        and _tariff_kept(scoped[0])
    )


def _denied(
    text: str,
    named: list[Mapping],
    supplied: Sequence[str],
    records: Mapping[str, Mapping],
    excerpts: Mapping[str, Sequence] | None,
) -> tuple[str, str] | None:
    """The first sentence of ``text`` whose denial the verified evidence contradicts, for the
    positions that sentence names (or the statement's, when it names none). A sentence is judged
    by the first kind of denial it holds (change before relationship, reason, validity and
    mention): "nennen kein Inkrafttreten" denies a date, not that the position is named."""
    if _link_open(text, named, supplied, records):
        return None  # a closed form the brief confirms in full: its denial is true
    sentences = _sentences(text)
    for at, sentence in enumerate(sentences):
        words = _words(sentence)
        for kind, stems, before, after in CUES:
            denying = (
                [c for c in _clauses(sentence) if denies_change(_words(c))]
                if kind == "change"
                else []
            )
            negated = (
                bool(denying)
                if kind == "change"
                else _negated(words, stems, before, after)
            )
            if not negated:
                continue
            # a relationship is denied between every position the statement names ("diese
            # Position ... mit 4700.00 oder 1368.00"); any other denial concerns the positions its
            # own sentence names, and a denied wording («...») is no denied mention
            if kind == "relationship":
                scoped = named
            elif kind == "mention" and ("«" in sentence or '"' in sentence):
                break
            elif kind == "mention":
                # a denied mention concerns a position named near the verb ("nennen 4700.00
                # nicht", "Erwähnung der Positionen 4700.00"), not a term the verb takes
                # ("nennen keine Befristung ... der Auftragstaxe")
                unlabelled = _words(re.sub(r"^\s*\d{4}\.\d{2}\s*:\s*", "", sentence))
                scoped = [
                    p for p in named if _near(unlabelled, stems, p, MENTION_REACH)
                ]
            else:
                scoped = [p for p in named if names(sentence, p)]
                if kind == "change":
                    # a denial concerns the positions its own clause names, not those of the next
                    # clause ("... 6107.35 wurden nicht geändert; Position 4700.00 sinkt ...")
                    own = [p for p in scoped if any(names(c, p) for c in denying)]
                    scoped = own or scoped
                if not scoped and kind == "change" and ANAPHORA.search(sentence):
                    # "dieser Position": the position the claim named before this sentence
                    before_text = " ".join(sentences[:at])
                    scoped = [p for p in named if names(before_text, p)]
            if not scoped:
                break
            # a denial about the tariff alone ("der Tarif wurde nicht geändert, aber die Spalte
            # ... wurde angepasst") is checked against the tax-point steps only, clause by clause
            tariff = kind == "change" and all(
                any(w.startswith(TARIFF) or w == "tp" for w in _words(clause))
                and not _textual(_words(clause), scoped)
                for clause in denying
            )
            why = _contradiction(
                kind, scoped, supplied, records, excerpts=excerpts, tariff=tariff
            )
            if why:
                return kind, why
            break  # the sentence's first denial decides it
    return None


def verify(  # noqa: PLR0913 - one answer and the brief it is checked against
    answer: Mapping | None,
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
    supplied: Sequence[str],
    excerpts: Mapping[str, Sequence] | None = None,
    *,
    earlier: str | None = None,
    confirmed: Collection[int] = (),
) -> dict:
    """Check an answer against the brief before it is shown: which statements to withhold and
    why, and per position how the official change, the commentary and an open reason came out.
    ``earlier`` is the earlier compared edition (ISO date): a date before it is about the state
    before the change ("der seit 1. Juli 2025 geltende Tarif") and is not checked as its date.
    ``confirmed`` are the claims the code confirmed against the brief (brief_confirmation): their
    evidence is the amendment, so what they cite, or that they cite nothing, withholds none."""
    if not answer:
        return {"status": "not_checked", "withheld": [], "checks": []}
    statements = [
        ("claims", n, c.get("text", ""), list(c.get("citations") or []))
        for n, c in enumerate(answer.get("claims") or [])
    ]
    statements += [
        ("missing_evidence", n, text, [])
        for n, text in enumerate(answer.get("missing_evidence") or [])
    ]
    withheld = []
    for where, index, text, citations in statements:
        named = [p for p in positions if names(text, p)]
        words = _words(text)
        needs_citation = where == "claims" and index not in confirmed
        found = _denied(text, named, supplied, records, excerpts) if named else None
        if found is None:  # a stated step is checked wherever it stands, named or not
            found = _step_check(text, positions, excerpts, earlier=earlier)
        if found is None and needs_citation and citations:
            for p in named:
                open_reason = _coverage(p, "reason") == "open"
                asserts = any(w in REASONS for w in words) and not _negated(
                    words, ("begründ", "grund", "warum", "weshalb", "anlass"), 5, 3
                )
                grounded = any(
                    pid in records
                    and (_numbered(records[pid]["text"], p) or pid in _content_ids(p))
                    for pid in citations
                )
                if open_reason and _numbered(text, p) and asserts and not grounded:
                    found = (
                        "reason_citation",
                        f"Der Brief lässt die Begründung von {p['bag_code']} offen; "
                        "die zitierten Passagen nennen die Position nicht.",
                    )
                    break
        if found is None and needs_citation:
            found = _foreign_reason(text, citations, positions, records)
        if found is None:  # a date under missing evidence is shown too, so it is checked
            found = _date_check(text, named, positions, earlier)
        if (
            found is None
            and needs_citation
            and citations
            and (VALIDITY_CLAIM.search(text) or _effective_dates(text))
        ):
            # UC3: a date claim resting only on passages of other changes has no support
            for p in named:
                if not set(citations) & _related(p, records, supplied):
                    found = (
                        "validity_citation",
                        f"Die zitierten Passagen gehören zu anderen Änderungen; keine belegt, ab "
                        f"wann die Änderung von {p['bag_code']} gilt.",
                    )
                    break
        if found is None:  # a single value is shown under missing evidence too, so it is checked
            found = _value_check(text, positions, excerpts)
        if found is None:
            found = _status_check(text, positions, excerpts)
        if found is None and needs_citation and not citations:
            # a claim rests on the passages it cites; missing evidence cites none by design
            found = ("uncited", "Die Aussage zitiert keine Passage; sie ist nicht belegt.")
        if found:
            withheld.append(
                {
                    "where": where,
                    "index": index,
                    "text": text,
                    "positions": [p["bag_code"] for p in named],
                    "kind": found[0],
                    "reason": found[1],
                }
            )
    return {
        "status": "contradicted" if withheld else "consistent",
        "withheld": withheld,
        "checks": [
            _checks(
                p,
                statements,
                records,
                supplied,
                frozenset((w["where"], w["index"]) for w in withheld),
            )
            for p in positions
        ],
    }


# The noun of a stated reason, and whose reason its own phrase says it is ("die Begründung für die
# Erhöhung der Position 1368.00 ist, dass ...").
REASON_NOUN = re.compile(
    r"\bBegründung(?:en)?\b(?P<whose>\s+(?:für|der|des|zu|zur|zum)\b[^,;:]*?(?=\s+(?:ist|besteht"
    r"|lautet|liegt)\b|[,;:]))?",
    re.IGNORECASE,
)


def _foreign_reason(
    text: str,
    citations: Sequence[str],
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
) -> tuple[str, str] | None:
    """A "Begründung" given for one position from passages that all stand in sections devoted to
    other positions (the section's title names them): the one false statement of the calibration
    set both judges confirm (cc05fe) takes the reason of 1368.00 for that of 4700.00. Whose reason
    it can be: the positions its own phrase names, else those its sentence names before it, else
    those the statement names before it; when a cited section is devoted to one of them, the judges
    decide. Other words of a reason ("da", "weil", "deshalb") point either way
    and stay with the judges."""
    noun = REASON_NOUN.search(text)
    if not noun or not citations or _negated(_words(text), ("begründ",), 5, 3):
        return None
    devoted = [
        set(CODE.findall((records.get(pid) or {}).get("section_title") or "")) for pid in citations
    ]
    if not all(devoted):  # a section of no single position may give any reason
        return None
    start = max([m.end() for m in HARD_BOUNDARY.finditer(text) if m.end() <= noun.start()] + [0])
    named = _subjects(text, positions)
    whose = (
        [p for a, _, p in named if noun["whose"] and noun.start("whose") <= a < noun.end("whose")]
        or [p for a, _, p in named if start <= a < noun.start()]
        or [p for a, _, p in named if a < noun.start()]
    )
    if not whose or any(p["bag_code"] in codes for p in whose for codes in devoted):
        return None
    return (
        "reason_citation",
        f"Die Begründung für {' und '.join(p['bag_code'] for p in whose)} stützt sich nur auf Abschnitte zu anderen "
        "Positionen.",
    )


def position_checks(
    claims: Sequence[Mapping],
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
    supplied: Sequence[str],
) -> list[dict]:
    """Per position, what ``claims`` alone say about its official change, its commentary and an
    open reason: the ``checks`` of verify() for the claims a user is shown."""
    statements = [
        ("claims", n, c.get("text", ""), list(c.get("citations") or []))
        for n, c in enumerate(claims)
    ]
    return [_checks(p, statements, records, supplied) for p in positions]


def _step_check(
    text: str,
    positions: Sequence[Mapping],
    excerpts: Mapping[str, Sequence] | None,
    *,
    earlier: str | None = None,
) -> tuple[str, str] | None:
    """A stated tax-point step the official record of its own position lacks under every reading
    of its amounts (_amount). Else not checkable: a step whose position the wording leaves open,
    or whose amounts a hyphen or dash leaves open (a sign, a range, a difference or a dash). Else
    a stated net change across editions (_net): contradicted where its own clause dates it
    (_net_dated), not checkable where the statement does not mark it as the change across the
    editions (_net_marking). A position the brief does not cover is not checked here, and never
    exempts a selected one."""
    selected = {p["bag_code"] for p in positions}
    paired, left_open = _paired_steps(text, positions)
    own = [(step, p) for _, step, p in paired if p["bag_code"] in selected]
    wrong = [
        f"{a[0]} → {b[0]} ({p['bag_code']})"
        for (a, b), p in own
        if a and b and not any(_has_step(p, x, y) for x in a for y in b)
    ]
    if wrong:
        return (
            "value",
            "Der Brief hat diesen Taxpunkt-Schritt nicht: "
            + ", ".join(wrong)
            + "; belegt sind "
            + "; ".join(
                f"{p['bag_code']}: {_summary(p, excerpts or {})}"
                for p in positions
                if _steps(p)
            )
            + ".",
        )
    if left_open:
        return (
            "uncheckable",
            "Die Aussage lässt offen, zu welcher Position der Taxpunkt-Schritt gehört; er ist "
            "nicht geprüft.",
        )
    if any(len(a) != 1 or len(b) != 1 for (a, b), _ in own) or JOINED_AMOUNTS.search(text):
        return (
            "uncheckable",
            "Die Aussage lässt offen, ob ein Strich bei den Taxpunkt-Beträgen ein Vorzeichen, "
            "einen Bereich, eine Differenz oder einen Gedankenstrich bezeichnet; der "
            "Taxpunkt-Schritt ist nicht geprüft.",
        )
    net = [  # the net changes across editions it states, each amount read one way
        (at, (a[0], b[0]), p)
        for at, (a, b), p in paired
        if p["bag_code"] in selected and len(a) == len(b) == 1 and _net(p, (a[0], b[0]))
    ]
    for step in net:
        found = _net_dated(text, step, paired, earlier)
        if found:
            return found
    for step in net:
        found = _net_marking(text, step, paired, earlier)
        if found:
            return found
    return None


# One tax-point value stated for a position (#135): a new value ("sinkt auf 16.6 TP", "beträgt neu
# 16.6 TP", "wird neu mit 16.6 TP vergütet"), which must be a value the position changes to, or a
# value as such ("beträgt 16.6 TP", "wird mit 16.6 TP vergütet"), which must be one the brief has
# for it in any compared edition, and the value of its edition where an effective date dates it. A
# difference ("um 5 TP"), the amount of a change ("die Senkung beträgt 5 TP") or an amount without
# such a verb ("der Antrag von 10 TP") is no value of the position.
NEW_VALUE = re.compile(
    rf"\b(?:auf|neu(?:\s+(?:bei|mit))?|beträgt\s+neu|betragen\s+neu)\s+({NUMBER})\s*{UNIT}\b",
    re.IGNORECASE,
)
# "beträgt" may stand before its subject ("ab 1. Juli 2026 beträgt die Auftragstaxe 16.6 TP"): up
# to five words without a digit, or a position number in parentheses, between it and the value; a
# negation is no such word ("beträgt nicht 59.4 TP" states no value)
_NEGATION = "|".join(sorted(NEGATIONS, key=len, reverse=True))
_INVERTED = rf"(?:(?!(?:{_NEGATION})\b)(?:[^\W\d]\w*|\(\d{{4}}\.\d{{2}}\))\s+){{0,5}}?"
ANY_VALUE = re.compile(
    rf"\b(?:(?:beträgt|betragen|betrug|betrugen)\s+{_INVERTED}"
    rf"|(?:liegt|liegen|lag|lagen)\s+bei\s+"
    rf"|(?:wird|werden|wurde|wurden|ist|sind|war|waren)\s+mit\s+)({NUMBER})\s*{UNIT}\b",
    re.IGNORECASE,
)
CHANGE_AMOUNT = re.compile(
    r"senkung|erhöhung|reduktion|reduzierung|kürzung|differenz|unterschied|änderung|anpassung",
    re.IGNORECASE,
)


def _groups(text: str, positions: Sequence[Mapping]) -> list[list]:
    """The positions the text names, each group of positions named together ("die Positionen
    4700.00 und 1368.00", "die Auftragstaxe (4700.00)") as one: [start, end, positions], a position
    the brief does not cover included (_subjects)."""
    groups: list[list] = []
    for start, end, p in _subjects(text, positions):
        last = groups[-1] if groups else None
        if last and JOINED.fullmatch(text[last[1] : max(start, last[1])]):
            last[1] = max(last[1], end)
            if all(q["bag_code"] != p["bag_code"] for q in last[2]):
                last[2].append(p)
        else:
            groups.append([start, end, [p]])
    return groups


def _stated_for(
    text: str, at: int, positions: Sequence[Mapping], *, whole: bool = True
) -> list[Mapping]:
    """The positions a value or a cue at ``at`` is stated for: the group named last before it in its
    part (_part: a sentence end, a semicolon or a contrast ends one), else the first after it
    there; in a part that names none, the group "diese Position" points back to, and (``whole``)
    else the one position the whole text names, else the one selected position. Empty when the
    wording leaves it open. A position the brief does not cover counts as named, so it never passes
    the statement on to a selected one."""
    a, b = _part(text, at)
    part = _groups(text[a:b], positions)
    if part:
        before = [g for g in part if g[1] <= at - a]
        return (before[-1] if before else part[0])[2]
    if ANAPHORA.search(text[a:b]):
        earlier = _groups(text[:a], positions)
        if earlier:
            return earlier[-1][2]
    if not whole:
        return []
    named = {p["bag_code"]: p for g in _groups(text, positions) for p in g[2]}
    if named:
        return list(named.values()) if len(named) == 1 else []
    return list(positions) if len(positions) == 1 else []


def _edition_value(text: str, at: int, position: Mapping) -> tuple[str, set] | None:
    """Where the clause of a value (_clause: a comma, "und" or "sowie" also ends one) dates it with a
    full effective date that is the edition of one of the position's own steps: that date (long
    form) and the values the position changes to with that edition."""
    a, b = _clause(text, at)
    for year, month, day, *_ in _effective_dates(text[a:b]):
        if day is None:
            continue
        iso = f"{year:04d}-{month:02d}-{day:02d}"
        values = {_decimal(y) for _, y, e in _edition_steps(position) if e == iso}
        values.discard(None)
        if values:
            return _long_date(iso), values
    return None


def _value_check(
    text: str, positions: Sequence[Mapping], excerpts: Mapping[str, Sequence] | None
) -> tuple[str, str] | None:
    """A single tax-point value the brief does not have for a position it is stated for. An amount
    inside a stated step is the step's (_step_check); a position whose tax points the brief does
    not give is not checked here; a removed position has no new value."""
    steps = [m.span() for rule in STEPS for m in rule.finditer(text)]
    steps += [m.span() for m in JOINED_AMOUNTS.finditer(text)]
    selected = {p["bag_code"]: p for p in positions}
    for rule, new in ((NEW_VALUE, True), (ANY_VALUE, False)):
        for m in rule.finditer(text):
            if any(a <= m.start(1) < b for a, b in steps):
                continue
            a, _ = _part(text, m.start())
            if not new and CHANGE_AMOUNT.search(text[a : m.start(1)]):
                continue  # the amount of a change, not a value of the position
            stated = _decimal(m[1])
            for p in (selected[q["bag_code"]] for q in _stated_for(text, m.start(1), positions)
                      if q["bag_code"] in selected):
                code, shown = p["bag_code"], f"{p['bag_code']}: {_summary(p, excerpts or {})}"
                if new and p.get("status") == "removed":
                    return (
                        "single_value",
                        f"Der Brief führt {code} in der späteren Ausgabe nicht mehr; einen neuen "
                        "Taxpunktwert hat sie nicht.",
                    )
                known = [(x, y) for x, y, _ in _edition_steps(p)] + _steps(p)
                later = {_decimal(y) for _, y in known} - {None}
                earlier = {_decimal(x) for x, _ in known} - {None}
                dated = _edition_value(text, m.start(1), p)
                if dated and stated not in dated[1]:
                    values = ", ".join(sorted(str(v) for v in dated[1]))
                    return (
                        "single_value",
                        f"Der Brief hat für {code} ab {dated[0]} den Taxpunktwert {values}, nicht "
                        f"{m[1]}; belegt ist {shown}.",
                    )
                if new and later and stated not in later and stated in earlier:
                    return (
                        "single_value",
                        f"Der Brief hat {m[1]} als früheren Taxpunktwert von {code}, nicht als "
                        f"neuen; belegt ist {shown}.",
                    )
                if (later or earlier) and stated not in later | (set() if new else earlier):
                    return (
                        "single_value",
                        f"Der Brief hat für {code} keinen Taxpunktwert {m[1]}; belegt ist {shown}.",
                    )
    return None


# A position called unchanged or struck (#135). "Unverändert" is checked like a denied change: about
# the tariff alone against the tax-point steps, else against every change. "Gestrichen" is checked
# against the brief's status: only a removed position is struck. A part of the text struck within a
# position ("der Verweis wurde gestrichen") and a total kept unchanged ("die Gesamtvergütung bleibt
# unverändert", "die gesamte Vergütung") are no such statement.
UNCHANGED = re.compile(r"\bunver(?:ä|ae)ndert\w*", re.IGNORECASE)
STRUCK = re.compile(r"\b(?:gestrichen\w*|streicht|streichen|streichung\w*)", re.IGNORECASE)
STRUCK_PARTS = ("satz", "zusatz", "absatz", "wort", "hinweis", "fussnote", "ziffer", "passus", "teil")
TOTAL = ("gesamt", "summe")


def _status_check(
    text: str, positions: Sequence[Mapping], excerpts: Mapping[str, Sequence] | None
) -> tuple[str, str] | None:
    """A position called "unverändert" that the brief shows changed, or one called "gestrichen"
    that the brief keeps in the later edition, for every position the cue is stated for
    (_stated_for). A negated cue ("nicht gestrichen") or an open question ("ob ...") is not
    checked."""
    selected = {p["bag_code"]: p for p in positions}
    for rule, struck in ((UNCHANGED, False), (STRUCK, True)):
        for m in rule.finditer(text):
            a, b = _part(text, m.start())
            words = _words(text[a:b])
            if "ob" in words or text[a:b].rstrip().endswith("?"):
                continue
            if NEGATIONS & set(_words(text[a : m.start()])[-3:]):
                continue
            scoped = [
                selected[q["bag_code"]]
                # a cue concerns a position its own part names or "diese Position" points back to,
                # never one the text names only elsewhere ("Die Bezeichnung bleibt unverändert.")
                for q in _stated_for(text, m.start(), positions, whole=False)
                if q["bag_code"] in selected
            ]
            if not scoped:
                continue
            if struck:
                if _textual(words, scoped) or any(w.startswith(STRUCK_PARTS) for w in words):
                    continue
                kept = [p for p in scoped if p.get("status") not in (None, "removed")]
                if kept:
                    codes = ", ".join(p["bag_code"] for p in kept)
                    none = "sie nicht" if len(kept) == 1 else "keine davon"
                    return (
                        "position_status",
                        f"Der Brief führt {codes} in der späteren Ausgabe weiter; "
                        f"gestrichen ist {none}.",
                    )
                continue
            if any(w.startswith(TOTAL) for w in words):
                continue
            if _text_change_only(text, scoped):
                continue  # a closed form the brief confirms in full: the tariff is unchanged
            tariff = any(w.startswith(TARIFF) or w == "tp" for w in words) and not _textual(
                words, scoped
            )
            changed = _changed(scoped, tariff=tariff)
            if changed:
                return (
                    "position_status",
                    "Der Brief belegt eine Änderung: "
                    + "; ".join(f"{p['bag_code']}: {_summary(p, excerpts or {})}" for p in changed)
                    + ".",
                )
    return None


def _net_dated(
    text: str, net: tuple, paired: Sequence[tuple], earlier: str | None
) -> tuple[str, str] | None:
    """A net change across editions (net: where it starts, its values and its position) that its
    own clause (_clause) dates: the clause states this one step and one full effective date, the
    date of an edition that applies its own step, or of no edition and not of the earlier compared
    one (from which the change runs; unknown, it may be that date). The brief has the net change
    take effect on no date, so the statement is contradicted; where it dates no edition's own step
    of the position, it cannot tell, and the date is left to _net_marking."""
    at, step, position = net
    editions = [e for *_, e in _edition_steps(position) if e]
    if not editions:
        return None
    lo, hi = _clause(text, at)
    dates = [c for c in _claimed_dates(text, earlier) if lo <= c[5] < hi]
    if len(dates) != 1 or sum(lo <= s[0] < hi for s in paired) != 1:
        return None
    (date,) = dates
    applied = any(_on(date, e) for e in editions)
    if date[2] is None or not (applied or (earlier and not _on(date, earlier))):
        return None
    return (
        "validity_date",
        _net_change(step, position)
        + f"; sie gilt ab keinem Stichtag, die Aussage nennt {date[3]}.",
    )


def _net_marking(
    text: str, net: tuple, paired: Sequence[tuple], earlier: str | None
) -> tuple[str, str] | None:
    """A net change across editions stands only where its part of the statement (_parts) marks
    it as the change across the compared editions, by a word (_NET_MARK: "insgesamt", "über die
    drei Fassungen", "von der ersten bis zur letzten Fassung") or by a span from the earlier
    compared edition to the last one that changes the position ("vom 1. Januar 2026 bis 1. Juli
    2026", _SPAN_FROM and _SPAN_TO), in the step's own clause or in a clause that states no step
    (a mark beside another step is that step's), and ties it to no other time: each date, month,
    year, season or word of an edition or an adjustment in the part (_TIME_WORDS) belongs to such
    a mark or span, or to a clause that states an edition's own step. Anything else leaves it not
    checkable."""
    at, step, position = net
    a, b = _part(text, at)
    cuts = [a, *(m.end() for m in STEP_BOUNDARY.finditer(text, a, b)), b]
    clauses = list(zip(cuts, cuts[1:]))
    marks = [m.span() for m in _NET_MARK.finditer(text, a, b)]
    tos = list(_SPAN_TO.finditer(text, a, b))
    own = [e for *_, e in _edition_steps(position) if e]
    last = {e for e in (max(own, default=None), position.get("valid_from")) if e}

    def year(start: re.Match) -> int | None:  # a span's start without a year takes its end's
        return next((_point(m)[0] for m in tos if m.start() >= start.end()), None)

    def its(span: tuple[int, int]) -> bool:  # in the step's own clause, or in one with no step
        lo, hi = next(c for c in clauses if c[0] <= span[0] < c[1])
        return lo <= at < hi or not any(lo <= s[0] < hi for s in paired)

    starts = [
        m.span()
        for m in _SPAN_FROM.finditer(text, a, b)
        if earlier and _at(_point(m), earlier, year(m))
    ]
    ends = [m.span() for m in tos if any(_at(_point(m), e) for e in last)]
    if not any(map(its, marks)) and not (any(map(its, starts)) and any(map(its, ends))):
        return (
            "uncheckable",
            _net_change(step, position) + "; die Aussage weist sie nicht als Gesamtänderung aus "
            "(etwa mit «insgesamt»), der Taxpunkt-Schritt ist nicht geprüft.",
        )
    covered = marks + starts + ends
    covered += [  # a clause that states an edition's own step
        (lo, hi)
        for lo, hi in clauses
        if any(
            lo <= s < hi and len(x) == len(y) == 1 and _step_editions(q, x[0], y[0])
            for s, (x, y), q in paired
        )
    ]
    for m in _TIME_WORDS.finditer(text, a, b):
        if not any(lo < m.end() and m.start() < hi for lo, hi in covered):
            return (
                "uncheckable",
                _net_change(step, position) + f"; die Aussage bezieht sie auf «{m[0]}», der "
                "Taxpunkt-Schritt ist nicht geprüft.",
            )
    return None


MONTHS = (
    "januar",
    "februar",
    "märz",
    "april",
    "mai",
    "juni",
    "juli",
    "august",
    "september",
    "oktober",
    "november",
    "dezember",
)
_MONTH = "|".join(MONTHS)
DATE = re.compile(
    rf"\b(?:(\d{{1,2}})\.\s*({_MONTH})\s+(\d{{4}})|(\d{{1,2}})\.(\d{{1,2}})\.(\d{{4}})"
    rf"|(\d{{4}})-(\d{{2}})-(\d{{2}})|({_MONTH})\s+(\d{{4}}))\b",
    re.IGNORECASE,
)
# a date the claim gives as the decision, publication or edition date, or as the end of a time
# limit, is no effective date ("am 3. März 2026 beschlossen", "AS vom 20. März 2026", "Fassung vom
# 1. Januar 2026", "bis 30. Juni 2028"); "mit Wirkung vom" is one
_NOT_EFFECTIVE_BEFORE = re.compile(
    r"(?:\b(?:beschlossen|beschluss|publiziert|veröffentlicht|erlassen|verabschiedet)\w*"
    r"|\bfassung|(?<!wirkung\s)(?<!inkrafttreten\s)\bvom)\W+(?:\w+\W+){0,2}$|\bbis\W+(?:\w+\W+)?$",
    re.IGNORECASE,
)
_NOT_EFFECTIVE_AFTER = re.compile(
    r"^\W*(?:beschlossen|publiziert|veröffentlicht|erlassen|verabschiedet)", re.IGNORECASE
)
# a date the claim gives as the one from which something applies ("gilt ab", "tritt per ... in
# Kraft", "seit dem", "Inkrafttreten")
_EFFECTIVE_BEFORE = re.compile(
    r"\b(?:per|ab|seit|zum|wirkung|inkrafttreten|gültig|gilt|gelten|galt)\W+(?:\w+\W+){0,2}$",
    re.IGNORECASE,
)
_EFFECTIVE_AFTER = re.compile(r"^\W*(?:\w+\W+)?in\s+kraft", re.IGNORECASE)
# a date that dates the state before the change ("der seit 1. Juli 2025 geltende Tarif", "der per
# 1. Juli 2025 in Kraft getretene Tarif")
_OLD_STATE_AFTER = re.compile(
    r"^\W*(?:(?:geltend|gültig)e|(?:\w+\W+)?in\s+kraft\s+getreten)", re.IGNORECASE
)


def _effective_dates(text: str) -> list[tuple[int, int, int | None, str, bool, int]]:
    """The dates the text gives as effective dates: (year, month, day or None, as written, whether
    it may date the state before the change: an attributive "geltende" or "in Kraft getretene", or
    a sentence part that names no change; where it starts in the text)."""
    hard = [0, *(m.end() for m in HARD_BOUNDARY.finditer(text)), len(text)]
    found = []
    for m in DATE.finditer(text):
        at = max(h for h in hard if h <= m.start())
        sentence = text[at : min(h for h in hard if h > m.start())]
        before, after = text[: m.start()], text[m.end() :]
        if _NOT_EFFECTIVE_BEFORE.search(before) or _NOT_EFFECTIVE_AFTER.match(after):
            continue
        if not (_EFFECTIVE_BEFORE.search(before) or _EFFECTIVE_AFTER.match(after)):
            continue
        day = _day(m)
        old = bool(_OLD_STATE_AFTER.match(after)) or not CHANGE_WORD.search(sentence)
        found.append((*day, m[0], old, m.start()))
    return found


def _day(m: re.Match) -> tuple[int, int, int | None]:
    """A DATE match as (year, month, day or None)."""
    if m[1]:
        return (int(m[3]), MONTHS.index(m[2].lower()) + 1, int(m[1]))
    if m[4]:
        return (int(m[6]), int(m[5]), int(m[4]))
    if m[7]:
        return (int(m[7]), int(m[8]), int(m[9]))
    return (int(m[11]), MONTHS.index(m[10].lower()) + 1, None)


# a statement's mark of a net change across editions: "insgesamt", "gesamthaft", "kumuliert",
# "Gesamtänderung", "über die (drei) Fassungen (hinweg)", "von der ersten bis zur letzten Fassung"
_NET_MARK = re.compile(
    r"\b(?:insgesamt|gesamthaft|kumuliert|gesamtänderung"
    r"|über\s+(?:die\s+|alle\s+)?(?:(?:zwei|drei|vier|fünf|sechs|\d+)\s+)?"
    r"(?:fassungen|ausgaben|versionen)(?:\s+hinweg)?"
    r"|von\s+der\s+ersten\s+(?:(?:fassung|ausgabe|version)\s+)?bis\s+zur\s+letzten\s+"
    r"(?:fassung|ausgabe|version))\b",
    re.IGNORECASE,
)
# a point in time as a statement writes it ("1. Januar 2026", "Januar 2026", "Januar",
# "01.01.2026"): a month by name, its day and its year optional, or day, month and year in digits
_POINT = (
    rf"(?:(\d{{1,2}})\.\s*)?({_MONTH})(?:\s+(\d{{4}}))?\b"
    rf"|(\d{{1,2}})\.(\d{{1,2}})\.(\d{{4}})\b"
)
_LEAD = r"(?:(?:der|dem|zur|zum)\s+)?(?:(?:fassung|ausgabe|version|stand)\s+)?(?:vom\s+)?"
# where a span starts and where it ends ("vom 1. Januar 2026", "von Januar", "gegenüber der
# Fassung vom 1. Januar 2026"; "bis 1. Juli 2026", "bis zur Fassung vom 1. Juli 2026")
_SPAN_FROM = re.compile(
    rf"\b(?:von|vom|gegenüber|verglichen\s+mit|im\s+vergleich\s+zu[mr]?)\s+{_LEAD}(?:{_POINT})",
    re.IGNORECASE,
)
_SPAN_TO = re.compile(rf"\bbis\s+{_LEAD}(?:{_POINT})", re.IGNORECASE)
# a word that ties a change to a time or an edition: a word of an edition ("Juli-Fassung",
# "Neufassung", "Ausgabe", "Version"), a date in digits, a month, a year, a season, a quarter or
# a word of an adjustment ("Anpassung", "Revision", "Stichtag")
_TIME_WORDS = re.compile(
    r"\b(?:[^\W\d_]+-)?(?:neu|vor|ur|tarif)?(?:fassung|ausgabe|version)(?:en)?\b"
    rf"|\b(?:\d{{1,2}}\.\s*)?(?:{_MONTH})(?:\s+\d{{4}})?\b|\b\d{{1,2}}\.\d{{1,2}}\.\d{{4}}\b"
    r"|\b(?:19|20)\d{2}\b(?![.,]\d)"
    r"|\b(?:frühling|frühjahr|sommer|herbst|winter)s?\b|\b(?:anpassung|revision)(?:en)?\b"
    r"|\b(?:quartal|semester|halbjahr|jahres(?:beginn|anfang|mitte|ende)|stichtag"
    r"|inkrafttreten)\w*",
    re.IGNORECASE,
)


def _point(m: re.Match) -> tuple[int | None, int, int | None]:
    """A point in time (_POINT, the first six groups of the match) as (year or None, month, day
    or None)."""
    if m[2]:
        month = MONTHS.index(m[2].lower()) + 1
        return (int(m[3]) if m[3] else None, month, int(m[1]) if m[1] else None)
    return (int(m[6]), int(m[5]), int(m[4]))


def _at(point: tuple, edition: str, year: int | None = None) -> bool:
    """A point in time (_point) falls on the edition's date: its month, its day where the point
    gives one, its year where the point or its span (year) gives one."""
    y, m, d = (int(x) for x in edition.split("-"))
    return point[1] == m and point[2] in (None, d) and (point[0] or year) in (None, y)


def _long_date(iso: str) -> str:
    year, month, day = (int(x) for x in iso.split("-"))
    return f"{day}. {MONTHS[month - 1].capitalize()} {year}"


def _step_editions(position: Mapping, a: str | None, b: str | None) -> list[str]:
    """The editions that apply the position's step a → b: those of its own edition steps with
    these values (none for a net change across editions)."""
    stated = (_decimal(a), _decimal(b))
    return sorted(
        {e for x, y, e in _edition_steps(position) if e and stated == (_decimal(x), _decimal(y))}
    )


def _net(position: Mapping, step: tuple) -> bool:
    """The stated step (a, b) is the position's net change across editions: the brief has it
    (_has_step), as no edition's own step (_step_editions), and applies the position's change with
    more than one edition (_change_editions)."""
    return (
        _has_step(position, *step)
        and not _step_editions(position, *step)
        and len(_change_editions(position)) > 1
    )


def _on(claimed: tuple, edition: str) -> bool:
    year, month, day = (int(x) for x in edition.split("-"))
    return claimed[:2] == (year, month) and claimed[2] in (None, day)


def _parts(text: str) -> list[tuple[int, int]]:
    """Where each part of a statement starts and ends: a sentence end, a semicolon or a contrast
    ("..., aber") ends one."""
    cuts = sorted(
        {0, len(text)}
        | {m.end() for m in HARD_BOUNDARY.finditer(text)}
        | {m.end() for m in CLAUSE.finditer(text)}
    )
    return list(zip(cuts, cuts[1:]))


def _part(text: str, at: int) -> tuple[int, int]:
    """The part of a statement (_parts) that holds the position ``at``."""
    return next(part for part in _parts(text) if part[0] <= at < part[1])


def _clause(text: str, at: int) -> tuple[int, int]:
    """The clause of a statement that holds the position ``at``: its part (_parts), which a comma,
    "und" or "sowie" also ends (STEP_BOUNDARY)."""
    a, b = _part(text, at)
    cuts = [a, *(m.end() for m in STEP_BOUNDARY.finditer(text, a, b)), b]
    return next(clause for clause in zip(cuts, cuts[1:]) if clause[0] <= at < clause[1])


def _claimed_dates(text: str, earlier: str | None) -> list[tuple]:
    """The effective dates the text claims (_effective_dates), but a date before the earlier
    compared edition where it may date the state before the change."""
    start = tuple(int(x) for x in earlier.split("-")) if earlier else (0, 0, 0)
    return [c for c in _effective_dates(text) if not (c[4] and (c[0], c[1], c[2] or 1) < start)]


def _date_check(
    text: str,
    named: Sequence[Mapping],
    positions: Sequence[Mapping],
    earlier: str | None,
) -> tuple[str, str] | None:
    """A claimed effective date that the brief contradicts, or one it cannot check, for the change
    it is stated for. An edition's own step carries that edition's effective date; a net change
    across editions carries none (_step_check has judged one that its own clause dates).

    A date belongs to its part of the statement (a sentence end, a semicolon or a contrast,
    "..., aber", ends one). A part that states steps dates them (_dated_steps). A part that states
    none dates the change of the positions it names, else of those the part before it named, else
    of those the statement names or its steps belong to: the steps the statement states for such a
    position, else its change (_dated_editions; a removed position has none). A statement that
    names no position and states no step ("das Handbuch tritt per 1. Juli 2026 in Kraft") dates
    nothing of theirs. A date before the earlier edition stands where it may date the state before
    the change ("der seit 1. Juli 2025 geltende Tarif"); where its sentence speaks of the change
    ("die Senkung gilt ab 1. Juli 2025") it is checked."""
    dates = _claimed_dates(text, earlier)
    if not dates:
        return None
    paired = [  # one value per amount: _step_check withholds a statement with an open amount
        (at, (a[0] if len(a) == 1 else None, b[0] if len(b) == 1 else None), p)
        for at, (a, b), p in _paired_steps(text, positions)[0]
    ]
    subjects = list(named) or list({q["bag_code"]: q for *_, q in paired}.values())
    carried = list(subjects)
    for a, b in _parts(text):
        here = [p for p in positions if names(text[a:b], p)]
        carried = here or carried
        claimed = [c for c in dates if a <= c[5] < b]
        stated = [s for s in paired if a <= s[0] < b]
        if stated:
            stepped = {p["bag_code"] for *_, p in stated}
            aside = [p for p in here if p["bag_code"] not in stepped]
            found = _dated_steps(text, (a, b), claimed, stated, aside)
            if found:
                return found
            continue
        for p in carried:
            own = [(s, q) for _, s, q in paired if q["bag_code"] == p["bag_code"]]
            found = _dated(claimed, own or [(None, p)])
            if found:
                return found
    return None


def _dated_steps(
    text: str,
    part: tuple[int, int],
    claimed: list[tuple],
    stated: list[tuple],
    aside: list[Mapping],
) -> tuple[str, str] | None:
    """The dates of a part of a statement that states steps (_date_check). A net change across
    editions whose clause (a comma, "und" or "sowie" ends one) holds no date takes none of the
    part's dates (", insgesamt also von 21.6 TP auf 16.6 TP"). Where the part states several
    other steps, each of its clauses that holds a step holds that one step and one date, and no
    other clause holds a date, each date is its clause's step's. Otherwise each date may be the one
    of any step of the part, or of the change of a position the part names without a step
    (aside)."""
    a, b = part
    cuts = [a, *(m.end() for m in STEP_BOUNDARY.finditer(text, a, b)), b]
    spans = list(zip(cuts, cuts[1:]))

    def dated(at: int) -> bool:  # the clause of the step at ``at`` holds a date
        return any(lo <= at < hi and any(lo <= c[5] < hi for c in claimed) for lo, hi in spans)

    stated = [s for s in stated if dated(s[0]) or not _net(s[2], s[1])] or stated
    clauses = [
        ([s for s in stated if lo <= s[0] < hi], [c for c in claimed if lo <= c[5] < hi])
        for lo, hi in spans
    ]
    if len(stated) > 1 and all(len(steps) == len(dates) <= 1 for steps, dates in clauses):
        for steps, dates in clauses:
            found = steps and _dated(dates, [(steps[0][1], steps[0][2])], by_step=True)
            if found:
                return found
        return None
    return _dated(claimed, [(s, p) for _, s, p in stated] + [(None, p) for p in aside])


def _dated(
    claimed: list[tuple], changes: list[tuple], *, by_step: bool = False
) -> tuple[str, str] | None:
    """The claimed dates of one change, or of several that each date may belong to; a change is a
    stated step of a position or (step None) the position's change. The dates stand where every
    change has that one date. A change the brief dates by no edition (a net change across
    editions, a removed or an unknown position) leaves them not checkable; a date that none of the
    changes has is contradicted; one that only some have may belong to another, so it is not
    checkable either."""
    if not claimed:
        return None
    dated = [(s, p, _step_editions(p, *s) if s else _dated_editions(p)) for s, p in changes]
    for s, p, editions in dated:
        if not editions:
            return _undated(p, s)
    listing = ", ".join(
        f"{_change(s, p, by_step or len(dated) > 1)} ab "
        + " bzw. ".join(_long_date(e) for e in editions)
        for s, p, editions in dated
    )
    wrong = [c[3] for c in claimed if not any(_on(c, e) for *_, eds in dated for e in eds)]
    if wrong:
        return (
            "validity_date",
            f"Laut Brief gilt {listing} (Stichtag der amtlichen Fassung); die Aussage nennt "
            + ", ".join(wrong)
            + ".",
        )
    loose = [
        c[3] for c in claimed if not all(len(eds) == 1 and _on(c, eds[0]) for *_, eds in dated)
    ]
    if loose:
        return (
            "validity_open",
            f"Die Aussage lässt offen, zu welcher Änderung das Datum {loose[0]} gehört: laut Brief "
            f"gilt {listing}; das Datum der Aussage ist nicht geprüft.",
        )
    return None


def _change(step: tuple | None, position: Mapping, by_step: bool) -> str:
    """How a reason names a change: a stated step where the reason lists several or the position
    has several edition steps, else the position's change."""
    if step and (by_step or len(_edition_steps(position)) > 1):
        return f"der Schritt {step[0]} → {step[1]} von {position['bag_code']}"
    return f"die Änderung von {position['bag_code']}"


def _summed(position: Mapping) -> str:
    """The edition steps that the position's net change across editions sums up, as a reason
    lists them ("21.6 → 19 ab 1. April 2026 und 19 → 16.6 ab 1. Juli 2026")."""
    steps = [f"{x} → {y} ab {_long_date(e)}" for x, y, e in _edition_steps(position) if e]
    return ", ".join(steps[:-1]) + " und " + steps[-1] if len(steps) > 1 else "".join(steps)


def _net_change(step: tuple, position: Mapping) -> str:
    """How a reason names a stated step that is the position's net change across editions: with
    the edition steps it sums up, or, where the brief dates none, without claiming any."""
    listed = _summed(position)
    named = f"Laut Brief ist {step[0]} → {step[1]} von {position['bag_code']}"
    if not listed:
        return (
            f"{named} die Gesamtänderung über mehrere Fassungen, deren einzelne Schritte der "
            "Brief nicht nennt"
        )
    return (
        f"{named} kein Schritt einer Fassung, sondern die Gesamtänderung über mehrere Fassungen "
        f"(die Schritte {listed})"
    )


def _undated(position: Mapping, step: tuple | None) -> tuple[str, str]:
    """A date of a change the brief dates by no edition (not checkable): a net change across
    editions, or the change of a removed or an unknown position."""
    if step and _has_step(position, *step):
        listed = _summed(position)
        return (
            "validity_open",
            f"Der Brief nennt kein Datum, ab dem die Gesamtänderung {step[0]} → {step[1]} von "
            f"{position['bag_code']} gilt: sie fasst die Schritte {listed or 'mehrerer Fassungen'} "
            "zusammen; das Datum der Aussage ist nicht geprüft.",
        )
    return (
        "validity_open",
        f"Der Brief nennt kein Datum, ab dem die Änderung von {position['bag_code']} gilt; das "
        "Datum der Aussage ist nicht geprüft.",
    )


def _inserted_numbers(position: Mapping) -> set[str]:
    """The inserted words with a digit and four or more characters of the position's text changes
    ("811.11"): a sentence stating one reports the official change."""
    found: set[str] = set()
    for change in position.get("text_changes") or []:
        _, inserted, _, _ = ev.edit(change.get("from_text"), change.get("to_text"))
        found |= {
            w
            for w in ev.words_of(inserted)
            if len(w) >= 4 and any(c.isdigit() for c in w)
        }
    return found


CLAUSE = re.compile(r",\s*(?=(?:aber|jedoch|doch|sondern|während)\b)|;\s*")


def _clauses(sentence: str) -> list[str]:
    """A sentence's clauses at a contrast ("..., aber ...") or a semicolon."""
    return [c for c in CLAUSE.split(sentence) if c.strip()]


def _affirming(claims: list[tuple[str, list]]) -> list[str]:
    """The clauses of the claims that do not deny a change: a denial never reports one."""
    return [
        clause
        for text, _ in claims
        for sentence in _sentences(text)
        for clause in _clauses(sentence)
        if not denies_change(_words(clause))
    ]


def _related(
    position: Mapping, records: Mapping[str, Mapping], supplied: Sequence[str]
) -> set[str]:
    """The passages linked to the position: its anchors, its content and in-force sentences, and
    every supplied passage naming it."""
    related = {a.get("passage_id") for a in position.get("commentary") or []}
    related |= _content_ids(position)
    related |= {a.get("passage_id") for a in position.get("in_force") or []}
    related |= {
        pid
        for pid in supplied
        if pid in records and names(records[pid]["text"], position)
    }
    return related


def _checks(
    position: Mapping,
    statements: list,
    records: Mapping[str, Mapping],
    supplied: Sequence[str],
    withheld: frozenset = frozenset(),
) -> dict:
    claims = [
        (text, citations)
        for where, index, text, citations in statements
        if where == "claims" and names(text, position)
    ]
    shown = [
        (text, citations)
        for where, index, text, citations in statements
        if where == "claims"
        and names(text, position)
        and (where, index) not in withheld
    ]
    affirming = _affirming(shown)
    steps = _steps(position)
    if steps:
        official = (
            "reported"
            if any(all(_has(t, a) and _has(t, b) for a, b in steps) for t in affirming)
            else "not_reported"
        )
    elif position.get("text_changes"):
        columns = [c["column"].casefold()[:10] for c in position["text_changes"]]
        inserted = _inserted_numbers(position)
        official = (
            "reported"
            if any(
                any(col in t.casefold() for col in columns) or ev.words_of(t) & inserted
                for t in affirming
            )
            else "not_reported"
        )
    else:
        official = "n/a"
    anchored = {a.get("passage_id") for a in position.get("commentary") or []}
    anchored |= _content_ids(position)
    anchored |= {pid for pid in supplied if names(records[pid]["text"], position)}
    if position.get("commentary") or position.get("content"):
        commentary = (
            "cited" if any(set(c) & anchored for _, c in claims) else "not_cited"
        )
    else:
        commentary = "n/a"
    if _coverage(position, "reason") == "open":
        asserted = any(
            c
            and _numbered(t, position)
            and any(w in REASONS for w in _words(t))
            and not _negated(
                _words(t), ("begründ", "grund", "warum", "weshalb", "anlass"), 5, 3
            )
            and not any(
                pid in records
                and (
                    _numbered(records[pid]["text"], position)
                    or pid in _content_ids(position)
                )
                for pid in c
            )
            for t, c in claims
        )
        kept = any(
            names(text, position)
            for where, _, text, _ in statements
            if where == "missing_evidence"
        ) or any(
            _negated(
                _words(t), ("begründ", "grund", "warum", "weshalb", "anlass"), 5, 3
            )
            for t, _ in claims
        )
        reason = "asserted" if asserted else "open_kept" if kept else "not_named"
    else:
        reason = "n/a"
    # UC3: a claim about from when the position's change applies may cite only passages linked to
    # the position (its anchors, its content and in-force sentences, or a passage naming it); a
    # passage of another change that carries the same date says nothing about this one
    related = anchored | _related(position, records, supplied)
    unrelated = sorted(
        {
            pid
            for text, cited in claims
            if VALIDITY_CLAIM.search(text)
            for pid in cited
            if pid not in related
        }
    )
    return {
        "position": position["bag_code"],
        "official_change": official,
        "commentary": commentary,
        "reason": reason,
        "unrelated_citations": unrelated,
    }
