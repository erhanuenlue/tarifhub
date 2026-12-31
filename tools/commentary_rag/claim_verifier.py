"""The source check of an answer (#176): each statement judged against the verbatim passages.

After ``product_evidence.verify`` (the code checks: numbers, tax-point steps, dates, codes, uncited
claims), every statement the code checks did not withhold is put to judges of other model families
than the generator. Nothing is rewritten: a statement is confirmed, withheld or listed as not
confirmed, and only a confirmed one is shown as established.

What a judge is asked (the wording lives in ``WORDING``, its hash in every result):

* A claim, against the passages it cites taken together (a claim without a citation: against
  every supplied passage): does the text ``support`` it, ``contradict`` it, or ``say nothing``
  about it?
* A missing-evidence entry, against each supplied passage on its own: does this passage state what
  the entry calls missing? A passage that states it contradicts the entry; when no passage does,
  the entry holds.

Statements are split in code (``claims[]`` and ``missing_evidence[]`` of the answer schema); one
statement is one question. A judge answers with probabilities; ``verdict`` turns them into one
relation per judge with the judge's threshold, and ``decide`` applies the policy over the judges:

* withheld when a judge says ``contradicts`` (kind ``source_contradicts`` for a claim,
  ``gap_stated_by_source`` for a missing-evidence entry), with the passage and the probability;
* confirmed when every configured judge says ``supports`` (the strict policy) or, in the lenient
  alternative reported beside it, when at least one does and none contradicts;
* otherwise not confirmed, with the reason: the judges disagree, they find nothing, or a call
  failed. A failed, late or unreadable answer is never a confirmation.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Protocol

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent / "z4"))

import generation
import product_evidence
import z5_typed as zt  # the Z4 transport classes, imported as they are (their wording is not used)

CONFIG = Path(__file__).with_name("claim_verifier.json")
CONFIG_FORMAT = "tarifhub-claim-verifier/1"
# How a judge gets a passage, recorded with every check beside the wording's hash: the string the
# answering model reads (generation._passage: edition, document, page, section, title, table
# header, text). Until 2026-12-15 the judges got the bare text, and no version was recorded.
PASSAGE_FORMAT = "generation._passage/1"
SWITCH = "TARIFHUB_ANALYST_VERIFIER"  # auto (default), off, or a comma list of judge names
RELATIONS = ("supports", "contradicts", "says_nothing")
POLICIES = ("strict", "lenient")
GRACE = 0.25  # seconds a judge may take beyond its own timeout to hand its readings back
# a judge's verdict that is no verdict, by why: shown with the statement, never a confirmation
NO_VERDICT = {
    "call_failed": "Aufruf fehlgeschlagen",
    "timeout": "Zeitlimit überschritten",
    "no_answer": "keine Antwort",
    "unreadable": "Antwort unlesbar",
    "refusal": "verweigert",
    "model_mismatch": "anderes Modell",
    "no_key": "kein Schlüssel gesetzt",
    "no_passage": "keine Passage zum Prüfen",
}
SAID = {"supports": "bestätigt", "contradicts": "widerspricht", "says_nothing": "nicht belegt"}
MAX_QUESTIONS = zt.MAX_QUESTIONS  # questions of one request, as Z4 sends them

# Every word a judge reads, in one place: English, positive, one judgement per question. The
# statement and the passages stay German and verbatim. ``wording_sha256`` pins all of it.
WORDING = {
    "claim": {
        "instructions": "How do the passages in `passages` relate to this statement from an answer "
        "about a change in the Swiss Analysenliste? Statement: {statement}",
        "options": {
            "supports": "Taken together, the passages state what the statement says.",
            "contradicts": "A passage states something that conflicts with the statement.",
            "says_nothing": "The passages are about other matters, or they state only part of "
            "what the statement says.",
        },
    },
    "missing": {
        "instructions": "An answer about a change in the Swiss Analysenliste lists this entry as "
        "something its passages leave out. Entry: {statement} Does the passage in `passages` "
        "state what the entry names as left out?",
        "yes": "The passage states the fact, link, reason or explanation that the entry names as "
        "left out, in its own words.",
        "no": "The passage is about other matters than what the entry names as left out.",
    },
    "scope": "Judge what the statement says about changes, links between positions and reasons; "
    "exact figures and dates are checked by other means.",
    "chat": (
        "You check statements from an answer about changes in the Swiss Analysenliste against "
        "the verbatim commentary passages the answer was given. Judge each statement in "
        "`statements` against the passages its `judge_against` lists, taken from `passages`.\n"
        "- A statement of kind `claim`: `supports` when the passages, taken together, state what "
        "the claim says; `contradicts` when a passage states something that conflicts with it; "
        "`says_nothing` when the passages are about other matters or state only part of it.\n"
        "- A statement of kind `missing_evidence` says the passages leave something out: "
        "`contradicts` when a passage states, in its own words, the fact, link, reason or "
        "explanation the entry names as left out; `supports` when the passages are about other "
        "matters than that; `says_nothing` when you cannot tell.\n"
        "Judge what each statement says about changes, links between positions and reasons; "
        "exact figures and dates are checked by other means. Give in `passage_id` the passage "
        "your verdict rests on most, or an empty string, and in `probability` your probability, "
        "from 0 to 1, that your verdict is correct. Give one verdict for every statement, by its "
        "`id`."
    ),
}
CHAT_SCHEMA = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "relation": {"type": "string", "enum": list(RELATIONS)},
                    "passage_id": {"type": "string"},
                    "probability": {"type": "number"},
                },
                "required": ["id", "relation", "passage_id", "probability"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["verdicts"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Item:
    """One statement of the answer and the groups of passages it is judged against: a claim one
    group (its citations, or every supplied passage), a missing-evidence entry one per passage."""

    where: str  # claims or missing_evidence
    index: int
    text: str
    groups: tuple[tuple[str, ...], ...]

    @property
    def key(self) -> str:
        """The statement's place in the answer, e.g. ``missing_evidence:2``."""
        return f"{self.where}:{self.index}"


