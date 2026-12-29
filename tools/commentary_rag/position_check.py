"""The third check of a shown statement: does it apply to the position that was asked about?

The two judges of the product read a statement beside the passages it cites and are not told the asked position
(``claim_verifier``, ``second_check``). «Das Handbuch zur Analysenliste wird aktualisiert» stands in its passage and says
nothing about 6203.56. This check is told. ``position_tie`` first finds where the commentary ties the passages to the
position and completes the evidence; where it finds no tie at all, the statement is withheld without a call. Everything
else goes to one model with one question. A statement passes only when the answer is «ja», quotes at least one tie, and
every quoted tie stands in the supplied passage it names. The check can only withhold.

* ``baseline``: nothing is asked and nothing changes.
* ``shadow``: it is asked, and what it would have done goes into the run record only.
* ``enforced``: a statement the judges released is shown only with a confirmed tie.

Mode per route, model, limits and wording stand in ``position_check.json``; ``SWITCH`` in the server's environment sets
another mode for the route it runs, and no request can.

One function builds the request for the development, the measurement and the product (``prepare``). The model is never told
what another judge said, the class of the tie, or where a statement comes from. One table says what an outcome means
(``OUTCOMES``), and everything that counts reads it.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import cache
from pathlib import Path

import httpx

import claim_verifier as cv
import generation
import judge_v2 as jv
import position_tie

CONFIG = Path(__file__).with_name("position_check.json")
WORDING = Path(__file__).resolve().parents[2] / "docs/evidence/2026-12-29-position-check/wording"
SWITCH = "TARIFHUB_ANALYST_POSITION_CHECK"  # unset: the route's mode in CONFIG; else one of MODES
MODES = ("baseline", "shadow", "enforced")

# The cause of a statement this check withholds, and what a reader sees in its place (approved by Erhan).
UNCONFIRMED = "position_unconfirmed"
REASONS = {
    UNCONFIRMED: "Die Prüfung konnte nicht bestätigen, dass die Aussage für die gefragte Position gilt"
}


@dataclass(frozen=True)
class Counts:
    """What an outcome means: whether the product shows the statement, whether a statement that does not apply counts as
    caught, and whether a right one counts as lost."""

    shown: bool
    caught: bool
    lost: bool


# «unquoted» is a whole reply that the check's own rule withholds: «ja» without a tie, or with a quote that code does not
# find. A technical failure withholds in the product, and no figure profits from it: not caught, and lost.
OUTCOMES = {
    "confirmed": Counts(shown=True, caught=False, lost=False),
    "open": Counts(shown=False, caught=True, lost=True),
    "no": Counts(shown=False, caught=True, lost=True),
    "unquoted": Counts(shown=False, caught=True, lost=True),
    "by_code": Counts(shown=False, caught=True, lost=True),
    "technical": Counts(shown=False, caught=False, lost=True),
}
_VERDICTS = {
    "ja": "yes", "offen": "open", "nein": "no",
    "belegt": "yes", "teilweise": "open", "unbelegt": "no",
}  # fmt: skip


# --- the question ---------------------------------------------------------------------------------


@cache
def load() -> dict:
    """The committed settings: the question, the model and its limits, the retry rule and the mode per route."""
    return json.loads(CONFIG.read_text(encoding="utf-8"))


@cache
def judge() -> jv.Variant:
    """The model that is asked: provider, limits and prices of the second check, held to them by a test."""
    return jv.Variant(
        name="position_check", provider="openai", form="b",
        **{k: v for k, v in load()["judge"].items() if k != "source"},
    )  # fmt: skip


@dataclass(frozen=True)
class Question:
    """One wording. K1 asks a question of its own. K2 asks V1b's question about the statement behind a prefix written by
    code, «Zu Position 1718.10 (Thyreotropin (TSH)): …»."""

    id: str
    system: str
    schema: Mapping
    quotes: str  # the answer's field with the quoted ties
    prefix: Mapping[str, str] | None = None


@cache
def question(name: str | None = None) -> Question:
    """The wording called ``name`` («k1-v1»), or the committed one."""
    name = name or load()["question"]
    if name.startswith("k1-"):
        system = (WORDING / f"{name}.system.txt").read_text(encoding="utf-8")
        return Question(name, system, json.loads((WORDING / "k1.schema.json").read_text(encoding="utf-8")), "bindung")
    prefix = json.loads((WORDING / f"{name}.prefix.json").read_text(encoding="utf-8"))
    return Question(name, jv.system_text("b"), jv.schema("b"), "belege", prefix)


@dataclass(frozen=True)
class Case:
    """A statement as it is shown, the passages it cites and the asked positions: (number, designation)."""

    id: str
    text: str
    citations: tuple[str, ...]
    positions: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Prepared:
    """What code made of a case before any model: the class of its tie, the passages, and the request."""

    case: Case
    kind: str
    how: str | None
    envelopes: Mapping[str, str]  # the cited passages first, then the ones that complete the evidence
    body: Mapping

    @property
    def sha256(self) -> str:
        """The SHA-256 of the whole request."""
        return hashlib.sha256(json.dumps(self.body, ensure_ascii=False).encode("utf-8")).hexdigest()


def prepare(case: Case, records: Mapping[str, Mapping], asked: Question | None = None) -> Prepared:
    """The class of a case and the request about it. ``records`` is the whole commentary by passage ID, as a model is given
    it: a passage of a chapter of refused applications names that chapter in its section title
    (``passage_links.under_refused``). The envelope is the answering model's own, with the edition, page, section and title
    of the passage; the document's title and printed page label stay empty, so the request is the same wherever the
    passages come from. A citation without a record is an error: nobody could read it."""
    asked = asked or question()
    cited = tuple(dict.fromkeys(case.citations))
    if missing := [pid for pid in cited if pid not in records]:
        raise KeyError(f"{case.id}: no passage {missing[0]}")
    positions = [{"bag_code": code, "designation": " ".join(name.split())} for code, name in case.positions]
    tie = position_tie.together(cited, positions, records)
    envelopes = {pid: _envelope(pid, records[pid]) for pid in (*cited, *tie.evidence)}
    return Prepared(case, tie.kind, tie.how, envelopes, _body(asked, case.text, cited, positions, envelopes))


def _envelope(pid: str, record: Mapping) -> str:
    kept = {k: record.get(k) for k in ("edition", "page", "section", "section_title", "context", "text")}
    return generation._passage({**kept, "passage_id": pid})


def _body(
    asked: Question, text: str, cited: Sequence[str], positions: Sequence[Mapping], envelopes: Mapping[str, str]
) -> dict:
    """The JSON body of the call: V1b's own request (model, effort, output allowance, nothing stored), for K1 with its
    own instruction, message and answer form."""
    if asked.prefix is not None:
        named = [f"{p['bag_code']} ({p['designation']})" for p in positions]
        listed = " und ".join([", ".join(named[:-1]), named[-1]] if len(named) > 1 else named)
        text = asked.prefix["several" if len(named) > 1 else "one"].format(positions=listed) + text
        return jv.request(judge(), jv.user_message(jv.Call("", text, tuple(envelopes)), envelopes))[1]
    message = {
        "gefragt": [{"position": p["bag_code"], "bezeichnung": p["designation"]} for p in positions],
        "aussage": text,
        "zitiert": {pid: envelopes[pid] for pid in cited},
        "weitere": {pid: e for pid, e in envelopes.items() if pid not in cited},
    }
    body = jv.request(judge(), json.dumps(message, ensure_ascii=False))[1]
    body["messages"][0]["content"] = asked.system
    body["response_format"]["json_schema"] |= {"name": asked.schema["title"], "schema": asked.schema}
    return body


# --- the call -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Reply:
    """One request and what came back, before anything reads it: the raw body of an HTTP 200, else the error with the
    provider's own words (without key and account)."""

    number: int
    at: str
    seconds: float
    status: int | None
    error: str | None
    raw: str | None


