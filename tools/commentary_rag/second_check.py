"""The second check of an answer (#184): one variant of the second judge (``judge_v2``) on top of
today's release gate (``answer_gate``), in the mode the server sets for its route.

* ``baseline``: the second judge is not called, today's gate decides alone.
* ``shadow``: it is asked, and what it would have done goes into the run record only; the response
  adds how the check ended, how long it took and what it cost.
* ``enforced``: a statement the judges of the source check released is shown only with a usable
  «belegt» of the second judge. No key, an error, a timeout, an answer cut off or outside the
  schema, a missing quote or a check point contradicting the release: each withholds it. So does a verdict that is
  not there when the question's own time is over (``left``).

It can only withhold (``judge_v2.on_top``). Asked is every statement the gate releases on the judges'
word, with the passages it cites as the answering model read them; never one the code confirmed, one
already withheld, one without a citation, or an entry on missing evidence.

The variant, the mode per route and the settings that differ from the measurement stand in
``second_check.json``; ``SWITCH`` in the server's environment sets another mode for the route it
runs. No request can. Only such a deliberate change leaves the release to today's judges alone.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import asdict, dataclass, field, replace
from functools import cache, partial
from pathlib import Path

import httpx

import claim_verifier as cv
import generation
import judge_v2 as jv

CONFIG = Path(__file__).with_name("second_check.json")
SWITCH = "TARIFHUB_ANALYST_SECOND_CHECK"  # unset: the route's mode in CONFIG; else one of MODES
MODES = ("baseline", "shadow", "enforced")
# Why a call brought no usable verdict, in plain German.
UNUSABLE = {
    "contradictory_verdict": "Urteil widerspricht sich selbst",
    "judge_quote_invalid": "kein Beleg, der so in der zitierten Passage steht",
    "no_key": "kein Schlüssel für das Prüfmodell",
    "timeout": "Zeitlimit überschritten",
    "connection": "keine Verbindung zum Anbieter",
    "rate_limited": "Anbieter nimmt gerade keine Anfragen an",
    "busy": "Störung beim Anbieter",
    "no_credit": "Anbieter lehnt die Anfrage ab",
    "call_failed": "Aufruf fehlgeschlagen",
    "refusal": "Prüfmodell verweigert das Urteil",
    "no_answer": "keine Antwort",
    "truncated": "Antwort abgeschnitten",
    "invalid_output": "Antwort unlesbar",
    "model_mismatch": "anderes Modell hat geantwortet",
}

Key = tuple[str, int]  # where a statement stands in the answer, and its index there


@dataclass(frozen=True)
class Asked:
    """What came back for one statement: the verdict as code reads it, and every attempt."""

    verdict: jv.Verdict
    attempts: tuple[jv.Attempt, ...] = ()


_UNANSWERED = Asked(jv.Verdict(None, "no_answer", (), False, "judge_no_verdict"))


@dataclass(frozen=True)
class Outcome:
    """The second check over one answer: what the run record keeps and what the response may say;
    and, only when it is enforced, its decision per statement and why a verdict is not usable."""

    protocol: dict
    public: dict
    decisions: Mapping[Key, Mapping] = field(default_factory=dict)
    unusable: Mapping[Key, str] = field(default_factory=dict)


@dataclass(frozen=True)
class SecondCheck:
    """A mode and who is asked in it. ``about`` names the question for the run record."""

    mode: str
    ask: Callable[[Sequence[jv.Call], Mapping[str, str]], Mapping[str, Asked]] | None = None
    about: Mapping = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.mode not in MODES or (self.ask is None and self.mode != "baseline"):
            raise ValueError(f"no second check in mode {self.mode}")

    def read(
        self, answer: Mapping | None, rows: Sequence[Mapping], records: Mapping[str, Mapping]
    ) -> Outcome:
        """The second check over the gate's decisions ``rows``; ``records`` are the passages the
        answering model was given."""
        public = {"mode": self.mode, "status": None, "asked": None, "withheld": None,
                  "latency_s": None, "cost_usd": None}  # fmt: skip
        if self.mode == "baseline":
            return Outcome({"mode": self.mode}, public)
        calls = {
            (r["where"], r["index"]): _call(answer["claims"][r["index"]], r)
            for r in rows
            if r["released"] and r["confirmed_by"] == "judges"
        }
        cited = {pid for call in calls.values() for pid in call.citations}
        envelopes = {pid: generation._passage(records[pid]) for pid in cited}
        started = time.monotonic()
        replies = self.ask(list(calls.values()), envelopes) if calls else {}
        latency = round(time.monotonic() - started, 3)
        asked = {key: _checked(replies.get(call.id, _UNANSWERED)) for key, call in calls.items()}
        decided = {
            (d["where"], d["index"]): d
            for d in jv.on_top(answer or {}, rows, {k: a.verdict for k, a in asked.items()})
        }
        unusable = {
            key: UNUSABLE.get(a.verdict.error or a.verdict.cause, UNUSABLE["call_failed"])
            for key, a in asked.items()
            if a.verdict.cause in ("judge_no_verdict", "judge_quote_invalid")
        }
        status = "failed" if len(unusable) == len(calls) else "ran"
        measured = {
            "status": status if calls else "not_asked",
            "asked": len(calls),
            "withheld": sum(not decided[key]["released"] for key in calls),
            "latency_s": latency,
            "cost_usd": round(
                sum((t.cost_usd for a in asked.values() for t in a.attempts), 0.0), 6
            ),
        }
        protocol = {
            "mode": self.mode,
            **self.about,
            **measured,
            "unusable": len(unusable),
            "failed": sum(a.verdict.answer is None for a in asked.values()),
            "statements": [_kept(row, decided[row["where"], row["index"]], asked) for row in rows],
        }
        if self.mode == "shadow":  # what is shown stays baseline's; the page counts what it cost and how long it took
            return Outcome(protocol, public | {k: measured[k] for k in ("status", "latency_s", "cost_usd")})
        return Outcome(protocol, public | measured, decided, unusable)


BASELINE = SecondCheck("baseline")


def _checked(reply: Asked) -> Asked:
    """Keep the judge's answer for the record. Only an unsupported point contradicts a release."""
    verdict = reply.verdict
    if verdict.released and "unsupported" in (verdict.answer or {}).get("pruefpunkte", {}).values():
        return replace(reply, verdict=replace(
            verdict, released=False, cause="judge_no_verdict", error="contradictory_verdict"
        ))
    return reply


