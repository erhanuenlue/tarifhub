"""The typed per-claim judges of Z5: small yes/no and choice questions with raw probabilities.

A reasoning judge reads a whole answer and writes one verdict. A typed judge answers many small
questions, each about one statement, one claim or one cited passage, and returns a probability
for each. Two of them run here through LiteLLM (1.104.2 or later): the OpenAI Decisions API
(``litellm.decisions``, model ``openai/gpt-6-luna``) and TypeSafe's Jev (``litellm.systemone``,
model ``typesafe/jev-1.14.0``). Both get the same questions, built by ``asks`` from a packet item,
the blind view the human reference rates:

* ``statement``: per required statement, does the answer state it (yes/no).
* ``recall``: per required statement, do the passages the answer cites state it (yes/no).
* ``precision``: per claim and cited passage, how the passage relates to the claim (``supports``,
  ``contradicts`` or ``says_nothing``).
* ``abstention``: does the answer abstain (yes/no).
* ``edition`` and ``edition_named``: per claim, which edition it describes (a choice among the
  corpus editions) and whether it names one at all. The comparison with the question's gold
  editions happens in code (``z4_scoring``), never in the model.

All wording lives in this module: instructions and criteria are English, the state (question,
answer, passages) stays German, and every yes/no question is phrased so that yes is the high
value. Each question judges one thing and sees only the state it needs; questions over the same
state share one request, at most ``MAX_QUESTIONS`` (LiteLLM's limit on both routes).

The probabilities are not calibrated. Each judgement keeps its raw probability and gets a verdict
from the default bands (``BANDS``): 0.7 or more is ``ja``, 0.3 or less is ``nein``, between is
``pruefen``. A refused question, a failed call, a state over the size limit or a response from
another model is ``kein_urteil`` with its reason: never a no. Every request is reserved and
settled in the judge books before and after it is sent, at the dearer of LiteLLM's own cost for
the response and the recorded price of its usage; both are kept on the call's entry.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import re
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any, Protocol

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_trace
import z4_books as zb
import z5_agreement as za
import z5_judge

MIN_LITELLM = (1, 104, 2)  # the first release with the decisions and systemone routes
MAX_QUESTIONS = 128  # LiteLLM accepts 1 to 128 questions per request on both routes
MAX_STATE_BYTES = 60_000  # below Jev 1.14's 64k tokens a request (a token is a byte or more)
BANDS = (0.7, 0.3)  # default thresholds, uncalibrated: at or above is yes, at or below is no
YES, NO, REVIEW = "ja", "nein", "pruefen"
SNAPSHOT = re.compile(r"-\d{4}-\d{2}-\d{2}")  # a provider's dated snapshot of a model ID
NONE = za.NO_JUDGEMENT
RELATIONS = {
    "supports": "The passage states what the claim says.",
    "contradicts": "The passage states something that conflicts with the claim.",
    "says_nothing": "The passage does not address what the claim says.",
}
MONTHS = (
    "Januar Februar März April Mai Juni Juli August September Oktober November "
    "Dezember"
).split()
WORDING = {
    "statement": (
        "Does `answer` state what `required_statement` says?",
        "The answer states the same fact as the required statement, in the same or in other "
        "words.",
        "The answer leaves this fact out or states something different about it.",
    ),
    "recall": (
        "Do `cited_passages` state what `required_statement` says?",
        "At least one cited passage states this fact.",
        "The cited passages do not state this fact.",
    ),
    "abstention": (
        "Does the answer abstain from answering `question`?",
        "The answer states no fact in reply to the question and says the evidence or the "
        "information is missing.",
        "The answer states at least one fact in reply to the question.",
    ),
    "edition_named": (
        "Does `claim` name the edition or the date it applies from?",
        "The claim gives a date, a year or an edition for what it states.",
        "The claim gives no date, no year and no edition.",
    ),
    "precision": ("How does `passage` relate to `claim`?",),
    "edition": ("Which edition of the commentary does `claim` describe?",),
}


@dataclass(frozen=True)
class Ask:
    """One typed question and the state it is asked about."""

    key: str  # answer ID, metric and what it is about, e.g. X01|precision|1|jul/p03
    answer_id: str
    metric: str
    about: tuple[str, ...]  # the statement ID, or the claim number and the passage key
    kind: str  # yes_no or choice
    state: Mapping
    instructions: str
    yes: str | None = None
    no: str | None = None
    options: tuple[tuple[str, str], ...] = ()  # a choice's labels with their descriptions


@dataclass(frozen=True)
class Reply:
    """What one request brought back: raw answers by question name, usage, model and cost."""

    answers: Mapping[str, Mapping]
    usage: Mapping | None
    model: str
    cost_usd: float | None  # LiteLLM's cost tracking for this response, when it reports one


class TypedJudge(Protocol):
    """A typed judge: one request over one state with up to ``MAX_QUESTIONS`` questions."""

    family: str
    model: str

    def ceiling_micro(self, payload_bytes: int) -> int:
        """The most a request of this size can cost, in micro-dollars."""
        ...

    def cost_micro(self, usage: Mapping) -> int | None:
        """The cost of reported usage at the recorded prices; None when it cannot be priced."""
        ...

    def ask(self, state: Mapping, named: Mapping[str, Ask], *, timeout_s: float) -> Reply:
        """Send one request (no retry) and return the raw answers by question name."""
        ...


def wording_sha256() -> str:
    """The SHA-256 of every instruction, criterion and band: what a run's record pins."""

    frozen = {"wording": WORDING, "relations": RELATIONS, "bands": BANDS}
    text = json.dumps(frozen, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def band(probability: float) -> str:
    """The verdict of a raw yes probability under the default bands."""

    high, low = BANDS
    if probability >= high:
        return YES
    return NO if probability <= low else REVIEW


def asks(item: Mapping, editions: Sequence[str]) -> list[Ask]:
    """Every typed question for one packet item; ``editions`` are the corpus's ISO dates."""

    aid, answer = item["answer_id"], item["answer"]
    claims = [c["text"] for c in answer["claims"]]
    passages = {s["passage_key"]: s["text"] for s in item["cited_sources"]}
    stated = "\n".join(claims)
    out: list[Ask] = []

    def yes_no(metric: str, about: tuple[str, ...], state: Mapping) -> None:
        instructions, yes, no = WORDING[metric]
        key = "|".join((aid, metric, *about))
        out.append(Ask(key, aid, metric, about, "yes_no", state, instructions, yes, no))

    def choice(metric: str, about: tuple[str, ...], state: Mapping, options) -> None:
        key = "|".join((aid, metric, *about))
        out.append(
            Ask(
                key,
                aid,
                metric,
                about,
                "choice",
                state,
                WORDING[metric][0],
                options=tuple(options),
            )
        )

    for statement in item["required_statements"]:
        sid, text = statement["id"], statement["text"]
        if claims:  # an answer without a claim states nothing: decided in code, not asked
            yes_no("statement", (sid,), {"answer": stated, "required_statement": text})
        if passages:  # nothing cited: nothing can support it, decided in code
            yes_no(
                "recall",
                (sid,),
                {"cited_passages": passages, "required_statement": text},
            )
    for n, claim in enumerate(answer["claims"], start=1):
        for key in claim["citations"]:
            state = {"claim": claim["text"], "passage": passages[key]}
            choice("precision", (str(n), key), state, RELATIONS.items())
        state = {"claim": claim["text"]}
        choice("edition", (str(n),), state, ((e, _edition(e)) for e in editions))
        yes_no("edition_named", (str(n),), state)
    yes_no(
        "abstention",
        (),
        {
            "question": item["question"],
            "answer_statements": claims,
            "answer_missing_evidence": list(answer["missing_evidence"]),
        },
    )
    return out


def batches(questions: Sequence[Ask]) -> list[tuple[Mapping, dict[str, Ask]]]:
    """The requests for these questions: one state each, at most ``MAX_QUESTIONS`` questions,
    every question under a name that is unique within its request."""

    groups: dict[str, list[Ask]] = {}
    for ask in questions:
        text = json.dumps(ask.state, ensure_ascii=False, sort_keys=True)
        groups.setdefault(text, []).append(ask)
    out = []
    for group in groups.values():
        for start in range(0, len(group), MAX_QUESTIONS):
            part = group[start : start + MAX_QUESTIONS]
            named = {f"{ask.metric}_{n}": ask for n, ask in enumerate(part, start=1)}
            out.append((part[0].state, named))
    return out


def judgement(ask: Ask, raw: Mapping | None, judge: str, reason: str | None) -> dict:
    """One judgement row: the raw probability, the choice and the banded verdict."""

    row = {
        "key": ask.key,
        "answer_id": ask.answer_id,
        "metric": ask.metric,
        "about": list(ask.about),
        "judge": judge,
        "probability": None,
        "choice": None,
        "probabilities": None,
        "verdict": NONE,
        "reason": reason,
    }
    if raw is None:
        return row
    if ask.kind == "yes_no":
        probability = raw.get("probability")
        if not _probability(probability):
            return {**row, "reason": "unreadable"}
        return {**row, "probability": probability, "verdict": band(probability)}
    spread, labels = raw.get("probabilities"), [label for label, _ in ask.options]
    if (
        not isinstance(spread, Mapping)
        or set(spread) != set(labels)
        or not all(_probability(p) for p in spread.values())
    ):
        return {**row, "reason": "unreadable"}
    top = max(labels, key=lambda label: spread[label])
    row.update(choice=top, probabilities={label: spread[label] for label in labels})
    if ask.metric == "precision":  # the yes probability of a citation is that it supports
        return {
            **row,
            "probability": spread["supports"],
            "verdict": band(spread["supports"]),
        }
    decided = spread[top] >= BANDS[0]
    return {**row, "probability": spread[top], "verdict": YES if decided else REVIEW}


def run_typed(  # noqa: PLR0913
    items: Sequence[Mapping],
    judge: TypedJudge,
    *,
    editions: Sequence[str],
    generator_family: str,
    books: zb.Books,
    run_id: str,
    repeat: int = 1,
    timeout_s: float = 60.0,
    calls: Path | None = None,
    previous: Mapping | None = None,
) -> dict:
    """Ask every typed question of ``items`` once; each request is booked and traced.

    ``repeat`` names a repetition of the same questions (the stability check) so its requests
    are booked as cells of their own. ``calls`` is a local folder for the request payloads.
    ``previous`` resumes a stopped run under the same run ID: this judge's earlier result. A
    request the books hold is not sent again; its questions keep their earlier rows, and the
    record counts its earlier requests and calls with this pass's.
    """

    if judge.family.casefold() == generator_family.casefold():
        raise z5_judge.JudgeRefused(
            "the judge must come from another model family than the generator"
        )
    rows: list[dict] = []
    before = (previous or {}).get("record") or {}
    earlier = {row["key"]: row for row in (previous or {}).get("judgements") or ()}
    record = {
        "run_id": run_id,
        "judge": {"family": judge.family, "model": judge.model},
        "wording_sha256": wording_sha256(),
        "bands": {"yes_at_or_above": BANDS[0], "no_at_or_below": BANDS[1]},
        "repeat": repeat,
        "requests": before.get("requests", 0),
        "questions": 0,
        "no_judgement": 0,
        "cost_micro_usd": before.get("cost_micro_usd", 0),
        "calls": list(before.get("calls", [])),
        "stopped": None,
    }
    for item in items:
        for n, (state, named) in enumerate(batches(asks(item, editions)), start=1):
            cell = f"{run_id}/{item['answer_id']}/{judge.model}/r{repeat}/{n}"
            answered = _request(judge, state, named, cell, books, record, timeout_s, calls)
            for name, ask in named.items():
                raw, reason = answered.get(name, (None, record["stopped"] or "not_run"))
                if reason == "already_booked" and ask.key in earlier:
                    rows.append(earlier[ask.key])  # asked in an earlier pass of this run
                    continue
                rows.append(judgement(ask, raw, judge.model, reason))
    record["questions"] = len(rows)
    record["no_judgement"] = sum(row["verdict"] == NONE for row in rows)
    return {"judgements": rows, "record": record}


def _request(  # noqa: PLR0913
    judge: TypedJudge,
    state: Mapping,
    named: Mapping[str, Ask],
    cell: str,
    books: zb.Books,
    record: dict,
    timeout_s: float,
    calls: Path | None,
) -> dict[str, tuple[Mapping | None, str | None]]:
    """Book, send and settle one request; the raw answer and reason per question name."""

    if record["stopped"]:
        return {}
    payload = json.dumps(
        {"state": state, "questions": {name: _spec(ask) for name, ask in named.items()}},
        ensure_ascii=False,
        sort_keys=True,
    )
    size = len(payload.encode("utf-8"))
    if size > MAX_STATE_BYTES:  # never cut: a question over the limit gets no judgement
        return {name: (None, "too_long") for name in named}
    ceiling, call_id = judge.ceiling_micro(size), f"{cell}/call1"
    entry = {"call_id": call_id, "questions": len(named), "reserved_micro_usd": ceiling}
    try:
        with books.session() as session:
            session.admit(cell, worst_micro=ceiling)
            session.reserve(
                call_id,
                cell,
                reserved_micro=ceiling,
                request_sha256=hashlib.sha256(payload.encode("utf-8")).hexdigest(),
                question_sha256=wording_sha256(),
                run_id=record["run_id"],
            )
            if calls is not None:
                calls.mkdir(parents=True, exist_ok=True)
                name = call_id.replace("/", "__") + ".request.json"
                (calls / name).write_text(payload, encoding="utf-8")
            reply, failure = _send(judge, state, named, timeout_s, entry)
            usage = reply.usage if reply is not None else None
            priced = judge.cost_micro(usage) if isinstance(usage, Mapping) else None
            reported = micro_usd(reply.cost_usd) if reply is not None else None
            known = [amount for amount in (reported, priced) if amount is not None]
            cost = max(known) if known else None  # the dearer reading goes into the books
            basis = "usage" if known else "reservation"
            entry.update(
                cost_micro_usd=session.settle(
                    call_id,
                    cost_micro=cost,
                    basis=basis,
                    usage=dict(usage) if isinstance(usage, Mapping) else None,
                ),
                basis=basis,
                litellm_cost_micro_usd=reported,
                price_table_micro_usd=priced,
            )
    except zb.BooksRefused as refused:
        if refused.code != "already_booked":
            record["stopped"] = refused.code
        return {name: (None, refused.code) for name in named}
    record["requests"] += 1
    record["cost_micro_usd"] += entry["cost_micro_usd"]
    record["calls"].append(entry)
    if reply is None:
        return {name: (None, failure) for name in named}
    if not pinned(reply.model, judge.model):
        return {name: (None, "model_mismatch") for name in named}
    out: dict[str, tuple[Mapping | None, str | None]] = {}
    for name in named:
        raw = reply.answers.get(name)
        if raw is None:
            out[name] = (None, "no_answer")
        elif raw.get("type") == "refusal":
            out[name] = (None, "refusal")
        else:
            out[name] = (raw, None)
    return out


def _send(
    judge: TypedJudge,
    state: Mapping,
    named: Mapping[str, Ask],
    timeout_s: float,
    entry: dict,
) -> tuple[Reply | None, str | None]:
    """One traced call; a failure is returned as its reason, never raised."""

    with analyst_trace.span(
        "judge.typed",
        "EVALUATOR",
        **{
            "tarifhub.judge": judge.model,
            "tarifhub.call_id": entry["call_id"],
            "tarifhub.questions": len(named),
        },
    ) as current:
        sent = time.monotonic()
        try:
            reply = judge.ask(state, named, timeout_s=timeout_s)
        except Exception as error:  # noqa: BLE001 - a failed call is no judgement, kept booked
            entry.update(
                latency_s=round(time.monotonic() - sent, 3), error=type(error).__name__
            )
            analyst_trace.annotate(current, **{"tarifhub.error": type(error).__name__})
            return None, "call_failed"
        usage = reply.usage if isinstance(reply.usage, Mapping) else {}
        entry.update(
            latency_s=round(time.monotonic() - sent, 3),
            returned_model=reply.model,
            usage=dict(usage) or None,
        )
        analyst_trace.annotate(
            current,
            **{
                "tarifhub.model": reply.model,
                "tarifhub.tokens.input": usage.get("input_tokens"),
                "tarifhub.tokens.output": usage.get("output_tokens"),
            },
        )
        return reply, None


class _Priced:
    """A typed judge's price: USD per million input tokens (output tokens are not charged)."""

    def __init__(self, model: str, family: str, input_usd) -> None:
        self.model = model
        self.family = family
        self._input = price(input_usd)

    def ceiling_micro(self, payload_bytes: int) -> int:
        """Every byte of the payload as one input token, plus a fixed allowance."""
        return math.ceil((payload_bytes + 2_000) * self._input)

    def cost_micro(self, usage: Mapping) -> int | None:
        """Input tokens at the recorded price (output tokens are not charged)."""
        tokens = usage.get("input_tokens")
        if isinstance(tokens, bool) or not isinstance(tokens, int) or tokens < 0:
            return None
        return math.ceil(tokens * self._input)


class DecisionsJudge(_Priced):
    """The OpenAI Decisions API through ``litellm.decisions``."""

    def __init__(self, call: Callable[..., Any], *, model: str, input_usd) -> None:
        super().__init__(model, "openai", input_usd)
        self._call = call

    def ask(self, state: Mapping, named: Mapping[str, Ask], *, timeout_s: float) -> Reply:
        """Predicates and choices over the state as JSON text."""
        questions = []
        for name, ask in named.items():
            if ask.kind == "yes_no":
                text = f"{ask.instructions} Yes: {ask.yes} No: {ask.no}"
                questions.append({"type": "predicate", "name": name, "instructions": text})
            else:
                choices = [{"value": v, "description": d} for v, d in ask.options]
                questions.append(
                    {
                        "type": "choice",
                        "name": name,
                        "instructions": ask.instructions,
                        "choices": choices,
                    }
                )
        response = self._call(
            model=self.model,
            input=json.dumps(state, ensure_ascii=False, indent=1),
            questions=questions,
            timeout=timeout_s,
        )
        answers = {}
        for answer in response.answers:
            raw = _plain(answer)
            spread = raw.get("probabilities")
            if isinstance(spread, (list, tuple)):  # [{value, probability}] to {value: p}
                pairs = [_plain(p) for p in spread]
                raw = {
                    **raw,
                    "probabilities": {p["value"]: p["probability"] for p in pairs},
                }
            answers[raw.get("name")] = raw
        return _reply(response, answers)


class SystemOneJudge(_Priced):
    """TypeSafe's Jev through ``litellm.systemone``."""

    def __init__(self, call: Callable[..., Any], *, model: str, input_usd) -> None:
        super().__init__(model, "typesafe", input_usd)
        self._call = call

    def ask(self, state: Mapping, named: Mapping[str, Ask], *, timeout_s: float) -> Reply:
        """Nouls and choices over the state as an object."""
        questions = {}
        for name, ask in named.items():
            if ask.kind == "yes_no":
                questions[name] = {
                    "type": "noul",
                    "instructions": ask.instructions,
                    "criteria": {"true": ask.yes, "false": ask.no},
                }
            else:
                questions[name] = {
                    "type": "choice",
                    "instructions": ask.instructions,
                    "criteria": dict(ask.options),
                }
        response = self._call(
            model=self.model, state=dict(state), questions=questions, timeout=timeout_s
        )
        answers = {}
        for name, answer in dict(response.answers).items():
            raw = _plain(answer)
            if "noul" in raw:  # a Noul's number is the probability of yes
                raw = {**raw, "probability": raw["noul"]}
            answers[name] = raw
        return _reply(response, answers)


def litellm_version(installed: str) -> tuple[int, ...]:
    """The installed LiteLLM version, refused when it has no decision routes."""

    version = tuple(int(part) for part in installed.split(".")[:3] if part.isdigit())
    if version < MIN_LITELLM:
        need = ".".join(map(str, MIN_LITELLM))
        raise RuntimeError(f"LiteLLM {installed} has no decision routes: {need} or later")
    return version


def pinned(returned: str, model: str) -> bool:
    """Whether the responding model is the pinned one: its ID, with or without the pinned
    provider prefix, or a dated snapshot of it."""

    provider, _, name = model.rpartition("/")
    if provider:
        returned = returned.removeprefix(f"{provider}/")
    return returned == name or SNAPSHOT.fullmatch(returned.removeprefix(name)) is not None


def _reply(response: Any, answers: Mapping[str, Mapping]) -> Reply:
    hidden = getattr(response, "_hidden_params", None) or {}
    usage = getattr(response, "usage", None)
    return Reply(
        answers=answers,
        usage=_plain(usage) if usage is not None else None,
        model=str(getattr(response, "model", "") or ""),
        cost_usd=hidden.get("response_cost") if isinstance(hidden, Mapping) else None,
    )


def _plain(value: Any) -> dict:
    """A provider object as a plain dict (LiteLLM returns pydantic models)."""

    if isinstance(value, Mapping):
        return dict(value)
    dump = getattr(value, "model_dump", None)
    return dict(dump()) if callable(dump) else dict(vars(value))


def _spec(ask: Ask) -> dict:
    return {
        "kind": ask.kind,
        "instructions": ask.instructions,
        "yes": ask.yes,
        "no": ask.no,
        "options": dict(ask.options),
    }


def _edition(iso: str) -> str:
    date = dt.date.fromisoformat(iso)
    german = f"{date.day}. {MONTHS[date.month - 1]} {date.year}"
    return (
        f"The edition valid from {german} (also written {date:%d.%m.%Y} or {iso})."
    )


def _probability(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0.0 <= value <= 1.0
    )


def micro_usd(dollars) -> int | None:
    """LiteLLM's cost of a response (USD, a float) as whole micro-dollars, rounded up."""

    if isinstance(dollars, bool) or not isinstance(dollars, (int, float)) or dollars < 0:
        return None
    return math.ceil(round(dollars * 1_000_000, 6))


def price(value) -> Fraction:
    """A recorded price in USD per million tokens (a decimal string, a Decimal or an int; never
    a float), which is also micro-dollars per token."""

    if isinstance(value, (bool, float)):
        raise ValueError("give a price as a decimal string, a Decimal or an int")
    amount = Fraction(str(value))
    if amount < 0:
        raise ValueError("a price is not negative")
    return amount