def ask(  # noqa: PLR0913 - one call: who, with what key and client, about what
    prepared: Prepared,
    key: str,
    client: httpx.Client,
    *,
    keep: Callable[[Reply], object] = lambda reply: None,
    sleep: Callable[[float], object] = time.sleep,
    left: Callable[[], float] | None = None,
) -> list[Reply]:
    """Every request of one call; the last one counts. Sent again, after the waits of ``position_check.json``, only on HTTP
    429, HTTP 5xx and connection errors: a reply that came is never asked for twice, whatever it says. ``keep`` gets each
    reply the moment it arrives. With ``left``, the seconds the whole question still has, nothing is sent when it is over."""
    waits, replies = load()["retry"]["wait_s"], []
    for number in range(1, len(waits) + 2):
        rest = judge().timeout_s if left is None else min(judge().timeout_s, left())
        if rest <= 0:
            now = datetime.now(UTC).isoformat(timespec="seconds")
            return [*replies, Reply(number, now, 0.0, None, "timeout", None)]
        reply, again = _once(prepared.body, key, client, number, rest)
        keep(reply)
        replies.append(reply)
        if not again or number > len(waits):
            break
        if left is not None and left() <= waits[number - 1]:
            break  # the time ends before another request could be sent
        sleep(waits[number - 1])
    return replies


