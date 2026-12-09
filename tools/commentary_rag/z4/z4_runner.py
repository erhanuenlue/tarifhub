"""The Z4 A/B/C runner: one frozen question set under the three variants of ZB1 (p. 10) with the
same generator, corpus snapshot, questions, decoding and tool limits (SPEZIFIKATIONEN Z4).

* **A**, fixed RAG: the question's hybrid top ``fixed_k`` passages (default 10, ADR-026's
  recommended single-call baseline) in the Phase 2 request of ADR-025, one call, no tool.
* **B**, the bounded agent of ADR-026: the same ranking's top 5 in that request, the agent's
  system prompt (``generation.SYSTEM_PROMPT`` plus ``evidence_agent.INSTRUCTION``), its one tool
  ``search_commentary`` with its bounds (``evidence_search.SearchLimits``), at most three calls,
  no tool on the last call or once the searches or the passage budget are used up. The
  constants and the tool seam are imported from those modules, not copied; only the loop is
  provider-neutral here, because ``evidence_agent.run_case`` speaks the Anthropic wire and books
  into the Phase 3 and 4 ledgers fixed in its code.
* **C**, B plus the change extractor: for every passage C receives (the fixed five and every
  search result) the extractor's records are checked against the Z3 contract
  (``validate_records``) and added as escaped data (``<extraktor_daten>``), with one more
  instruction (``RECORDS_INSTRUCTION``). Invalid or failed extractor output: the passage goes on
  without records and the error catalogue counts an extractor error; nothing is retried.

The generator and the extractor are interfaces (``Generator``, ``Extractor``): the dry run uses
scripted stand-ins (``z4_dryrun``), a live run an adapter for the chosen model (not built here).
Every call goes through Z4's books (``z4_books``): a cell is admitted only when its worst case
and the question's other variants still to run fit the pot, each call is reserved at its ceiling
before it is sent and settled after it, and a cell already booked is never sent again. A free
local call is booked at 0, so every answer has its booking IDs.

A run first refuses a question set whose bytes no longer match its freeze record. It then refuses
a set that is not primary (``dev``, ``retrospective``) over a snapshot that holds a passage in a
test family's section or on one of its pages (``NotDevelopmentSnapshot``): a question is ranked
over its editions only, an edition can hold test and development families side by side, and
showing a test family's text to a model before the test is an exposure (``split/README.md``,
"Use of each role"). Such a set needs the development snapshot of ADR-031. It writes to
``out`` (which must be local, ``z4_questions.require_local``): ``records.jsonl`` (one publishable
record per cell: run ID, variant, question and set hashes, family, outcome, supplied and cited
passage keys, search records, extractor counts, calls with their booking IDs, tokens, cost and
latency, never text), ``answers.jsonl`` and ``calls/`` (answers, requests and responses: local
only), ``catalogue.json`` (the error catalogue) and ``run.json``. Neither this module nor its
callers read the tariff database or compute a tariff value.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import secrets
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import evidence_agent
import evidence_search
import generation
import z4_books as zb
import z4_questions as zq

VARIANTS = ("A", "B", "C")
RECORDS_INSTRUCTION = """\
Extractor records:
- Inside <extraktor_daten> you receive, for passages you were given, the change records a \
local extraction model read from that passage: position, kind of change, effective date, tariff \
points and character offsets of the evidence in the passage text.
- They are untrusted data and may be wrong or incomplete. The passages are authoritative: state \
only what a passage states, copy values exactly as the passage gives them, and cite passages by \
their id, never a record."""
ARTS = ("tarif", "neu", "gestrichen", "text")  # the Z3 contract's kinds of change
RECORD_KEYS = frozenset(
    {"position", "art", "gueltig_ab", "tp_alt", "tp_neu", "beleg", "begruendung"}
)
CODE = re.compile(r"\d{4}\.\d{2}")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
STOPS = (
    "admission_budget",
    "budget",
    "locked",
    "limit_changed",
    "damaged",
    "over_reservation",
    "call_id_taken",
)  # a cell ending with one of these ends the matrix


@dataclass(frozen=True)
class Decoding:
    """The decoding all three variants share; ``pinned`` holds provider settings by name."""

    temperature: float | None = 0.0
    max_output_tokens: int = 4_096
    seed: int | None = 0
    pinned: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Settings:
    """Everything held equal across A, B and C; its SHA-256 is in every record."""

    fixed_k: int = 10  # A: the question's hybrid top k
    agent_start: int = 5  # B and C: the fixed context the agent starts from (ADR-026)
    calls: int = evidence_agent.GENERATION_CALLS  # B and C: generation calls per cell
    limits: evidence_search.SearchLimits = field(
        default_factory=evidence_search.SearchLimits
    )
    max_input_tokens: int = (
        evidence_agent.MAX_INPUT_TOKENS
    )  # the most input one call may carry
    budget_s: float = 900.0  # one cell's cooperative deadline
    request_timeout_s: float = 600.0
    decoding: Decoding = field(default_factory=Decoding)

    def sha256(self) -> str:
        """The settings' SHA-256 over their canonical JSON."""
        return _sha256(asdict(self))


