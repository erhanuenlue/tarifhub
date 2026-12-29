"""The reviewed reader of the import: a larger model reads a section for one change, a critic checks.

For one official change and one section of the commentary the reader answers for every sentence
whether it gives the reason of this change and whether it describes it. The critic then gets each
sentence the reader calls a reason, alone, and can only strike it. Code decides which pairs are
asked (``asked``) and which role a kept sentence gets (``roles``). Rule and measurement:
docs/evidence/2026-12-29-reviewed-reader/rule.md. The two instructions are those of the experiment
of 28 December 2026 (docs/evidence/2026-12-28-reason-review.md), byte for byte.

What leaves the machine: the change as reviewed_change.py tells it from the public list, and the
sentences and the heading of the public commentary's section. Nothing else.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

import anthropic
import change_brief
import change_evidence as ev
import reviewed_change
import section_reader
from section_reader import ChangeGroup, Link, Reading, Section, Sentence

HERE = Path(__file__).resolve().parent
MODEL = "claude-sonnet-5-6"
EFFORT = "medium"
MAX_TOKENS = 16000
TIMEOUT_S = 600.0
TRIES = 2  # an answer that cannot be used is asked for once more
PROMPT_VERSION = "reviewed-reader-1"  # raised with any change of a request, a schema or a setting
MODEL_ID = f"anthropic/{MODEL}"
USD_PER_MILLION = (2.0, 10.0)  # input, output: Anthropic's list prices of December 2026
BASE_URL = "https://api.anthropic.com"

_ENTRY = {
    "type": "object",
    "properties": {
        "gilt_fuer": {"type": "string"},
        "grund": {"type": "boolean"},
        "aenderung": {"type": "boolean"},
    },
    "required": ["gilt_fuer", "grund", "aenderung"],
    "additionalProperties": False,
}
_YES_NO = {"type": "string", "enum": ["ja", "nein", "unklar"]}
CRITIC_SCHEMA = {
    "type": "object",
    "properties": {
        "gilt_fuer": {"type": "string"},
        "trifft_zu": _YES_NO,
        "erklaert_warum": _YES_NO,
        "urteil": {"type": "string", "enum": ["bleibt", "weg", "unklar"]},
    },
    "required": ["gilt_fuer", "trifft_zu", "erklaert_warum", "urteil"],
    "additionalProperties": False,
}
KEPT, UNREADABLE = "bleibt", "unlesbar"


class Unavailable(RuntimeError):
    """A request brought no answer, or the limit is reached. The reading stops; it is no failed
    reading, and what was read before stays. Only the error class and HTTP status may reach the log."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code, self.detail = code, detail


@cache
def instruction(role: str) -> str:
    """The instruction of the ``reader`` or the ``critic``."""
    name = {"reader": "reviewed_reader_instruction", "critic": "reviewed_critic_instruction"}[role]
    return (HERE / f"{name}.txt").read_text(encoding="utf-8").strip()


def reader_schema(sids: Sequence[str]) -> dict:
    """One required key per sentence and no other: an answer of this form leaves none out."""
    return {
        "type": "object",
        "properties": dict.fromkeys(sids, _ENTRY),
        "required": list(sids),
        "additionalProperties": False,
    }


@cache
def identity() -> dict:
    """What an answer depends on besides its request: it stands in the stored comparison, and its
    hash in every reading's cache key."""
    return {
        "reader": "reviewed",
        "model": MODEL_ID,
        "critic_model": MODEL_ID,
        "effort": EFFORT,
        "max_tokens": MAX_TOKENS,
        "tries": TRIES,
        "prompt_version": PROMPT_VERSION,
        "instruction_sha256": _sha(instruction("reader")),
        "critic_instruction_sha256": _sha(instruction("critic")),
    }


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# --------------------------------------------------------------------------- #
# The requests
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Case:
    """One change and one section, as the two models read them."""

    title: str
    change: str
    positions: str
    edition: str  # ISO
    number: str
    section_title: str
    sentences: tuple[Sentence, ...]