def _once(body: Mapping, key: str, client: httpx.Client, number: int, timeout: float) -> tuple[Reply, bool]:
    """One request, and whether it may be sent again."""
    at, started = datetime.now(UTC).isoformat(timespec="seconds"), time.monotonic()

    def reply(status: int | None, error: str | None, raw: str | None) -> Reply:
        return Reply(number, at, round(time.monotonic() - started, 3), status, error, raw)

    try:
        response = client.post(judge().url, json=body, headers=jv._authorized(judge(), key), timeout=timeout)
        raw = response.text
    except httpx.TimeoutException as error:
        connecting = isinstance(error, httpx.ConnectTimeout | httpx.PoolTimeout)
        return reply(None, "connection" if connecting else "timeout", None), connecting
    except httpx.TransportError as error:
        return reply(None, "connection", type(error).__name__), True
    if response.status_code == 200:
        return reply(200, None, raw), False
    error, detail = jv._refusal(response, None, key)
    return reply(response.status_code, error, detail), error in ("rate_limited", "busy")


# --- the reply ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Reading:
    """What code made of the last reply: one of ``OUTCOMES``, the technical error if it is one, and what the model said."""

    outcome: str
    error: str | None = None
    answer: Mapping | None = None
    quotes: tuple[Mapping, ...] = ()
    text: str | None = None
    finish: str | None = None
    model: str | None = None
    tokens: Mapping = field(default_factory=dict)
    cost_usd: float = 0.0


BY_CODE = Reading("by_code")


def read(reply: Reply | None, envelopes: Mapping[str, str], asked: Question | None = None) -> Reading:
    """The outcome of a reply. Confirmed is only «ja» with at least one quoted tie, every one of them found in the supplied
    passage it names, by the quote rule of ``judge_v2``. Whatever cannot be read is technical."""
    asked = asked or question()
    if reply is None or reply.status != 200:
        return Reading("technical", (reply.error if reply else None) or "no_answer")
    try:
        whole = json.loads(reply.raw or "")
        text, error, tokens = jv._openai(whole)
        finish, model = (whole.get("choices") or [{}])[0].get("finish_reason"), whole.get("model")
    except (ValueError, AttributeError, TypeError, IndexError, KeyError):
        return Reading("technical", "invalid_output")
    said = {"text": text, "finish": finish, "model": model, "tokens": tokens, "cost_usd": jv.cost(judge(), tokens)}
    if model != judge().model and not cv.zt.pinned(str(model), judge().model):
        error = "model_mismatch"
    answer = None
    if error is None:
        answer, error = jv._parsed(text, asked.schema)
    if answer is None:
        return Reading("technical", error, **said)
    found = jv.quotes(answer[asked.quotes], envelopes)
    outcome = _VERDICTS[answer["urteil"]]
    if outcome == "yes":
        outcome = "confirmed" if found and all(q["outcome"] != "not_found" for q in found) else "unquoted"
    return Reading(outcome, None, answer, found, **said)