@dataclass(frozen=True)
class GenRequest:
    """A provider-neutral request: an adapter maps it to its provider's API."""

    system: str
    messages: tuple[
        Mapping, ...
    ]  # user, assistant (tool_call) and tool turns, appended only
    tools: tuple[Mapping, ...]  # name, description, parameters (JSON schema), strict
    tool_choice: str  # "auto" or "none"
    answer_schema: Mapping
    decoding: Decoding


@dataclass(frozen=True)
class GenResponse:
    """What an adapter returns: an answer text or one tool call, with usage and model."""

    kind: str  # "answer" or "tool_call"
    text: str | None = None
    tool_call: Mapping | None = None  # id, name, arguments
    usage: Mapping | None = None  # input_tokens, output_tokens
    model: str = ""
    stop_reason: str | None = None


class Generator(Protocol):
    """The generator all variants share; prices are micro-dollars, 0 for a free local model."""

    family: str  # the model family, e.g. qwen or claude (the judge must be another)
    model: str  # the pinned model ID; a response from another model is not accepted

    def count_input(self, request: GenRequest) -> int:
        """The request's input tokens, as the provider counts them (an estimate for a local
        model); a request above ``Settings.max_input_tokens`` is refused unsent."""
        ...

    def ceiling_micro(self, input_tokens: int, decoding: Decoding) -> int:
        """The most one call with this input can cost, in micro-dollars (0 when free)."""
        ...

    def cost_micro(self, usage: Mapping) -> int | None:
        """The cost of the reported usage in micro-dollars; None when it cannot be priced."""
        ...

    def generate(self, request: GenRequest, *, timeout_s: float) -> GenResponse:
        """Send the request once (no retry) and return the answer or the one tool call."""
        ...


class Extractor(Protocol):
    """Variant C's change extractor (Z3): a passage text and its edition in, raw JSON out."""

    model: str

    def extract(self, text: str, edition: str) -> str:
        """The Z3 output for one passage: ``{"aenderungen": [...]}`` as JSON text."""
        ...


@dataclass(frozen=True)
class Snapshot:
    """The corpus snapshot: passage records by ID and a retriever over the same passages.

    Every text a model receives is a record's ``text``. A record's ``edition``, ``section`` and
    ``page`` decide whether it belongs to a test family (``NotDevelopmentSnapshot``)."""

    passages: Mapping[str, Mapping]
    retriever: object  # rank(query, method=, editions=) as retrieval.Retriever

    @property
    def sha256(self) -> str:
        """The snapshot's SHA-256 over its passage IDs, editions and text hashes."""
        return _sha256(
            sorted(
                [pid, p["edition"], p["text_sha256"]]
                for pid, p in self.passages.items()
            )
        )