def case_of(group: ChangeGroup, section: Section) -> Case:
    """The case of a machine-made change: told by reviewed_change.py, the section without its
    footnotes, the positions the section names first."""
    first = [p for p in group.positions if section.names(p)]
    return Case(
        title=reviewed_change.title(group),
        change=reviewed_change.text(group),
        positions=reviewed_change.positions(group.positions, first),
        edition=section.edition,
        number=section.number,
        section_title=section.title,
        sentences=tuple(s for s in section.sentences if s.sid.startswith("S")),
    )


_NUMBER = r"(?<![\d.])\d{4}(?:\.\d{2})?(?![\d]|\.\d)"
_RANGE = re.compile(rf"({_NUMBER})\s*(?:-|–|bis)\s*({_NUMBER})")


def positions_named(text: str) -> list[str]:
    """The positions a text names, by number or range. Four digits without a decimal part count
    only beside the word «Position» and never as a year."""
    beside = "osition" in text

    def is_position(number: str) -> bool:
        return "." in number or (beside and not 1900 <= int(number) <= 2099)

    named = {}
    ranges = [m for m in _RANGE.finditer(text) if is_position(m[1]) and is_position(m[2])]
    for m in ranges:
        named[m.start()] = f"{m[1]} bis {m[2]}"
    for m in re.finditer(_NUMBER, text):
        if is_position(m[0]) and not any(r.start() <= m.start() < r.end() for r in ranges):
            named[m.start()] = m[0]
    return list(dict.fromkeys(named[start] for start in sorted(named)))


def _change_lines(case: Case) -> list[str]:
    return [
        f"ÄNDERUNG: {case.title}. {case.change}",
        f"BETRIFFT: {case.positions}",
        f"GÜLTIG AB: {change_brief.long_date(date.fromisoformat(case.edition))}",
    ]


def reader_text(case: Case) -> str:
    """The reader's request: the change and every sentence of the section."""
    count = len(case.sentences)
    return "\n".join(
        [
            instruction("reader"),
            "",
            *_change_lines(case),
            "",
            f"ABSCHNITT {case.number}: {case.section_title}",
            *(f"{s.sid} (Seite {s.page}): {s.text}" for s in case.sentences),
            "",
            f"Gib für jeden der {count} Sätze (S1 bis S{count}) genau einen Eintrag an, "
            "der Reihe nach.",
        ]
    )


def critic_text(case: Case, sid: str) -> str:
    """The critic's request: one marked sentence, up to three before it and two after it, and the
    positions code found in it."""
    at = [s.sid for s in case.sentences].index(sid)
    named = positions_named(case.sentences[at].text)
    return "\n".join(
        [
            instruction("critic"),
            "",
            *_change_lines(case),
            "",
            f"ABSCHNITT: {case.section_title}",
            *(
                f"{'>>> ' if s.sid == sid else ''}{s.text}"
                for s in case.sentences[max(0, at - 3) : at + 3]
            ),
            "",
            f"Dieser Satz nennt: {', '.join(named) if named else 'keine Position'}",
            f"Die Änderung betrifft: {case.positions}",
        ]
    )


# --------------------------------------------------------------------------- #
# The answers
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Answer:
    """What one request brought. ``raw`` is the text of the answer, as it came."""

    raw: str
    stop: str | None
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0
    answered_by: str = ""  # the model and the message, as the provider names them
    message_id: str = ""

    @property
    def cost_usd(self) -> float:
        """The list price of the answer's tokens."""
        into, out = USD_PER_MILLION
        return (self.input_tokens * into + self.output_tokens * out) / 1_000_000


class Unusable(ValueError):
    """An answer that is cut, refused or not of the schema; its message quotes no document."""


class _Pairs(list):
    """A JSON object as its pairs, so that a key written twice is still there twice."""


