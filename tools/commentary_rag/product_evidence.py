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

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from itertools import combinations

import change_evidence as ev
import evidence_search

MAX_INITIAL = (
    5  # the agent condition's initial passages (evidence_agent.CONDITIONS["agent"])
)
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
STEPS = (  # "von 21.6 TP auf 16.6 TP", "Von 21.6 Taxpunkten auf 16.6", "21.6 Taxpunkte → 16.6"
    re.compile(rf"von\s+({NUMBER})\s*{UNIT}?\s+auf\s+({NUMBER})", re.IGNORECASE),
    re.compile(rf"({NUMBER})\s*(?:{UNIT}\s*)?(?:→|->)\s*({NUMBER})", re.IGNORECASE),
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


def _paired_steps(
    text: str, positions: Sequence[Mapping]
) -> tuple[list[tuple[tuple[str, str], Mapping]], bool]:
    """Each tax-point step the text states with the one position it is asserted for, and whether
    the wording leaves the position of a step open (then that step is not checkable).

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
        last = runs[-1] if runs else None
        if (
            last
            and last[3] == part(m.start())
            and not any(last[1] <= g[0] < m.start() for g in groups)
            and not any(last[1] <= s < m.start() for s in soft)
        ):
            last[1] = m.end()
            last[2].append((m.group(1), m.group(2)))
        else:
            runs.append([m.start(), m.end(), [(m.group(1), m.group(2))], part(m.start())])
    everyone = list({p["bag_code"]: p for g in groups for p in g[2]}.values()) or list(positions)
    paired: list[tuple[tuple[str, str], Mapping]] = []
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
            paired += list(zip(steps, named, strict=True))
        elif len(steps) == 1:
            paired += [(steps[0], p) for p in named]
        elif len(named) == 1:
            paired += [(step, named[0]) for step in steps]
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


def _edition_steps(position: Mapping) -> list[tuple[str, str, str | None]]:
    """The position's tax-point steps with the edition that applies each: every edition's own
    step from the frozen records (the brief's tax_point_steps, an edition between the two compared
    ones included, however its amendment prints the values; a brief built without them gives the
    steps its amendment checks print), and the whole change between the compared editions (from
    the later edition, unless one of those steps is that very step)."""
    found = [
        (s["from_value"], s["to_value"], s["edition"])
        for s in position.get("tax_point_steps") or []
    ] or [
        (m[1], m[2], c.get("edition"))
        for c in position.get("checks") or []
        if c.get("source") == "official_amendment"
        and (m := _EXPECTED_STEP.match(str(c.get("expected") or "")))
    ]
    editions = _change_editions(position)
    last = position.get("valid_from") or (editions[-1] if editions else None)
    dated = {(_decimal(a), _decimal(b)) for a, b, _ in found}
    return found + [
        (a, b, last) for a, b in _steps(position) if (_decimal(a), _decimal(b)) not in dated
    ]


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


def _has_step(position: Mapping, a: str, b: str) -> bool:
    """The brief has the step a → b for the position (an absent value matches no number)."""
    stated = (_decimal(a), _decimal(b))
    return None not in stated and any(
        stated == (_decimal(x), _decimal(y)) for x, y, _ in _edition_steps(position)
    )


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


def seed(
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
    editions: Sequence[str],
    limit: int = MAX_INITIAL,
    first: Sequence[Sequence[str]] | None = None,
) -> list[str]:
    """The commentary passages to start from, taken one position at a time until `limit`, so
    every selected position keeps its own evidence within the budget whatever the order.

    Per position: first the passages in `first` (a persisted comparison's reason and statement
    sentences, from the section reading), then the brief's anchors, best first: a sentence stating
    the position's own step, then one the brief notes, then by number before designation and
    sentence before heading."""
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
        queues.append(list(dict.fromkeys([*given, *anchored])))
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


def assemble(
    seeded: Sequence[str],
    follow_ups: Sequence[FollowUp],
    ranking: Sequence[str],
    limit: int = MAX_INITIAL,
) -> list[tuple[str, str]]:
    """The initial passages with how each came: the follow-ups' finds before the seed's tail,
    then the fresh ranking, ``limit`` in all."""
    adds: list[str] = []
    for done in follow_ups:
        adds += [pid for pid in done.added if pid not in adds and pid not in seeded]
    adds = adds[:limit]
    chosen = [(pid, "brief") for pid in seeded[: max(0, limit - len(adds))]]
    chosen += [(pid, "followup") for pid in adds]
    for pid in ranking:
        if len(chosen) >= limit:
            break
        if pid not in {c for c, _ in chosen}:
            chosen.append((pid, "initial"))
    return chosen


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
    page = _amendment_page(position)
    return "; ".join(parts) + (f"; Änderungsdokument S. {page}" if page else "")


def facts(
    positions: Sequence[Mapping],
    excerpts: Mapping[str, Sequence],
    follow_ups: Sequence[FollowUp],
) -> str:
    """The brief's verified official changes, stated beside the question (German)."""
    lines = [
        "Verifizierte Angaben des Briefs (deterministisch aus den amtlichen Dokumenten "
        "geprüft; sie sind keine Passagen und werden nicht zitiert):"
    ]
    for position in positions:
        designation = short(position.get("designation"))
        line = f"- {position['bag_code']}" + (
            f" ({designation})" if designation else ""
        )
        line += f": {_summary(position, excerpts)}."
        if not position.get("commentary") and position.get("content"):
            line += (
                f" Keine Kommentarstelle nennt diese Position; {_carried(position)}."
            )
        elif not position.get("commentary"):
            line += " Keine Kommentarstelle nennt diese Position"
            line += (
                "; ihre Begründung ist offen."
                if _coverage(position, "reason") == "open"
                else "."
            )
        lines.append(line)
    lines.append(
        "Widersprich diesen Angaben nicht. Stütze Aussagen zu Zusammenhang, Begründung und "
        "Gültigkeit nur auf die Passagen; was sie nicht belegen, nenne in missing_evidence."
    )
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
    return "\n".join(lines)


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
        changed = [
            p
            for p in named
            if _steps(p)
            or (
                not tariff
                and (
                    p.get("text_changes") or p.get("status") not in (None, "unchanged")
                )
            )
        ]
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
) -> dict:
    """Check an answer against the brief before it is shown: which statements to withhold and
    why, and per position how the official change, the commentary and an open reason came out.
    ``earlier`` is the earlier compared edition (ISO date): a date before it is about the state
    before the change ("der seit 1. Juli 2025 geltende Tarif") and is not checked as its date."""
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
        found = _denied(text, named, supplied, records, excerpts) if named else None
        if found is None:  # a stated step is checked wherever it stands, named or not
            found = _step_check(text, positions, excerpts)
        if found is None and where == "claims" and citations:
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
        if found is None:  # a date under missing evidence is shown too, so it is checked
            found = _date_check(text, named, positions, earlier)
        if (
            found is None
            and where == "claims"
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


def _step_check(
    text: str, positions: Sequence[Mapping], excerpts: Mapping[str, Sequence] | None
) -> tuple[str, str] | None:
    """A stated tax-point step the official record of its own position lacks, or a step whose
    position the wording leaves open (not checkable). A position the brief does not cover is
    not checked here, and never exempts a selected one."""
    selected = {p["bag_code"] for p in positions}
    paired, left_open = _paired_steps(text, positions)
    wrong = [
        f"{a} → {b} ({p['bag_code']})"
        for (a, b), p in paired
        if p["bag_code"] in selected and not _has_step(p, a, b)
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
        if m[1]:
            day = (int(m[3]), MONTHS.index(m[2].lower()) + 1, int(m[1]))
        elif m[4]:
            day = (int(m[6]), int(m[5]), int(m[4]))
        elif m[7]:
            day = (int(m[7]), int(m[8]), int(m[9]))
        else:
            day = (int(m[11]), MONTHS.index(m[10].lower()) + 1, None)
        old = bool(_OLD_STATE_AFTER.match(after)) or not CHANGE_WORD.search(sentence)
        found.append((*day, m[0], old, m.start()))
    return found


def _long_date(iso: str) -> str:
    year, month, day = (int(x) for x in iso.split("-"))
    return f"{day}. {MONTHS[month - 1].capitalize()} {year}"


def _step_editions(position: Mapping, a: str, b: str) -> list[str]:
    """The editions from which the brief applies the position's step a → b."""
    stated = (_decimal(a), _decimal(b))
    return sorted(
        {e for x, y, e in _edition_steps(position) if e and stated == (_decimal(x), _decimal(y))}
    )


def _on(claimed: tuple, edition: str) -> bool:
    year, month, day = (int(x) for x in edition.split("-"))
    return claimed[:2] == (year, month) and claimed[2] in (None, day)


def _date_check(
    text: str,
    named: Sequence[Mapping],
    positions: Sequence[Mapping],
    earlier: str | None,
) -> tuple[str, str] | None:
    """A claimed effective date that is not the date from which the brief's official edition
    applies the change of the position it is stated for, or any date where the brief names none (a
    removed position). A date is stated for the positions its own part of the statement names, else
    for those the statement names, else for those its tax-point steps belong to (_paired_steps: a
    statement that names no position and states no step, "das Handbuch tritt per 1. Juli 2026 in
    Kraft", dates nothing of theirs). The date of a step the claim states is that step's edition; as
    many dates as steps pair in order. A date before the earlier edition stands where it may date the state before the
    change ("der seit 1. Juli 2025 geltende Tarif"); where its sentence speaks of the change ("die
    Senkung gilt ab 1. Juli 2025") it is checked."""
    start = tuple(int(x) for x in earlier.split("-")) if earlier else (0, 0, 0)
    dates = [
        c for c in _effective_dates(text) if not (c[4] and (c[0], c[1], c[2] or 1) < start)
    ]
    if not dates:
        return None
    paired, _ = _paired_steps(text, positions)
    subjects = list(named) or list(
        {q["bag_code"]: q for _, q in paired}.values()
    )
    # each date belongs to the positions its own part names (a part ends at a sentence end, a
    # semicolon or a contrast, "..., aber"); a part naming none continues the one before it, and
    # before any part names one the statement's subjects hold
    cuts = sorted(
        {0, len(text)}
        | {m.end() for m in HARD_BOUNDARY.finditer(text)}
        | {m.end() for m in CLAUSE.finditer(text)}
    )
    parts, carried = [], list(subjects)
    for a, b in zip(cuts, cuts[1:]):
        carried = [p for p in positions if names(text[a:b], p)] or carried
        parts.append((a, b, carried))
    dated: dict[str, tuple[Mapping, list]] = {}
    for c in dates:
        for p in next(whose for a, b, whose in parts if a <= c[5] < b):
            dated.setdefault(p["bag_code"], (p, []))[1].append(c)
    for p, claimed in dated.values():
        own = [(a, b) for (a, b), q in paired if q["bag_code"] == p["bag_code"]]
        if len(own) > 1 and len(own) == len(claimed):
            for (a, b), date in zip(own, claimed, strict=True):
                editions = _step_editions(p, a, b)
                if editions and not any(_on(date, e) for e in editions):
                    return (
                        "validity_date",
                        f"Laut Brief gilt der Schritt {a} → {b} von {p['bag_code']} ab "
                        + " bzw. ".join(_long_date(e) for e in editions)
                        + f" (Stichtag der amtlichen Fassung); die Aussage nennt {date[3]}.",
                    )
            continue
        allowed = (
            sorted({e for a, b in own for e in _step_editions(p, a, b)})
            if own
            else _change_editions(p)
        )
        if not allowed:
            return (
                "validity_open",
                f"Der Brief nennt kein Datum, ab dem die Änderung von {p['bag_code']} gilt; das "
                "Datum der Aussage ist nicht geprüft.",
            )
        wrong = [c[3] for c in claimed if not any(_on(c, e) for e in allowed)]
        if wrong:
            return (
                "validity_date",
                f"Laut Brief gilt die Änderung von {p['bag_code']} ab "
                + " bzw. ".join(_long_date(e) for e in allowed)
                + " (Stichtag der amtlichen Fassung); die Aussage nennt "
                + ", ".join(wrong)
                + ".",
            )
    return None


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