# --- the check over one answer --------------------------------------------------------------------

Key = tuple[str, int]  # where a statement stands in the answer, and its index there


@dataclass(frozen=True)
class Outcome:
    """The check over one answer: what the run record keeps, what the response says (only when enforced), and the
    statements it withholds (only when enforced)."""

    protocol: Mapping
    public: Mapping | None = None
    withheld: frozenset[Key] = frozenset()


@dataclass(frozen=True)
class PositionCheck:
    """A mode and who is asked in it. ``about`` names the question for the run record."""

    mode: str
    ask: Callable[[Sequence[Prepared]], Mapping[str, tuple[Reading, tuple[Reply, ...]]]] | None = None
    about: Mapping = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.mode not in MODES or (self.ask is None and self.mode != "baseline"):
            raise ValueError(f"no position check in mode {self.mode}")

    def read(
        self,
        answer: Mapping | None,
        rows: Sequence[Mapping],
        positions: Sequence[Mapping],
        records: Mapping[str, Mapping],
    ) -> Outcome:
        """The check over the gate's decisions ``rows`` before the second check has answered: asked is every statement the
        judges released. What the code confirmed from the position's own record needs no question. ``records`` is the
        whole commentary, not only what the answering model was given."""
        if self.mode == "baseline":
            return Outcome({"mode": self.mode})
        named = tuple((p["bag_code"], p.get("designation") or "") for p in positions)
        started = time.monotonic()
        prepared: dict[Key, Prepared | None] = {}
        for r in rows:
            if r["released"] and r["confirmed_by"] == "judges":
                claim, key = answer["claims"][r["index"]], (r["where"], r["index"])
                case = Case(f"{key[0]}:{key[1]}", claim["text"], tuple(claim["citations"]), named)
                try:
                    prepared[key] = prepare(case, records)
                except Exception:  # noqa: BLE001 - what cannot be asked about is not confirmed
                    prepared[key] = None
        calls = [p for p in prepared.values() if p is not None and p.kind != "none"]
        replies = self.ask(calls) if calls else {}
        read_as = {key: _of(p, replies) for key, p in prepared.items()}
        measured = {
            "status": _status(read_as.values()),
            "asked": len(read_as),
            "withheld": sum(not OUTCOMES[reading.outcome].shown for reading, _ in read_as.values()),
            "latency_s": round(time.monotonic() - started, 3),
            "cost_usd": round(sum((reading.cost_usd for reading, _ in read_as.values()), 0.0), 6),
        }
        statements = [_kept(key, prepared[key], *read_as[key]) for key in read_as]
        protocol = {"mode": self.mode, **self.about, **measured, "calls": len(calls), "statements": statements}
        if self.mode == "shadow":
            return Outcome(protocol)
        withheld = frozenset(k for k, (reading, _) in read_as.items() if not OUTCOMES[reading.outcome].shown)
        return Outcome(protocol, {"mode": self.mode, **measured}, withheld)


BASELINE = PositionCheck("baseline")


def _of(p: Prepared | None, replies: Mapping[str, tuple]) -> tuple[Reading, tuple[Reply, ...]]:
    if p is None:
        return Reading("technical", "not_prepared"), ()
    return (BY_CODE, ()) if p.kind == "none" else replies.get(p.case.id, (Reading("technical", "no_answer"), ()))


def _status(readings) -> str:
    """«failed» when every statement ended without a usable reply: the check had something to decide and could not."""
    outcomes = [reading.outcome for reading, _ in readings]
    if not outcomes:
        return "not_asked"
    return "failed" if all(o == "technical" for o in outcomes) else "ran"


def _kept(key: Key, p: Prepared | None, reading: Reading, replies: Sequence[Reply]) -> dict:
    """One statement in the run record."""
    return {
        "where": key[0],
        "index": key[1],
        "class": p.kind if p else None,
        "how": p.how if p else None,
        "evidence": [pid for pid in p.envelopes if pid not in p.case.citations] if p else [],
        "request_sha256": p.sha256 if p else None,
        "outcome": reading.outcome,
        "error": reading.error,
        "finish": reading.finish,
        "answer": reading.answer,
        "quotes": [dict(q) for q in reading.quotes],
        "model": reading.model,
        "tokens": dict(reading.tokens),
        "cost_usd": reading.cost_usd,
        "attempts": [
            {k: getattr(r, k) for k in ("number", "at", "seconds", "status", "error")} for r in replies
        ],
    }