def _object(answer: Answer) -> _Pairs:
    if answer.stop != "end_turn":
        raise Unusable(f"nicht fertig geworden ({answer.stop})")
    try:
        data = json.loads(answer.raw, object_pairs_hook=_Pairs)
    except ValueError:
        raise Unusable("kein lesbares JSON") from None
    if not isinstance(data, _Pairs):
        raise Unusable("nicht im verlangten Format")
    return data


def _fields(pairs: _Pairs, schema: dict) -> dict:
    """Require the exact schema keys before collapsing pairs into a dictionary."""
    if not isinstance(pairs, _Pairs) or len(pairs) != len(schema["required"]):
        raise Unusable("nicht im verlangten Format")
    fields = dict(pairs)
    if fields.keys() != schema["properties"].keys():
        raise Unusable("nicht im verlangten Format")
    return fields


def read_reader(answer: Answer, sids: Sequence[str]) -> tuple[list[str], list[str]]:
    """The sentences the reader calls a reason and those it says describe the change. Every
    sentence must be there exactly once and none invented (Unusable otherwise)."""
    entries: dict[str, dict] = {}
    for key, value in _object(answer):
        if key not in sids:
            raise Unusable("nennt Sätze, die es nicht gibt")
        if key in entries:
            raise Unusable(f"nennt Sätze doppelt: {key}")
        entry = _fields(value, _ENTRY)
        if not (
            isinstance(entry.get("gilt_fuer"), str)
            and isinstance(entry.get("grund"), bool)
            and isinstance(entry.get("aenderung"), bool)
        ):
            raise Unusable("nicht im verlangten Format")
        entries[key] = entry
    if missing := [s for s in sids if s not in entries]:
        raise Unusable(f"lässt Sätze aus: {', '.join(missing)}")
    return [s for s in sids if entries[s]["grund"]], [s for s in sids if entries[s]["aenderung"]]


def read_critic(answer: Answer) -> str:
    """The critic's verdict: bleibt, weg or unklar (Unusable otherwise)."""
    data = _fields(_object(answer), CRITIC_SCHEMA)
    for key, spec in CRITIC_SCHEMA["properties"].items():
        if not isinstance(data.get(key), str) or data[key] not in spec.get("enum", [data[key]]):
            raise Unusable("nicht im verlangten Format")
    return data["urteil"]


class Claude:
    """The model behind both roles. ``ask`` sends one request and never repeats it: no answer raises
    Unavailable. ``limit_usd`` is a guard against a loop over all requests of this object, not a
    budget to aim at."""

    model_id = MODEL_ID

    def __init__(self, api_key: str, *, limit_usd: float, client=None) -> None:
        if client is None:
            client = anthropic.Anthropic(
                api_key=api_key, base_url=BASE_URL, max_retries=0, timeout=TIMEOUT_S
            )
        self._client = client
        self.limit_usd = limit_usd
        self.spent_usd = 0.0
        self._lock = threading.Lock()

    def ask(self, role: str, text: str, schema: dict, sid: str, attempt: int) -> Answer:
        """One request (``role``, ``sid`` and ``attempt`` say whose, for a log). No thinking setting, no temperature, no tool choice and no fallback: a
        refusal stays an answer of this model."""
        if self.spent_usd >= self.limit_usd:
            raise Unavailable("limit")
        started = time.perf_counter()
        try:
            message = self._client.messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                messages=[{"role": "user", "content": text}],
                output_config={
                    "effort": EFFORT,
                    "format": {"type": "json_schema", "schema": schema},
                },
            )
        except anthropic.APIError as exc:
            detail = f"HTTP {exc.status_code}" if isinstance(exc, anthropic.APIStatusError) else ""
            raise Unavailable(type(exc).__name__, detail) from None
        texts = [block.text for block in message.content if block.type == "text"]
        answer = Answer(
            raw="".join(texts),
            stop=message.stop_reason,
            input_tokens=message.usage.input_tokens,
            output_tokens=message.usage.output_tokens,
            seconds=round(time.perf_counter() - started, 3),
            answered_by=message.model,
            message_id=message.id,
        )
        with self._lock:
            self.spent_usd += answer.cost_usd
        return answer


