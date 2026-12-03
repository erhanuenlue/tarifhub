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
STEPS = (
    re.compile(rf"von\s+({NUMBER})\s*(?:TP|Taxpunkten?)?\s+auf\s+({NUMBER})"),
    re.compile(rf"({NUMBER})\s*(?:TP\s*)?(?:→|->)\s*({NUMBER})"),
)
CODE = ev.CODE  # one position-number pattern for the reader, the brief and this check
# where one statement of a step ends and the next begins (a decimal comma has no space after it)
STEP_BOUNDARY = re.compile(r";\s*|,\s+|\s+(?:und|sowie)\s+")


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


def _mentions(text: str, positions: Sequence[Mapping]) -> list[tuple[int, Mapping]]:
    """Where the text names each position: by number, or by a short designation (as names())."""
    found = []
    for p in positions:
        number = rf"(?<![\d.]){re.escape(p['bag_code'])}(?![\d])"
        found += [(m.start(), p) for m in re.finditer(number, text)]
        designation = (p.get("designation") or "").strip()
        if 6 <= len(designation) <= SHORT_DESIGNATION:
            start = text.casefold().find(designation.casefold())
            while start >= 0:
                found.append((start, p))
                start = text.casefold().find(designation.casefold(), start + 1)
    return found


def _paired_steps(
    text: str, positions: Sequence[Mapping]
) -> list[tuple[tuple[str, str], list[Mapping]]]:
    """Each tax-point step the text states, with the positions it is checked against.

    The text is cut into statements where a step was stated and a boundary follows (";", ", ",
    "und", "sowie"); a list of positions before its steps stays one statement ("4700.00 und
    1368.00 ändern sich von ... beziehungsweise von ..."). In a statement with as many positions
    as steps they pair in order; otherwise a step belongs to the position named last before it
    (or first after it). A statement that names no selected position ("das
    Neugeborenen-Screening") is checked against all of them.
    """
    events = sorted(
        [(at, 0, p) for at, p in _mentions(text, positions)]
        + [
            (m.start(), 1, (m.group(1), m.group(2)))
            for rule in STEPS
            for m in rule.finditer(text)
        ]
        + [(m.start(), 2, None) for m in STEP_BOUNDARY.finditer(text)],
        key=lambda e: (e[0], e[1]),
    )
    statements: list[list[tuple[int, object]]] = [[]]
    for _, kind, value in events:
        if kind == 2:
            if any(k == 1 for k, _ in statements[-1]):
                statements.append([])
            continue
        last = statements[-1]
        if kind == 0 and last and last[-1][0] == 0 and last[-1][1] is value:
            continue  # the same position named twice in a row ("4700.00 Auftragstaxe")
        last.append((kind, value))
    paired = []
    for statement in statements:
        named = [v for k, v in statement if k == 0]
        steps = [v for k, v in statement if k == 1]
        if not named:
            paired += [(step, list(positions)) for step in steps]
        elif len(named) == len(steps):
            paired += [(step, [p]) for step, p in zip(steps, named)]
        else:
            for n, (kind, value) in enumerate(statement):
                if kind != 1:
                    continue
                before = [v for k, v in statement[:n] if k == 0]
                after = [v for k, v in statement[n + 1 :] if k == 0]
                paired.append((value, [before[-1] if before else after[0]]))
    return paired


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
    parts = [f"Taxpunkte {a} → {b}" for a, b in _steps(position)]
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


def _decimal(value: str) -> Decimal | None:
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


def verify(
    answer: Mapping | None,
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
    supplied: Sequence[str],
    excerpts: Mapping[str, Sequence] | None = None,
) -> dict:
    """Check an answer against the brief before it is shown: which statements to withhold and
    why, and per position how the official change, the commentary and an open reason came out."""
    if not answer:
        return {"status": "not_checked", "withheld": [], "checks": []}
    selected = {p["bag_code"] for p in positions}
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
        if not named:
            continue
        words = _words(text)
        found = _denied(text, named, supplied, records, excerpts)
        if (
            found is None
            and where == "claims"
            and any(_numbered(text, p) for p in named)
        ):
            others = set(CODE.findall(text)) - selected
            # every stated step is checked against its own position (_paired_steps)
            wrong = [
                f"{a} → {b}"
                for (a, b), own in _paired_steps(text, positions)
                if (_decimal(a), _decimal(b))
                not in {(_decimal(x), _decimal(y)) for p in own for x, y in _steps(p)}
            ]
            if wrong and not others:
                found = (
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
                        "reason",
                        f"Der Brief lässt die Begründung von {p['bag_code']} offen; "
                        "die zitierten Passagen nennen die Position nicht.",
                    )
                    break
        if (
            found is None
            and where == "claims"
            and citations
            and VALIDITY_CLAIM.search(text)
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