@dataclass(frozen=True)
class Reading:
    """A judge's answer on one item and one group of passages: the probability of each relation,
    or None with the reason there is none."""

    passages: tuple[str, ...]
    spread: Mapping[str, float] | None
    reason: str | None


@dataclass
class JudgeRun:
    """What one judge brought back for one answer."""

    judge: str
    model: str
    readings: dict[str, list[Reading]]  # by item key
    latency_s: float = 0.0
    cost_usd: float = 0.0
    calls: int = 0
    failed: int = 0
    usage: dict = field(default_factory=dict)
    error: str | None = None


class Judge(Protocol):
    """A judge of statements against passages."""

    name: str
    model: str
    threshold: float  # a relation counts at or above this probability
    timeout_s: float

    def judge(self, items: Sequence[Item], texts: Mapping[str, str]) -> JudgeRun:
        """Readings for every item; a failure is a reading without a spread, never raised."""
        ...


@dataclass(frozen=True)
class Verdict:
    """One judge on one statement."""

    relation: str | None  # one of RELATIONS, or None: no verdict
    probability: float | None
    passages: tuple[str, ...]
    reason: str | None


def wording_sha256() -> str:
    """The SHA-256 of every instruction, criterion and the chat schema: what a result names."""
    text = json.dumps(
        {"wording": WORDING, "schema": CHAT_SCHEMA}, ensure_ascii=False, sort_keys=True
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load(path: Path = CONFIG) -> dict:
    """The recorded judges, their prices, thresholds and timeouts, and the default set."""
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    if config.get("format") != CONFIG_FORMAT or config.get("currency") != "USD":
        raise ValueError(f"{Path(path).name} is not a claim verifier file in USD")
    return config


def configured(
    env: Mapping[str, str], config: Mapping | None = None, *, client: httpx.Client | None = None
) -> tuple[list, str | None]:
    """The judges the switch and the keys in ``env`` select, and why there are none; they ask over
    ``client``, else over the process's shared one."""
    config = config or load()
    mode = (env.get(SWITCH) or "auto").strip()
    if mode == "off":
        return [], f"{SWITCH}=off"
    by_name = {j["name"]: j for j in config["judges"]}
    if mode == "auto":
        names = [n for n in config["default"] if env.get(by_name[n]["key"])]
        if not names:
            return [], "no judge key set"
    else:  # a list names its judges; one without its key runs and confirms nothing, none: off
        names = [n.strip() for n in mode.split(",") if n.strip()]
        unknown = [n for n in names if n not in by_name]
        if unknown or not names:
            raise ValueError(f"{SWITCH}: unknown judge {', '.join(unknown) or '(none named)'}")
        if not any(env.get(by_name[n]["key"]) for n in names):
            return [], "no judge key set"
    client = client or shared_client()
    return [build(by_name[n], env.get(by_name[n]["key"]) or None, client) for n in names], None


_CLIENT: httpx.Client | None = None
_CLIENT_LOCK = threading.Lock()


def shared_client() -> httpx.Client:
    """One HTTP client for the process: its connections are kept between answers."""
    global _CLIENT
    with _CLIENT_LOCK:
        if _CLIENT is None:
            _CLIENT = httpx.Client()
        return _CLIENT


def build(entry: Mapping, key: str | None, client: httpx.Client) -> Judge:
    """The judge ``entry`` of the configuration describes, over ``client`` with ``key``."""
    if entry["route"] == "chat":
        return ChatJudge(entry, key, client)
    return TypedJudge(entry, key, client)


def items(
    answer: Mapping, supplied: Sequence[str], skip: frozenset[tuple[str, int]] = frozenset()
) -> list[Item]:
    """The statements of ``answer`` to judge, each with its groups of passages; ``skip`` names
    those the code checks withheld already."""
    out = []
    for n, claim in enumerate(answer.get("claims") or []):
        if ("claims", n) in skip:
            continue
        cited = tuple(dict.fromkeys(claim.get("citations") or ()))
        group = cited or tuple(supplied)
        out.append(Item("claims", n, claim.get("text", ""), (group,) if group else ()))
    for n, text in enumerate(answer.get("missing_evidence") or []):
        if ("missing_evidence", n) not in skip:
            out.append(Item("missing_evidence", n, text, tuple((p,) for p in supplied)))
    return out


def verdict(item: Item, readings: Sequence[Reading] | None, threshold: float) -> Verdict:
    """One judge's relation for ``item``: contradicts when any reading contradicts at or above the
    threshold; supports when a claim's reading supports, or when every reading leaves a missing-
    evidence entry standing; says_nothing otherwise. A typed judge reads each group of passages, a
    chat judge the statement as a whole; a reading without a spread leaves no verdict."""
    if not item.groups:
        return Verdict(None, None, (), "no_passage")
    if not readings:
        return Verdict(None, None, (), "no_answer")
    read = [r for r in readings if r.spread is not None]
    worst = max(read, key=lambda r: r.spread["contradicts"], default=None)
    if worst is not None and worst.spread["contradicts"] >= threshold:
        return Verdict("contradicts", worst.spread["contradicts"], worst.passages, None)
    failed = next((r for r in readings if r.spread is None), None)
    if failed is not None:  # a group without a reading: a contradiction stands, nothing else
        return Verdict(None, None, (), failed.reason)
    if item.where == "claims":
        best = max(readings, key=lambda r: r.spread["supports"])
        held = best.spread["supports"] >= threshold
        probability = best.spread["supports"]
    else:  # an entry holds only when no passage states what it calls missing
        best = min(readings, key=lambda r: r.spread["supports"])
        held = all(r.spread["supports"] >= threshold for r in readings)
        probability = best.spread["supports"]
    if held:
        return Verdict("supports", probability, best.passages, None)
    return Verdict("says_nothing", probability, best.passages, None)


def decide(verdicts: Mapping[str, Verdict], policy: str = "strict") -> tuple[str, str | None]:
    """The outcome over the judges: withheld, confirmed or unconfirmed, and the cause of an
    unconfirmed one (call_failed, judges_disagree, says_nothing)."""
    relations = [v.relation for v in verdicts.values()]
    if "contradicts" in relations:
        return "withheld", None
    supported = relations.count("supports")
    if policy == "lenient" and supported:
        return "confirmed", None
    if relations and supported == len(relations):
        return "confirmed", None
    if None in relations:
        return "unconfirmed", "call_failed"
    return "unconfirmed", "judges_disagree" if supported else "says_nothing"


def run_judges(
    judges: Sequence[Judge], batch: Sequence[Item], texts: Mapping[str, str]
) -> list[JudgeRun]:
    """Every judge on ``batch`` in parallel; a judge that fails or misses its own timeout has no
    readings, and so has one that finished after its own timeout while another judge was awaited.
    The wait never exceeds the longest timeout (plus ``GRACE``)."""

    def timed(judge: Judge) -> tuple[JudgeRun, float]:
        run = judge.judge(batch, texts)
        return run, time.monotonic()

    pool = ThreadPoolExecutor(max_workers=max(1, len(judges)))
    started = time.monotonic()
    futures = [pool.submit(timed, j) for j in judges]
    runs = []
    for judge, future in zip(judges, futures, strict=True):
        deadline = started + judge.timeout_s + GRACE
        try:
            run, finished = future.result(timeout=max(0.0, deadline - time.monotonic()))
            if finished > deadline:  # done while an earlier judge was awaited: still late
                # no reading counts, so every call has failed; what the calls cost is known and stays
                run.readings, run.failed = _failed(judge, batch, "timeout", 0).readings, max(1, run.calls)
            runs.append(run)
        except FutureTimeout:
            future.cancel()
            runs.append(_failed(judge, batch, "timeout", time.monotonic() - started))
        except Exception as error:  # noqa: BLE001 - a failed judge is no verdict, never raised
            run = _failed(judge, batch, "call_failed", time.monotonic() - started)
            run.error = type(error).__name__
            runs.append(run)
    pool.shutdown(wait=False, cancel_futures=True)
    return runs


def _failed(judge: Judge, batch: Sequence[Item], reason: str, elapsed: float) -> JudgeRun:
    readings = {i.key: [Reading(g, None, reason) for g in i.groups] for i in batch}
    return JudgeRun(judge.name, judge.model, readings, latency_s=round(elapsed, 3), failed=1)


# --- the transports ------------------------------------------------------------------------------


def _post(client: httpx.Client, url: str, key: str, body: Mapping, timeout: float) -> dict:
    """One documented call: the key as a bearer token, the JSON body back; no retry."""
    response = client.post(
        url, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=timeout
    )
    response.raise_for_status()
    return response.json()


def _bare(model: str) -> str:
    """The provider's own model ID: ``openai/gpt-6-luna`` is sent as ``gpt-6-luna``."""
    return model.rpartition("/")[2]


def decisions_route(client: httpx.Client, url: str, key: str) -> Callable:
    """``POST /v1/decisions`` in the shape ``zt.DecisionsJudge`` calls LiteLLM's route."""

    def call(*, model: str, input: str, questions: list, timeout: float):
        body = _post(
            client,
            url,
            key,
            {"model": _bare(model), "input": input, "questions": questions},
            timeout,
        )
        return SimpleNamespace(
            answers=body.get("answers") or [],
            usage=body.get("usage"),
            model=body.get("model") or "",
            _hidden_params={},
        )

    return call


def systemone_route(client: httpx.Client, url: str, key: str) -> Callable:
    """``POST /v1/systemone`` in the shape ``zt.SystemOneJudge`` calls LiteLLM's route."""

    def call(*, model: str, state: Mapping, questions: Mapping, timeout: float):
        body = _post(
            client,
            url,
            key,
            {"model": _bare(model), "state": state, "questions": questions},
            timeout,
        )
        return SimpleNamespace(
            answers=body.get("answers") or {},
            usage=body.get("usage"),
            model=body.get("model") or "",
            _hidden_params={},
        )

    return call


class TypedJudge:
    """luna or jev: one request per group of passages, with one question per statement judged
    against that group, all requests in parallel; the Z4 classes build and read each request."""

    ROUTES = {
        "decisions": (zt.DecisionsJudge, decisions_route),
        "systemone": (zt.SystemOneJudge, systemone_route),
    }

    def __init__(self, entry: Mapping, key: str | None, client: httpx.Client) -> None:
        self.name, self.model = entry["name"], entry["model"]
        self.threshold, self.timeout_s = float(entry["threshold"]), float(entry["timeout_s"])
        judge, route = self.ROUTES[entry["route"]]
        self._key = key
        self._transport = judge(
            route(client, entry["url"], key or ""), model=self.model, input_usd=entry["input"]
        )

    def judge(self, items: Sequence[Item], texts: Mapping[str, str]) -> JudgeRun:
        """Every item's readings, one per group of passages."""
        started = time.monotonic()
        if not self._key:
            return _failed(self, items, "no_key", 0.0)
        requests = _requests(items, texts)
        with ThreadPoolExecutor(max_workers=max(1, min(16, len(requests)))) as pool:
            replies = list(pool.map(self._send, requests))
        readings: dict[str, list[Reading]] = {i.key: [] for i in items}
        run = JudgeRun(self.name, self.model, readings)
        for (state, named), (reply, failure) in zip(requests, replies, strict=True):
            run.calls += 1
            group = tuple(state["passages"])
            if reply is None or not zt.pinned(reply.model, self.model):
                run.failed += 1
                reason = failure or "model_mismatch"
                for ask in named.values():
                    readings[ask.key].append(Reading(group, None, reason))
                continue
            cost = self._transport.cost_micro(reply.usage or {})
            run.cost_usd += (cost or 0) / 1_000_000
            for key, value in (reply.usage or {}).items():
                if isinstance(value, int) and not isinstance(value, bool):
                    run.usage[key] = run.usage.get(key, 0) + value
            for name, ask in named.items():
                spread, reason = _spread(ask, reply.answers.get(name))
                readings[ask.key].append(Reading(group, spread, reason))
        run.cost_usd = round(run.cost_usd, 6)
        run.latency_s = round(time.monotonic() - started, 3)
        return run

    def _send(self, request):
        state, named = request
        try:
            return self._transport.ask(state, named, timeout_s=self.timeout_s), None
        except httpx.TimeoutException:
            return None, "timeout"
        except Exception:  # noqa: BLE001 - a failed call is no verdict, never raised
            return None, "call_failed"


def _requests(items: Sequence[Item], texts: Mapping[str, str]) -> list:
    """One state per group of passages, with every question asked about it."""
    by_group: dict[tuple[str, ...], list] = {}
    for item in items:
        for group in item.groups:
            if item.where == "claims":
                wording = WORDING["claim"]
                ask = zt.Ask(
                    item.key,
                    "",
                    "claim",
                    group,
                    "choice",
                    {},
                    _instructions(wording, item.text),
                    options=tuple(wording["options"].items()),
                )
            else:
                wording = WORDING["missing"]
                ask = zt.Ask(
                    item.key,
                    "",
                    "missing",
                    group,
                    "yes_no",
                    {},
                    _instructions(wording, item.text),
                    wording["yes"],
                    wording["no"],
                )
            by_group.setdefault(group, []).append(ask)
    out = []
    for group, asks in by_group.items():
        state = {"passages": {pid: texts[pid] for pid in group}}
        for start in range(0, len(asks), MAX_QUESTIONS):
            part = asks[start : start + MAX_QUESTIONS]
            out.append((state, {f"q{n}": ask for n, ask in enumerate(part, start=1)}))
    return out


def _instructions(wording: Mapping, statement: str) -> str:
    return wording["instructions"].format(statement=statement) + " " + WORDING["scope"]


def _probability(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 1


def _spread(ask, raw: Mapping | None) -> tuple[dict | None, str | None]:
    """A typed answer as the probability of each relation. A missing-evidence entry's yes (the
    passage states what the entry calls missing) is the probability that the passage contradicts
    it; its no, that the entry holds as far as this passage goes."""
    if raw is None:
        return None, "no_answer"
    if raw.get("type") == "refusal":
        return None, "refusal"
    if ask.kind == "yes_no":
        p = raw.get("probability")
        if not _probability(p):
            return None, "unreadable"
        return {"supports": 1 - p, "contradicts": p, "says_nothing": 0}, None
    spread = raw.get("probabilities")
    if (
        not isinstance(spread, Mapping)
        or set(spread) != set(RELATIONS)
        or not all(_probability(p) for p in spread.values())
    ):
        return None, "unreadable"
    return {r: spread[r] for r in RELATIONS}, None


class ChatJudge:
    """astra: one chat completion per answer, every statement in it, a verdict per statement in
    strict JSON with the model's own probability (stated, not calibrated)."""

    def __init__(self, entry: Mapping, key: str | None, client: httpx.Client) -> None:
        self.name, self.model = entry["name"], entry["model"]
        self.threshold, self.timeout_s = float(entry["threshold"]), float(entry["timeout_s"])
        self._entry, self._key, self._client = entry, key, client
        self._input, self._output = zt.price(entry["input"]), zt.price(entry["output"])

    def judge(self, items: Sequence[Item], texts: Mapping[str, str]) -> JudgeRun:
        """Every item's reading: the relation the model chose, with its passage."""
        started = time.monotonic()
        if not self._key:
            return _failed(self, items, "no_key", 0.0)
        against = {i.key: [pid for g in i.groups for pid in g] for i in items}
        sent = {
            "passages": {pid: texts[pid] for pids in against.values() for pid in pids},
            "statements": [
                {
                    "id": i.key,
                    "kind": "claim" if i.where == "claims" else "missing_evidence",
                    "text": i.text,
                    "judge_against": against[i.key],
                }
                for i in items
            ],
        }
        body = {
            "model": _bare(self.model),
            "reasoning_effort": self._entry["effort"],
            "max_completion_tokens": self._entry["max_output_tokens"],
            "messages": [
                {"role": "developer", "content": WORDING["chat"]},
                {"role": "user", "content": json.dumps(sent, ensure_ascii=False, indent=1)},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "statement_verdicts",
                    "strict": True,
                    "schema": CHAT_SCHEMA,
                },
            },
        }
        run = JudgeRun(self.name, self.model, {}, calls=1)
        try:
            reply = _post(self._client, self._entry["url"], self._key, body, self.timeout_s)
        except httpx.TimeoutException:
            return _failed(self, items, "timeout", time.monotonic() - started)
        except Exception:  # noqa: BLE001 - a failed call is no verdict, never raised
            return _failed(self, items, "call_failed", time.monotonic() - started)
        usage = reply.get("usage") or {}
        run.usage = {k: v for k, v in usage.items() if isinstance(v, int)}
        tokens_in, tokens_out = usage.get("prompt_tokens"), usage.get("completion_tokens")
        if isinstance(tokens_in, int) and isinstance(tokens_out, int):
            micro = math.ceil(tokens_in * self._input + tokens_out * self._output)
            run.cost_usd = round(micro / 1_000_000, 6)
        verdicts, reason = _chat_verdicts(reply, self.model)
        for item in items:
            row = verdicts.get(item.key)
            if row is None:
                run.readings[item.key] = [
                    Reading(tuple(against[item.key]), None, reason or "no_answer")
                ]
                continue
            p, relation = row["probability"], row["relation"]
            named = row["passage_id"]
            passages = (named,) if named in against[item.key] else tuple(against[item.key])
            spread = {r: p if r == relation else round((1 - p) / 2, 6) for r in RELATIONS}
            run.readings[item.key] = [Reading(passages, spread, None)]
        run.failed = int(reason is not None)
        run.latency_s = round(time.monotonic() - started, 3)
        return run


def _chat_verdicts(reply: Mapping, model: str) -> tuple[dict, str | None]:
    """The verdicts of a chat completion by statement ID, or none with the reason."""
    if not zt.pinned(str(reply.get("model") or ""), model):
        return {}, "model_mismatch"
    choices = reply.get("choices") or [{}]
    message = choices[0].get("message") or {}
    if message.get("refusal"):
        return {}, "refusal"
    if choices[0].get("finish_reason") != "stop":
        return {}, "unreadable"
    try:
        rows = json.loads(message.get("content") or "")["verdicts"]
    except (ValueError, KeyError, TypeError):
        return {}, "unreadable"
    out = {}
    for row in rows if isinstance(rows, list) else []:
        if (
            isinstance(row, Mapping)
            and row.get("relation") in RELATIONS
            and _probability(row.get("probability"))
            and isinstance(row.get("passage_id"), str)
            and row.get("id") not in out
        ):
            out[row["id"]] = row
    return out, None


def check(  # noqa: PLR0913 - one answer, its code check and the evidence by keyword
    answer: Mapping | None,
    verification: Mapping,
    *,
    records: Mapping[str, Mapping],
    supplied: Sequence[str],
    positions: Sequence[Mapping] = (),
    judges: Sequence[Judge] = (),
    off_reason: str | None = None,
    policy: str = "strict",
) -> dict:
    """The code check's verification with the source check's verdicts added: a statement a judge
    contradicts joins ``withheld``, one not confirmed goes to ``unconfirmed``, and
    ``source_check`` records which judges ran, each verdict, the latency and the cost."""
    if not judges:
        source = {"status": "off", "reason": off_reason or "no judge configured", "judges": []}
        return {**verification, "unconfirmed": [], "source_check": source}
    if not answer:
        source = {"status": "not_checked", "reason": "no answer", "judges": []}
        return {**verification, "unconfirmed": [], "source_check": source}
    held = frozenset((w["where"], w["index"]) for w in verification["withheld"])
    batch = items(answer, supplied, held)
    if not batch:
        reason = "no statement left after the code checks"
        source = {"status": "not_checked", "reason": reason, "judges": []}
        return {**verification, "unconfirmed": [], "source_check": source}
    cited = {pid for i in batch for g in i.groups for pid in g}
    texts = {pid: generation._passage(records[pid]) for pid in cited}
    started = time.monotonic()
    runs = run_judges(judges, batch, texts)
    latency = round(time.monotonic() - started, 3)
    withheld, unconfirmed, rows = list(verification["withheld"]), [], []
    for item in batch:
        verdicts = {
            j.name: verdict(item, run.readings.get(item.key), j.threshold)
            for j, run in zip(judges, runs, strict=True)
        }
        outcome, cause = decide(verdicts, policy)
        named = [p["bag_code"] for p in positions if product_evidence.names(item.text, p)]
        base = {"where": item.where, "index": item.index, "text": item.text, "positions": named}
        if outcome == "withheld":
            withheld.append({**base, **_withheld(item, verdicts)})
        elif outcome == "unconfirmed":
            unconfirmed.append(
                {**base, "kind": "not_confirmed", "cause": cause, "reason": _unconfirmed(verdicts)}
            )
        rows.append(
            {
                "where": item.where,
                "index": item.index,
                "outcome": outcome,
                "verdicts": {name: _row(v) for name, v in verdicts.items()},
            }
        )
    withheld.sort(key=lambda w: (w["where"] != "claims", w["index"]))
    status = verification["status"]
    if any(w.get("kind") in ("source_contradicts", "gap_stated_by_source") for w in withheld):
        status = "contradicted"
    every_failed = all(not r.calls or r.failed >= r.calls for r in runs)
    source = {
        "status": "failed" if every_failed else "ran",
        "policy": policy,
        "judges": [
            {
                "name": j.name,
                "model": j.model,
                "threshold": j.threshold,
                "latency_s": run.latency_s,
                "cost_usd": run.cost_usd,
                "calls": run.calls,
                "failed": run.failed,
                "error": run.error,
            }
            for j, run in zip(judges, runs, strict=True)
        ],
        "wording_sha256": wording_sha256(),
        "passage_format": PASSAGE_FORMAT,
        "latency_s": latency,
        "cost_usd": round(sum(r.cost_usd for r in runs), 6),
        "skipped": len(held),
        "statements": rows,
    }
    return {
        **verification,
        "status": status,
        "withheld": withheld,
        "unconfirmed": unconfirmed,
        "source_check": source,
    }


def _row(v: Verdict) -> dict:
    return {
        "relation": v.relation,
        "probability": v.probability,
        "passages": list(v.passages),
        "reason": v.reason,
    }


def _withheld(item: Item, verdicts: Mapping[str, Verdict]) -> dict:
    """The withheld entry of a contradicted statement: the strongest contradiction first."""
    against = sorted(
        ((name, v) for name, v in verdicts.items() if v.relation == "contradicts"),
        key=lambda nv: -(nv[1].probability or 0),
    )
    name, top = against[0]
    one = len(top.passages) == 1
    passage = ("Passage " if one else "Passagen ") + ", ".join(top.passages)
    if item.where == "missing_evidence":
        kind = "gap_stated_by_source"
        said = f"{passage} {'nennt' if one else 'nennen'}, was die Aussage als fehlend bezeichnet"
    else:
        kind = "source_contradicts"
        said = f"{passage} {'widerspricht' if one else 'widersprechen'} der Aussage"
        if not one:
            said += " (zusammen gelesen)"
    by = ", ".join(f"{n} {v.probability:.2f}" for n, v in against)
    return {
        "kind": kind,
        "reason": f"Quellenprüfung: {said} ({by}).",
        "passage_id": top.passages[0],  # the first; passage_ids names every one read together
        "passage_ids": list(top.passages),
        "probability": top.probability,
        "judge": name,
    }


def _unconfirmed(verdicts: Mapping[str, Verdict]) -> str:
    said = []
    for name, v in verdicts.items():
        if v.relation is None:
            said.append(f"{name} {NO_VERDICT.get(v.reason or '', v.reason)}")
        elif v.relation == "says_nothing":  # its probability is that of a confirmation
            said.append(f"{name} {SAID[v.relation]} (Bestätigung {v.probability:.2f})")
        else:
            said.append(f"{name} {SAID[v.relation]} ({v.probability:.2f})")
    return "Nicht durch die Quelle bestätigt: " + "; ".join(said) + "."