# --------------------------------------------------------------------------- #
# One change and one section
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Review:
    """What reader and critic said about one case. ``marked`` are the reader's reasons, ``verdicts``
    the critic's word on each; only ``bleibt`` stays."""

    status: str  # read or failed
    marked: tuple[str, ...] = ()
    described: tuple[str, ...] = ()
    verdicts: tuple[tuple[str, str], ...] = ()
    problems: tuple[str, ...] = ()
    calls: tuple[dict, ...] = ()  # role, sid, attempt, stop, tokens, seconds, cost; no text

    @property
    def kept(self) -> tuple[str, ...]:
        """The reasons that stay."""
        verdict = dict(self.verdicts)
        return tuple(s for s in self.marked if verdict.get(s) == KEPT)

    @property
    def struck(self) -> tuple[str, ...]:
        """The reasons the critic did not let stand."""
        return tuple(s for s in self.marked if s not in self.kept)


Ask = Callable[[str, str, dict, str, int], Answer]


def review(case: Case, ask: Ask) -> Review:
    """Reader, then the critic once per marked sentence. ``ask(role, text, schema, sid, attempt)``
    brings one answer (``sid`` is empty for the reader) or raises Unavailable. An answer that cannot
    be used is asked for once more; the second one that cannot be used makes the reading a failed
    one, and nothing of it counts."""
    calls: list[dict] = []
    problems: list[str] = []

    def usable(role: str, text: str, schema: dict, sid: str, read: Callable[[Answer], object]):
        who = "Leser" if role == "reader" else f"Gegenleser {sid}"
        for attempt in range(1, TRIES + 1):
            answer = ask(role, text, schema, sid, attempt)
            calls.append(
                {
                    "role": role,
                    "sid": sid,
                    "attempt": attempt,
                    "stop": answer.stop,
                    "input_tokens": answer.input_tokens,
                    "output_tokens": answer.output_tokens,
                    "seconds": answer.seconds,
                    "cost_usd": round(answer.cost_usd, 6),
                }
            )
            try:
                return read(answer)
            except Unusable as why:
                problems.append(f"{who}, Versuch {attempt}: Antwort unbrauchbar: {why}")
        return None

    sids = [s.sid for s in case.sentences]
    reading = usable(
        "reader", reader_text(case), reader_schema(sids), "", lambda a: read_reader(a, sids)
    )
    if reading is None:
        return Review("failed", problems=tuple(problems), calls=tuple(calls))
    marked, described = reading
    verdicts = [
        (sid, usable("critic", critic_text(case, sid), CRITIC_SCHEMA, sid, read_critic) or UNREADABLE)
        for sid in marked
    ]
    failed = any(verdict == UNREADABLE for _, verdict in verdicts)
    return Review(
        "failed" if failed else "read",
        tuple(marked),
        tuple(described),
        tuple(verdicts),
        tuple(problems),
        tuple(calls),
    )


# --------------------------------------------------------------------------- #
# In the import
# --------------------------------------------------------------------------- #


def basis(
    group: ChangeGroup, section: Section, common: Iterable[str] = frozenset()
) -> tuple[str, list[str]] | None:
    """How a section concerns a change: the import's own link rule, asked of the whole section
    before a model reads it. None: the pair is not asked."""
    found = section_reader.basis_in_section(group, section, common)
    if group.kind != "text":
        return found if found is not None and found[0] in ("named", "designation") else None
    if found is not None:
        return found
    whole = " ".join(s.text for s in section.sentences)
    hits = ev.content_hits(whole, group.removed, group.inserted, common)
    return ("content", hits) if hits else None