def _call(claim: Mapping, row: Mapping) -> jv.Call:
    return jv.Call(f"{row['where']}:{row['index']}", claim["text"], tuple(claim["citations"]))


def _kept(row: Mapping, after: Mapping, asked: Mapping[Key, Asked]) -> dict:
    """One statement in the run record: the gate's decision before, the decision with the second
    check, and whether it was asked; «not asked» and «asked and failed» are two states."""
    key = (row["where"], row["index"])
    out = {
        "where": key[0],
        "index": key[1],
        "released_before": row["released"],
        "released": after["released"],
        "cause": after["cause"],
    }
    if key not in asked:
        why = "confirmed_by_code" if row["confirmed_by"] == "brief" else "withheld_before"
        why = {"uncited": "without_citation", "missing_evidence": "missing_evidence"}.get(
            row["cause"], why
        )
        return out | {"state": "not_asked", "why": why}
    verdict = asked[key].verdict
    return out | {
        "state": "answered" if verdict.answer is not None else "failed",
        "error": verdict.error,
        "answer": verdict.answer,
        "quotes": list(verdict.quotes),
        "objections": jv.deviations(verdict.answer) if verdict.answer else [],
        "attempts": [
            {k: v for k, v in asdict(attempt).items() if k != "verdict"}
            for attempt in asked[key].attempts
        ],
    }


# --- the product's settings -----------------------------------------------------------------------


@cache
def load() -> dict:
    """The committed settings: the variant, the mode per route, the timeout and the workers."""
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def variant() -> jv.Variant:
    """The chosen variant as it was measured, with the product's timeout."""
    return replace(jv.variants()[load()["variant"]], timeout_s=float(load()["timeout_s"]))