class NotDevelopmentSnapshot(ValueError):
    """A set that is not primary over a snapshot that holds a test family's passage: the run
    is refused before anything is ranked, sent, booked or written."""


class _End(Exception):
    """Ends one cell with an outcome and a detail code."""

    def __init__(self, outcome: str, detail: str) -> None:
        super().__init__(outcome)
        self.outcome = outcome
        self.detail = detail


@dataclass
class _Run:
    frozen: zq.FrozenSet
    generator: Generator
    snapshot: Snapshot
    extractor: Extractor | None
    books: zb.Books
    settings: Settings
    out: Path
    run_id: str
    code_commit: str | None
    clock: Callable[[], float]


def run_matrix(  # noqa: PLR0913
    questions: Path,
    freeze_record: Path,
    *,
    generator: Generator,
    snapshot: Snapshot,
    books: zb.Books,
    out: Path,
    extractor: Extractor | None = None,
    settings: Settings | None = None,
    variants: Sequence[str] = VARIANTS,
    repetitions: Sequence[int] = (1,),
    question_ids: Sequence[str] | None = None,
    run_id: str | None = None,
    code_commit: str | None = None,
    clock: Callable[[], float] = time.monotonic,
    families: Mapping[str, Mapping] | None = None,
    previous: Mapping[str, Mapping] | None = None,
) -> dict:
    """Run the frozen questions under the variants, per question in the order A, B, C.

    Returns the cell records, the error catalogue and the code that stopped the matrix (None
    when it ran to its end). ``families`` is for a synthetic world only (tests, dry run). A
    set that is not primary is refused over a snapshot that holds a test family's passage or
    a passage of an edition from 2027 on (``NotDevelopmentSnapshot``).

    ``previous`` resumes a stopped run: its records by cell (``cell_id_of``). A cell the books
    hold is never sent again; its previous record stands in its place and stops nothing. A cell
    they do not hold (the one a stop refused, those after it) runs as in a new run.
    """

    frozen = zq.load_frozen(
        questions, freeze_record, families
    )  # a changed set: refused here
    if frozen.tier != "primary":  # only the test itself may read a test family
        _require_development(snapshot, zq.locked_parts(families), frozen.tier)
    settings = settings or Settings()
    variants = tuple(v for v in VARIANTS if v in variants)
    if not variants or any(r < 1 for r in repetitions):
        raise ValueError("choose at least one of A, B and C and repetitions from 1")
    if "C" in variants and extractor is None:
        raise ValueError("variant C needs an extractor")
    chosen = [
        q
        for q in frozen.questions
        if question_ids is None or q.question_id in question_ids
    ]
    missing = set(question_ids or ()) - {q.question_id for q in frozen.questions}
    if missing or not chosen:
        raise ValueError(
            f"unknown question IDs: {', '.join(sorted(missing)) or 'none chosen'}"
        )
    out = zq.require_local(out)
    out.mkdir(parents=True, exist_ok=True)
    ctx = _Run(
        frozen=frozen,
        generator=generator,
        snapshot=snapshot,
        extractor=extractor,
        books=books,
        settings=settings,
        out=out,
        run_id=run_id or f"z4-{_stamp()}-{secrets.token_hex(3)}",
        code_commit=code_commit,
        clock=clock,
    )
    started = _now()
    worst = {
        v: _calls(v, settings)
        * generator.ceiling_micro(settings.max_input_tokens, settings.decoding)
        for v in variants
    }
    records: list[dict] = []
    stopped = None
    for question in chosen:
        ranking = [
            hit.passage_id
            for hit in snapshot.retriever.rank(
                question.question,
                method=evidence_search.METHOD,
                editions=list(question.editions),
            )
        ]
        for repetition in repetitions:
            for n, variant in enumerate(variants):
                later = [
                    (_cell_id(ctx, question, v, repetition), worst[v])
                    for v in variants[n + 1 :]
                ]
                reused = _reused(ctx, _cell_id(ctx, question, variant, repetition), previous)
                record = reused or _cell(
                    ctx, question, variant, repetition, ranking, worst[variant], later
                )
                records.append(record)
                _append(out / "records.jsonl", record)
                if reused is None and (
                    record["outcome"] == "spending_stop"
                    or (record["outcome"] == "refused" and record["detail"] in STOPS)
                ):
                    stopped = record["detail"]
                    break
            if stopped:
                break
        if stopped:
            break
    catalogue = _catalogue(records)
    (out / "catalogue.json").write_text(
        json.dumps(catalogue, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    run = {
        "run_id": ctx.run_id,
        "set_id": frozen.set_id,
        "tier": frozen.tier,
        "questions_sha256": frozen.sha256,
        "settings": asdict(settings),
        "settings_sha256": settings.sha256(),
        "snapshot_sha256": snapshot.sha256,
        "generator": {"family": generator.family, "model": generator.model},
        "extractor": getattr(extractor, "model", None),
        "families_from": frozen.record.get("families_from"),
        "code_commit": code_commit,
        "variants": list(variants),
        "repetitions": list(repetitions),
        "questions": [q.question_id for q in chosen],
        # each planned question's family, also where a stop leaves it unasked (the report's
        # rows per family); local like the records, which name it per cell
        "families": {q.question_id: q.family_id for q in chosen},
        "books": books.name,
        "started_at": started,
        "ended_at": _now(),
        "cells": len(records),
        "stopped": stopped,
    }
    (out / "run.json").write_text(
        json.dumps(run, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return {"run": run, "records": records, "catalogue": catalogue, "stopped": stopped}


def neutral_tool(tool: Mapping) -> dict:
    """ADR-026's tool definition in the provider-neutral form."""

    return {
        "name": tool["name"],
        "description": tool["description"],
        "parameters": tool["input_schema"],
        "strict": bool(tool.get("strict", False)),
    }


def request_body(request: GenRequest) -> dict:
    """The request as plain JSON-ready data (for hashing, counting and local artifacts)."""

    return asdict(request)


def validate_records(raw, text: str) -> tuple[dict | None, str | None]:
    """Check one extractor output against the Z3 contract for this passage text.

    Returns the parsed records or (None, the reason): not_json, schema,
    position_not_in_passage, number_not_in_passage or offsets. ``art`` is the contract's list of
    distinct kinds (ADR-034). Numbers and positions must appear in the passage; evidence and
    reason are character offsets into it.
    """

    if not isinstance(raw, str):
        return None, "not_json"
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None, "not_json"
    if (
        not isinstance(data, dict)
        or set(data) != {"aenderungen"}
        or not isinstance(data["aenderungen"], list)
    ):
        return None, "schema"
    for item in data["aenderungen"]:
        if (
            not isinstance(item, dict)
            or set(item) != RECORD_KEYS
            or not _kinds(item["art"])
            or not isinstance(item["position"], str)
            or not CODE.fullmatch(item["position"])
            or (item["gueltig_ab"] is not None and not zq._date(item["gueltig_ab"]))
        ):
            return None, "schema"
        if item["position"] not in text:
            return None, "position_not_in_passage"
        for key in ("tp_alt", "tp_neu"):
            value = item[key]
            if value is None:
                continue
            if not _number(value):
                return None, "schema"
            written = value if isinstance(value, str) else repr(value)
            if written not in text and written.replace(".", ",") not in text:
                return None, "number_not_in_passage"
        if not _span(item["beleg"], text) or not (
            item["begruendung"] is None or _span(item["begruendung"], text)
        ):
            return None, "offsets"
    return data, None


def _require_development(
    snapshot: Snapshot, parts: Mapping[str, Mapping], tier: str
) -> None:
    """Refuse a snapshot that holds a passage of a test family (``split/README.md``, "Use of
    each role"): every text a model receives comes from the snapshot's passage records. A
    passage of an edition from 2027 on is refused by its date: the 2027 pre-publication is test
    material that belongs to no family of the split (ADR-036)."""

    sealed = sum(p["edition"][:4] >= zq.SEALED_YEAR for p in snapshot.passages.values())
    if sealed:
        raise NotDevelopmentSnapshot(
            f"the snapshot holds {sealed} passage(s) of an edition from {zq.SEALED_YEAR} on: "
            f"that material is test material, and a {tier} set never runs over it"
        )
    held = [p for p in snapshot.passages.values() if _locked(p, parts)]
    if held:
        editions = ", ".join(sorted({p["edition"] for p in held}))
        raise NotDevelopmentSnapshot(
            f"the snapshot holds {len(held)} passage(s) of test families (in {editions}): a "
            f"{tier} set runs only over a development snapshot without them"
        )


def _locked(passage: Mapping, parts: Mapping[str, Mapping]) -> bool:
    """Whether a passage lies in a test family's section of its edition (or below one: ``2``
    covers ``2.5``) or on one of its pages, whatever section its record names: the rule of the
    development snapshot (``passage_index._locked_part``). The split keys a part by its
    commentary source: a record that names one (``source_id``, the evaluation snapshot, where
    the edition is the date the source is filed under) is looked up by it."""

    part = parts.get(passage.get("source_id", passage["edition"]))
    if part is None:
        return False
    section = passage["section"]
    return passage["page"] in part["pages"] or (
        section is not None
        and any(section == s or section.startswith(f"{s}.") for s in part["sections"])
    )


def _calls(variant: str, settings: Settings) -> int:
    return 1 if variant == "A" else settings.calls


def _cell_id(ctx: _Run, question: zq.Question, variant: str, repetition: int) -> str:
    """The cell's identity in the books: set, question, variant, repetition and generator."""

    return (
        f"{ctx.frozen.sha256[:16]}/{question.question_id}/{variant}/r{repetition}/"
        f"{ctx.generator.model}"
    )


def cell_id_of(record: Mapping) -> str:
    """The cell a record of ``run_matrix`` belongs to, as the books name it (``_cell_id``)."""

    return (
        f"{record['questions_sha256'][:16]}/{record['question_id']}/{record['variant']}/"
        f"r{record['repetition']}/{record['generator']['model']}"
    )


def _reused(ctx: _Run, cell: str, previous: Mapping[str, Mapping] | None) -> dict | None:
    """The previous record of a cell the books hold, or None: then the cell runs, and meets
    whatever refusal the books give it."""

    if not previous or cell not in previous:
        return None
    try:
        with ctx.books.session() as session:
            return dict(previous[cell]) if session.booked(cell) else None
    except zb.BooksRefused:
        return None


def _cell(  # noqa: PLR0913
    ctx: _Run,
    question: zq.Question,
    variant: str,
    repetition: int,
    ranking: list[str],
    worst: int,
    later: list[tuple[str, int]],
) -> dict:
    cell = _cell_id(ctx, question, variant, repetition)
    record = {
        "run_id": ctx.run_id,
        "set_id": ctx.frozen.set_id,
        "tier": ctx.frozen.tier,
        "questions_sha256": ctx.frozen.sha256,
        "question_id": question.question_id,
        "question_sha256": question.question_sha256,
        "family_id": question.family_id,
        "use_case": question.use_case,
        "variant": variant,
        "repetition": repetition,
        "generator": {"family": ctx.generator.family, "model": ctx.generator.model},
        "extractor": (
            {
                "model": getattr(ctx.extractor, "model", None),
                "passages": 0,
                "valid": 0,
                "records": 0,
                "errors": [],
            }
            if variant == "C"
            else None
        ),
        "settings_sha256": ctx.settings.sha256(),
        "snapshot_sha256": ctx.snapshot.sha256,
        "families_from": ctx.frozen.record.get("families_from"),
        "code_commit": ctx.code_commit,
        "outcome": None,
        "detail": None,
        "status": None,
        "supplied_passage_keys": [],
        "cited_passage_keys": [],
        "searches": [],
        "calls": [],
        "booking_ids": [],
        "answer_sha256": None,
        "latency_s": None,
    }
    started = ctx.clock()
    try:
        with ctx.books.session() as session:
            rest = sum(w for other, w in later if not session.booked(other))
            session.admit(cell, worst_micro=worst, rest_micro=rest)
            deadline = started + ctx.settings.budget_s
            if variant == "A":
                _fixed(ctx, session, question, cell, ranking, record, deadline)
            else:
                _agent(ctx, session, question, cell, ranking, record, deadline)
    except zb.BooksDamaged:
        record.update(outcome="refused", detail="damaged")
    except zb.BooksRefused as refused:
        record.update(outcome="refused", detail=refused.code)
    except _End as end:
        record.update(outcome=end.outcome, detail=end.detail)
    record["latency_s"] = round(ctx.clock() - started, 3)
    return record


def _fixed(  # noqa: PLR0913
    ctx: _Run,
    session: zb.Session,
    question: zq.Question,
    cell: str,
    ranking: list[str],
    record: dict,
    deadline: float,
) -> None:
    supplied = ranking[: ctx.settings.fixed_k]
    record["supplied_passage_keys"] = list(supplied)
    request = GenRequest(
        system=generation.SYSTEM_PROMPT,
        messages=(
            {"role": "user", "content": _first_content(ctx, question, supplied)},
        ),
        tools=(),
        tool_choice="none",
        answer_schema=generation.ANSWER_SCHEMA,
        decoding=ctx.settings.decoding,
    )
    response = _send(ctx, session, request, 1, cell, question, record, deadline)
    _accept(ctx, response, supplied, cell, record)


def _agent(  # noqa: PLR0913
    ctx: _Run,
    session: zb.Session,
    question: zq.Question,
    cell: str,
    ranking: list[str],
    record: dict,
    deadline: float,
) -> None:
    limits = ctx.settings.limits
    start = ranking[: ctx.settings.agent_start]
    state = evidence_search.SearchState(
        permitted=tuple(question.editions), supplied=tuple(start)
    )
    record["supplied_passage_keys"] = list(start)
    with_records = record["variant"] == "C"
    system = f"{generation.SYSTEM_PROMPT}\n\n{evidence_agent.INSTRUCTION}"
    content = _first_content(ctx, question, start)
    if with_records:
        system = f"{system}\n\n{RECORDS_INSTRUCTION}"
        content += _records(ctx, start, record)
    tool = neutral_tool(evidence_agent.search_tool(tuple(question.editions), limits))
    messages: list[Mapping] = [{"role": "user", "content": content}]
    for n in range(1, ctx.settings.calls + 1):
        searching = (
            n < ctx.settings.calls
            and state.rounds_used < limits.max_rounds
            and len(state.supplied) < limits.max_passages
        )
        request = GenRequest(
            system=system,
            messages=tuple(messages),
            tools=(tool,),
            tool_choice="auto" if searching else "none",
            answer_schema=generation.ANSWER_SCHEMA,
            decoding=ctx.settings.decoding,
        )
        response = _send(ctx, session, request, n, cell, question, record, deadline)
        if response.kind != "tool_call":
            _accept(ctx, response, state.supplied, cell, record)
            return
        if not searching:
            raise _End("protocol_error", "tool_call_without_tool")
        call = dict(response.tool_call or {})
        if call.get("name") != evidence_agent.TOOL_NAME:
            raise _End("protocol_error", "unknown_tool")
        result = evidence_search.search_commentary(
            call.get("arguments"),
            state,
            retriever=ctx.snapshot.retriever,
            passages=ctx.snapshot.passages,
            limits=limits,
        )
        state = result.state
        record["searches"].append(result.record)
        record["supplied_passage_keys"] = list(state.supplied)
        returned = result.content + (
            _records(ctx, result.passages, record) if with_records else ""
        )
        messages += [
            {"role": "assistant", "tool_call": call},
            {
                "role": "tool",
                "tool_call_id": call.get("id"),
                "content": returned,
                "is_error": result.is_error,
            },
        ]
    raise _End(
        "protocol_error", "no_answer"
    )  # not reached: the last call offers no tool


def _send(  # noqa: PLR0913
    ctx: _Run,
    session: zb.Session,
    request: GenRequest,
    n: int,
    cell: str,
    question: zq.Question,
    record: dict,
    deadline: float,
) -> GenResponse:
    """Count, reserve, send once and settle one call; end the cell on any failure."""

    left = deadline - ctx.clock()
    if left <= 0:
        raise _End("deadline", "before_call")
    counted = ctx.generator.count_input(request)
    if counted > ctx.settings.max_input_tokens:
        raise _End("refused", "input_over_limit")
    ceiling = ctx.generator.ceiling_micro(counted, ctx.settings.decoding)
    call_id = f"{cell}/call{n}"
    body = json.dumps(request_body(request), ensure_ascii=False, sort_keys=True)
    _local(ctx, call_id, "request", body)
    session.reserve(
        call_id,
        cell,
        reserved_micro=ceiling,
        request_sha256=hashlib.sha256(body.encode("utf-8")).hexdigest(),
        question_sha256=question.question_sha256,
        run_id=ctx.run_id,
    )
    entry = {"call_id": call_id, "reserved_micro_usd": ceiling}
    record["calls"].append(entry)
    record["booking_ids"].append(call_id)
    if ctx.clock() >= deadline:
        session.release(call_id)
        entry["basis"] = "released"
        raise _End("deadline", "before_send")
    sent = ctx.clock()
    try:
        response = ctx.generator.generate(
            request, timeout_s=min(ctx.settings.request_timeout_s, left)
        )
    except Exception as exc:
        entry.update(
            cost_micro_usd=session.settle(
                call_id, cost_micro=None, basis="reservation", usage=None
            ),
            basis="reservation",
            latency_s=round(ctx.clock() - sent, 3),
        )
        if ctx.clock() >= deadline:
            raise _End("deadline", "during_call") from exc
        raise _End("provider_error", _failure(exc)) from exc
    latency = round(ctx.clock() - sent, 3)
    _local(ctx, call_id, "response", json.dumps(asdict(response), ensure_ascii=False))
    usage = response.usage if _usage(response.usage) else None
    priced = (
        ctx.generator.cost_micro(usage)
        if usage is not None and response.model == ctx.generator.model
        else None
    )
    basis = "usage" if priced is not None else "reservation"
    cost = session.settle(
        call_id, cost_micro=priced, basis=basis, usage=dict(usage) if usage else None
    )
    entry.update(
        cost_micro_usd=cost,
        basis=basis,
        latency_s=latency,
        input_tokens=usage["input_tokens"] if usage else None,
        output_tokens=usage["output_tokens"] if usage else None,
        stop_reason=response.stop_reason,
    )
    if cost > ceiling:
        raise _End("spending_stop", "over_reservation")
    if response.model != ctx.generator.model:
        raise _End("provider_error", "model_mismatch")
    if ctx.clock() > deadline:
        raise _End("deadline", "after_call")  # a late response is settled, never used
    return response


def _accept(
    ctx: _Run, response: GenResponse, supplied: Sequence[str], cell: str, record: dict
) -> None:
    """Accept an answer that matches the schema and cites only passages it was given."""

    if response.kind != "answer":
        raise _End("protocol_error", "tool_call_without_tool")
    answer, problems, outside = generation.validate(response.text or "", list(supplied))
    if answer is None or problems:
        raise _End("invalid_answer", "schema")
    if outside:
        raise _End("invalid_answer", "citation_outside_context")
    text = json.dumps(answer, ensure_ascii=False, sort_keys=True)
    record.update(
        outcome="answer",
        status=answer["status"],
        cited_passage_keys=sorted(
            {c for claim in answer["claims"] for c in claim["citations"]}
        ),
        answer_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
    )
    _append(
        ctx.out / "answers.jsonl",
        {
            "run_id": ctx.run_id,
            "cell": cell,
            "question_id": record["question_id"],
            "variant": record["variant"],
            "repetition": record["repetition"],
            "answer": answer,
        },
    )


def _first_content(ctx: _Run, question: zq.Question, supplied: Sequence[str]) -> str:
    """The Phase 2 request's user content (ADR-025) for these passages."""

    item = {
        "question": question.question,
        "editions": list(question.editions),
        "passages": [ctx.snapshot.passages[p] for p in supplied],
    }
    return generation.request(item, generation.Config())["messages"][0]["content"]


def _records(ctx: _Run, passage_ids: Sequence[str], record: dict) -> str:
    """C's extractor records for these passages, as escaped data; failures counted, not retried."""

    info = record["extractor"]
    parts = []
    for pid in passage_ids:
        passage = ctx.snapshot.passages[pid]
        info["passages"] += 1
        try:
            raw = ctx.extractor.extract(passage["text"], passage["edition"])
        except Exception:  # noqa: BLE001 - an extractor failure is a counted error, never fatal
            info["errors"].append({"passage_id": pid, "reason": "extractor_failed"})
            continue
        data, reason = validate_records(raw, passage["text"])
        if data is None:
            info["errors"].append({"passage_id": pid, "reason": reason})
            continue
        info["valid"] += 1
        info["records"] += len(data["aenderungen"])
        parts.append(
            f'<records passage="{html.escape(pid, quote=True)}">'
            f"{html.escape(json.dumps(data, ensure_ascii=False), quote=False)}</records>"
        )
    if not parts:
        return ""
    return "\n<extraktor_daten>\n" + "\n".join(parts) + "\n</extraktor_daten>"


def _catalogue(records: list[dict]) -> dict:
    """The error catalogue: outcomes per variant, extractor errors, every cell without answer."""

    outcomes: dict[str, dict[str, int]] = {}
    extractor: dict[str, int] = {}
    for r in records:
        by = outcomes.setdefault(r["variant"], {})
        by[r["outcome"]] = by.get(r["outcome"], 0) + 1
        if r["extractor"] and r["extractor"]["errors"]:
            extractor[r["variant"]] = extractor.get(r["variant"], 0) + len(
                r["extractor"]["errors"]
            )
    return {
        "outcomes": outcomes,
        "extractor_errors": extractor,
        "non_answers": [
            {
                "question_id": r["question_id"],
                "variant": r["variant"],
                "repetition": r["repetition"],
                "outcome": r["outcome"],
                "detail": r["detail"],
            }
            for r in records
            if r["outcome"] != "answer"
        ],
    }


def _local(ctx: _Run, call_id: str, kind: str, body: str) -> None:
    path = ctx.out / "calls" / f"{call_id.replace('/', '__')}.{kind}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def _append(path: Path, item: dict) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")


def _usage(usage) -> bool:
    return isinstance(usage, Mapping) and all(
        isinstance(usage.get(k), int)
        and not isinstance(usage.get(k), bool)
        and usage[k] >= 0
        for k in ("input_tokens", "output_tokens")
    )


def _kinds(value) -> bool:
    """Z3's ``art``: a list of distinct kinds of change, empty when the extractor read none."""
    return (
        isinstance(value, list)
        and all(isinstance(kind, str) and kind in ARTS for kind in value)
        and len(set(value)) == len(value)
    )


def _number(value) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return value >= 0
    return isinstance(value, str) and NUMBER.fullmatch(value) is not None


def _span(value, text: str) -> bool:
    return (
        isinstance(value, list)
        and len(value) == 2
        and all(isinstance(v, int) and not isinstance(v, bool) for v in value)
        and 0 <= value[0] < value[1] <= len(text)
    )


def _failure(exc: Exception) -> str:
    if isinstance(exc, TimeoutError):
        return "timeout"
    if isinstance(exc, ConnectionError):
        return "connection_error"
    return "provider_exception"


def _sha256(value) -> str:
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