def asked(
    groups: Sequence[ChangeGroup], found: Sequence[Section]
) -> list[tuple[Section, ChangeGroup]]:
    """The pairs of a section and a change that are read, in the order of the commentary."""
    common = section_reader.common_words(found)
    return [(s, g) for s in found for g in groups if basis(g, s, common) is not None]


def cache_key(section: Section, group: ChangeGroup) -> str:
    """The identity of a reading: model, settings, both instructions, the whole request and the
    group's name in this comparison (a stored link names it)."""
    parts = [
        json.dumps(identity(), sort_keys=True),
        json.dumps(CRITIC_SCHEMA, sort_keys=True),
        json.dumps(_ENTRY, sort_keys=True),
        section.key,
        group.gid + group.key(),
        reader_text(case_of(group, section)),
    ]
    return _sha("\n".join(parts))


def read_pair(section: Section, group: ChangeGroup, ask: Ask) -> Reading:
    """One pair read by both models."""
    return reading_of(section, group, review(case_of(group, section), ask))


def reading_of(section: Section, group: ChangeGroup, done: Review) -> Reading:
    """A review as the import keeps it: a Reading of the section that was offered this one change.
    It names what the critic struck by number only; no text of a model is in it."""
    read = done.status == "read"
    link = Link(group.gid, done.described, done.kept)
    return Reading(
        section=section.key,
        cache_key=cache_key(section, group),
        model=MODEL_ID,
        prompt_version=PROMPT_VERSION,
        status=done.status,
        links=(link,) if read and (link.change or link.reason) else (),
        problems=done.problems,
        prompt_tokens=sum(c["input_tokens"] for c in done.calls),
        output_tokens=sum(c["output_tokens"] for c in done.calls),
        seconds=round(sum(c["seconds"] for c in done.calls), 1),
        attempts=sum(c["role"] == "reader" for c in done.calls),
        offered=(group.gid,),
        review={
            "struck": list(done.struck) if read else [],
            "calls": len(done.calls),
            "cost_usd": round(sum(c["cost_usd"] for c in done.calls), 6),
        },
    )


def roles(
    group: ChangeGroup, section: Section, link: Link, common: Iterable[str] = frozenset()
) -> dict[str, list[tuple[str, str]]]:
    """The role of every sentence of a reading, as section_reader.roles gives it for the local
    reader. The critic takes the place of the list of words that give a reason and of the rule on
    foreign position numbers. What stays: in a section whose heading names another position a reason
    must also name this change, and a description must name it in every section."""
    other = bool(section.owners()) and not (section.owners() & set(group.positions))
    out: dict[str, list[tuple[str, str]]] = {
        k: [] for k in ("statements", "reasons", "background", "validity", "dropped")
    }
    for sid in dict.fromkeys((*link.change, *link.reason)):
        sentence = section.sentence(sid)
        named = section_reader.mentions(group, section, sid, common) is not None
        given = [("validity", "; ".join(v)) for v in [ev.validity_rules(sentence.text)] if v]
        if sid in link.change and named:
            given.append(("statements", "beschreibt die Änderung"))
        if sid in link.reason and (named or not other):
            given.append(("reasons", "nennt einen Grund, vom Gegenleser bestätigt"))
        if not given:
            given.append(
                (
                    "background",
                    "Abschnitt einer anderen Position, nennt diese Änderung nicht"
                    if other and not named
                    else "vom Leser zugeordnet, nennt diese Änderung nicht: Hintergrund",
                )
            )
        for role, rule in given:
            out[role].append((sid, rule))
    return out


def hold(
    group: ChangeGroup, section: Section, link: Link, common: Iterable[str] = frozenset()
) -> tuple[str, list[str]] | str:
    """How the link of a pair that was read holds: by the rule the pair was asked with, whatever the
    link says (the place of section_reader.link_basis)."""
    return basis(group, section, common) or (
        f"Abschnitt {section.number} nennt diese Änderung nicht"
    )