def configured(
    env: Mapping[str, str],
    route: str,
    *,
    client: httpx.Client | None = None,
    sleep: Callable[[float], object] = time.sleep,
    left: Callable[[], float] | None = None,
) -> SecondCheck:
    """The second check the server's environment sets for its ``route``. An unknown mode is refused;
    without its key the check stays in force and every statement it would ask about fails. ``left``
    says how many seconds of the question's time are left; without it only each call's own timeout
    holds."""
    mode = (env.get(SWITCH) or "").strip() or load()["modes"][route]
    if mode not in MODES:
        raise ValueError(f"{SWITCH}: unknown mode {mode}")
    if mode == "baseline":
        return BASELINE
    chosen = variant()
    about = {
        "variant": chosen.name,
        "model": chosen.model,
        "effort": chosen.level,
        "timeout_s": chosen.timeout_s,
        "system_sha256": jv.sha256(jv.system_text(chosen.form)),
        "schema_sha256": jv.sha256(jv.schema(chosen.form)),
        "user_message": jv.USER_MESSAGE,
    }
    key = env.get(chosen.key) or None
    return SecondCheck(mode, _Judge(chosen, key, client or cv.shared_client(), sleep, left), about)


_LOG = logging.getLogger("uvicorn.error")  # the server's own, as in analyst_api


def _late(statement: str, reply: Future) -> None:
    """What a call cost that was still on its way when its question ended: no run holds it."""
    cost = sum(a.cost_usd for a in reply.result().attempts)
    _LOG.warning("Second check: the call about %s ended after its question, USD %.6f, not in the run's cost", statement, cost)


class _Over(Exception):
    """The question's time is over: a verdict would come too late to be read."""


@dataclass(frozen=True)
class _Judge:
    """The chosen variant behind its key: one call per statement, side by side. Whatever goes wrong
    is a missing verdict."""

    variant: jv.Variant
    key: str | None
    client: httpx.Client
    sleep: Callable[[float], object]
    left: Callable[[], float] | None = None

    def __call__(self, calls: Sequence[jv.Call], envelopes: Mapping[str, str]) -> dict[str, Asked]:
        """What came back per statement by the time the question's own is over: a call not begun by
        then is never sent, nor is a busy judge asked again after it; one still on its way has no verdict, and nobody waits for it."""
        began, sending, turn = time.monotonic(), set(), threading.Lock()

        def begin(statement: str) -> None:
            """Under one lock with the look at who is on the way: past the end nobody sets out."""
            with turn:
                self._within(0.0)
                sending.add(statement)

        pool = ThreadPoolExecutor(max_workers=min(load()["workers"], len(calls)))
        try:
            replies = {call.id: pool.submit(self._one, call, envelopes, begin) for call in calls}
            wait(replies.values(), timeout=None if self.left is None else max(0.0, self.left()))
            with turn:
                under_way = set(sending)
            out = {}
            for key, reply in replies.items():
                if reply.done() and not reply.cancelled():
                    out[key] = reply.result()
                elif key not in under_way:  # never begun, or its thread finds the time over
                    reply.cancel()
                    out[key] = self._failed("timeout")
                else:  # on its way: sent, so the record holds it; the log says what it cost
                    sent = jv.Attempt(1, "timeout", None, True, False, round(time.monotonic() - began, 3), None, None)
                    out[key] = replace(self._failed("timeout"), attempts=(sent,))
                    reply.add_done_callback(partial(_late, key))
            return out
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

    def _one(self, call: jv.Call, envelopes: Mapping[str, str], begin: Callable[[str], None]) -> Asked:
        if self.key is None:
            return self._failed("no_key")
        try:
            begin(call.id)
            attempts = jv.ask(
                self.variant, self.key, self.client, call, envelopes, sleep=self._wait
            )
        except _Over:
            return self._failed("timeout")
        except Exception:  # noqa: BLE001 - a failed call is no verdict, never raised
            return self._failed("call_failed")
        if self.left is not None and self.left() <= 0:  # it came, too late to count: its cost stays
            return Asked(self._failed("timeout").verdict, tuple(attempts))
        last = attempts[-1]  # one that found the provider out of credit or busy has no verdict
        return Asked(last.verdict or self._failed(last.error).verdict, tuple(attempts))

    def _within(self, seconds: float) -> None:
        """Nothing more is sent when the question's time is over so many seconds from now."""
        if self.left is not None and self.left() <= seconds:
            raise _Over

    def _wait(self, seconds: float) -> None:
        """The wait before a busy judge is asked again."""
        self._within(seconds)
        self.sleep(seconds)
        self._within(0.0)  # the thread may have been woken late

    def _failed(self, error: str) -> Asked:
        return Asked(jv.read(None, error, self.variant.form, {}))