# --- the product's settings -----------------------------------------------------------------------


def configured(
    env: Mapping[str, str],
    route: str,
    *,
    client: httpx.Client | None = None,
    sleep: Callable[[float], object] = time.sleep,
    left: Callable[[], float] | None = None,
) -> PositionCheck:
    """The check the server's environment sets for its ``route``. An unknown mode is refused; without its key the check
    stays in force and every statement it would ask about is withheld. ``left`` says how many seconds the question still
    has: what is not back by then counts as a time-out, and nobody waits for it."""
    mode = (env.get(SWITCH) or "").strip() or load()["modes"][route]
    if mode not in MODES:
        raise ValueError(f"{SWITCH}: unknown mode {mode}")
    if mode == "baseline":
        return BASELINE
    asked = question()
    about = {
        "question": asked.id,
        "model": judge().model,
        "effort": judge().level,
        "system_sha256": jv.sha256(asked.system),
        "schema_sha256": jv.sha256(asked.schema),
    }
    return PositionCheck(mode, _Model(env.get(judge().key) or None, client or cv.shared_client(), sleep, left), about)


_LOG = logging.getLogger("uvicorn.error")  # the server's own, as in analyst_api


def _late(statement: str, call: Future) -> None:
    """What a call cost that was still on its way when its question ended: no run holds it."""
    reading, _ = call.result()
    _LOG.warning("Position check: the call about %s ended after its question, USD %.6f, not in the run's cost", statement, reading.cost_usd)


@dataclass(frozen=True)
class _Model:
    """The model behind its key: one call per statement, side by side. Whatever goes wrong is a technical outcome."""

    key: str | None = field(repr=False)
    client: httpx.Client
    sleep: Callable[[float], object]
    left: Callable[[], float] | None = None

    def __call__(self, calls: Sequence[Prepared]) -> dict[str, tuple[Reading, tuple[Reply, ...]]]:
        if self.key is None:
            return {p.case.id: (Reading("technical", "no_key"), ()) for p in calls}
        begun: dict[str, tuple[float, list[Reply]]] = {}  # when each call was begun, and what came back so far
        pool = ThreadPoolExecutor(max_workers=min(load()["workers"], len(calls)))
        running = {p.case.id: pool.submit(self._one, p, begun) for p in calls}
        done, _ = wait(running.values(), timeout=None if self.left is None else max(0.0, self.left()))
        pool.shutdown(wait=False, cancel_futures=True)  # nobody waits for a call that is too late
        out = {}
        for name, call in running.items():
            if call in done:
                out[name] = call.result()
                continue
            attempts: tuple[Reply, ...] = ()
            if name in begun:  # on its way: sent, so the record holds it; the log says what it cost
                at, came = begun[name]
                now = datetime.now(UTC).isoformat(timespec="seconds")
                attempts = (*came, Reply(len(came) + 1, now, round(time.monotonic() - at, 3), None, "timeout", None))
                call.add_done_callback(lambda ended, name=name: _late(name, ended))
            out[name] = (Reading("technical", "timeout"), attempts)
        return out

    def _one(self, p: Prepared, begun: dict[str, tuple[float, list[Reply]]]) -> tuple[Reading, tuple[Reply, ...]]:
        replies: list[Reply] = []
        if self.left is None or self.left() > 0:
            begun[p.case.id] = (time.monotonic(), replies)
        try:
            ask(p, self.key, self.client, keep=replies.append, sleep=self.sleep, left=self.left)
            return read(replies[-1] if replies else Reply(1, "", 0.0, None, "timeout", None), p.envelopes), tuple(replies)
        except Exception:  # noqa: BLE001 - a failed call confirms nothing, and never ends the answer
            return Reading("technical", "call_failed"), tuple(replies)
