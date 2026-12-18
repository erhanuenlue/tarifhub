"""The second judge (#184): one statement against the passages it cites, by a model that gives an
overall verdict and quotes its evidence. Here it is measured; the product puts one variant of it on
top of its release gate (``second_check``), and asks it what was measured.

The judge only judges. A statement is released when the overall verdict is ``belegt``, every quote
stands in the passage it names and no technical error occurred (``read``); everything else is
withheld with one cause. That decision is code, and it is the same for both question forms:

* form ``a`` asks for the overall verdict, a reason and the evidence;
* form ``b`` asks for the source sentences first, then for the phrases that limit them and for ten
  check points, then for the overall verdict. What it says before the verdict is kept and counted
  (``deviations``) and changes no release.

Both texts and both output schemas are the files of ``WORDING``, word for word. A quote is compared
after ``corpus.normalize`` (NFC and whitespace) and nothing else: a word hyphenated at a line end
stays in two parts, and a sign stays the sign it is, so a wrong comparison can only withhold.

``on_top`` joins the verdicts with the decisions of the release gate (``answer_gate``). It can only
withhold: a ``belegt`` confirms nothing, and a statement the code confirmed from the brief is never
put to a verdict. ``SemanticJudge`` stands behind the product's ``Judge`` protocol for the same
reason without a probability: ``claim_verifier.decide`` can read no confirmation from it.

The transports differ only in the two adapters (``_openai``, ``_google``): the request, the reply's
text, its model and its tokens. This module reads no label and knows of no file that holds one.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

import claim_verifier as cv
import corpus

ROOT = Path(__file__).resolve().parents[2]
CONFIG = Path(__file__).with_name("judge_v2.json")
WORDING = ROOT / "docs/evidence/2026-12-16-judge-v2/bundle/wording"
FORMS = ("a", "b")
USER_MESSAGE = '{"aussage": <text>, "passagen": {<citation ID>: <envelope>}}'

# Why the new judge withholds a statement. The gate's own causes (answer_gate.REASONS) stay.
CAUSES = {
    "judge_partly": "overall verdict «teilweise»",
    "judge_unsupported": "overall verdict «unbelegt»",
    "judge_quote_invalid": "no quote, or a quote that is not in the cited passage it names",
    "judge_no_verdict": "no usable verdict: no answer, timeout, truncated or invalid output",
}
# Every cause in Erhan's five groups; what belongs to none of them keeps its own name. The fine
# cause is always logged, so the groups can change without a new call.
GROUPS = {
    "citation_mismatch": (
        "uncited",
        "citation_unrelated",
        "place_not_cited",
        "no_checked_place",
        "judge_quote_invalid",
        "foreign_reason",
        "unclear_reason",
        "foreign_section",
        "unclear_subject",
    ),
    "numeric_mismatch": ("number_not_in_citation", "uncheckable", "not_in_named_passage"),
    "semantic_unsupported": ("says_nothing", "source_contradicts", "judge_unsupported"),
    "semantic_partial": ("judge_partly",),
    "technical_error": (
        "call_failed",
        "no_judge_answered",
        "no_key",
        "switched_off",
        "not_configured",
        "not_judged",
        "judge_no_verdict",
    ),
    # the group keeps its name: since #207 the code says it could not confirm, «contradicts_brief»
    # stands only in earlier run records
    "contradicts_brief": ("contradicts_brief", "brief_unconfirmed"),
    "code_judge_disagree": ("code_judge_disagree",),
    "judges_disagree": ("judges_disagree",),
    "missing_evidence": ("missing_evidence",),
}
_GROUP = {cause: name for name, causes in GROUPS.items() for cause in causes}
_OF_VERDICT = {"teilweise": "judge_partly", "unbelegt": "judge_unsupported"}

_ENVELOPE = re.compile(
    r"<passage [^>]*>\n(?:<tabellenkopf>[^<]*</tabellenkopf>\n)?(?P<body>[^<]*)\n</passage>"
)


def group(cause: str) -> str:
    """The group of a cause (or its own name); an unknown cause is an error, never a default."""
    return _GROUP[cause]


# --- the question ---------------------------------------------------------------------------------


@cache
def system_text(form: str) -> str:
    """The instruction of a form: form a's file; for form b one empty line and the addendum
    behind it."""
    text = (WORDING / "form_a_system.txt").read_bytes().decode("utf-8")
    if form == "a":
        return text
    addendum = (WORDING / "form_b_addendum.txt").read_bytes().decode("utf-8")
    return text.rstrip("\n") + "\n\n" + addendum


@cache
def schema(form: str) -> dict:
    """The output schema of a form."""
    return json.loads((WORDING / f"form_{form}_schema.json").read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Call:
    """What one call is about: an ID for the log, the statement and the passages it cites."""

    id: str
    text: str
    citations: tuple[str, ...]


def user_message(call: Call, envelopes: Mapping[str, str]) -> str:
    """Everything a judge is told of a statement: its text and the passages it cites."""
    cited = {pid: envelopes[pid] for pid in dict.fromkeys(call.citations)}
    return json.dumps({"aussage": call.text, "passagen": cited}, ensure_ascii=False)


def sha256(value: str | Mapping) -> str:
    """The SHA-256 of a text, or of an object as JSON in its own key order."""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- the answer: its shape, its quotes, the release -------------------------------------------------


@dataclass(frozen=True)
class Verdict:
    """What code made of one answer: the parsed answer or why there is none, each quote's outcome,
    and whether the statement is released, else the one cause."""

    answer: dict | None
    error: str | None
    quotes: tuple[dict, ...]
    released: bool
    cause: str | None


def body(envelope: str) -> str:
    """The passage's text inside its envelope, as the judge saw it (escaped): no attribute of the
    header and no table header."""
    return _ENVELOPE.fullmatch(envelope)["body"]


def quotes(evidence: Sequence[Mapping], envelopes: Mapping[str, str]) -> tuple[dict, ...]:
    """Each quote with its outcome: ``verbatim``, ``normalised`` (found only after
    ``corpus.normalize`` on both sides) or ``not_found``, and the form it was found in: the
    passage's ``text``, or the ``escaped`` one of the envelope."""
    return tuple(_quote(e["id"], e["zitat"], envelopes) for e in evidence)


def _quote(pid: str, quote: str, envelopes: Mapping[str, str]) -> dict:
    compared = corpus.normalize(quote)
    row = {"id": pid, "quote": quote, "compared": compared, "outcome": "not_found", "form": None}
    if pid not in envelopes:
        return row | {"why": "not a cited passage"}
    if not compared:
        return row | {"why": "empty"}
    escaped = body(envelopes[pid])
    forms = {"text": html.unescape(escaped), "escaped": escaped}
    for outcome, wanted, read_as in (
        ("verbatim", quote, str),
        ("normalised", compared, corpus.normalize),
    ):
        for form, text in forms.items():
            if wanted in read_as(text):
                return row | {"outcome": outcome, "form": form}
    return row | {"why": "not in the passage"}


def read(text: str | None, error: str | None, form: str, envelopes: Mapping[str, str]) -> Verdict:
    """The release rule, the same for both forms. ``envelopes`` are the statement's cited passages;
    ``error`` is a technical error of the call, which no text outweighs."""
    answer = None
    if error is None:
        answer, error = _parsed(text, schema(form))
    if answer is None:
        return Verdict(None, error, (), False, "judge_no_verdict")
    found = quotes(answer["belege"], envelopes)
    cause = _OF_VERDICT.get(answer["urteil"])
    if cause is None and not (found and all(q["outcome"] != "not_found" for q in found)):
        cause = "judge_quote_invalid"
    return Verdict(answer, None, found, cause is None, cause)


def deviations(answer: Mapping) -> list[str]:
    """Where form b's own checks object: the check points that are ``unsupported`` and
    ``einschraenkungen`` when a phrase was ``dropped``. Counted, never part of the release."""
    points = [k for k, v in (answer.get("pruefpunkte") or {}).items() if v == "unsupported"]
    dropped = any(e["status"] == "dropped" for e in answer.get("einschraenkungen") or ())
    return points + ["einschraenkungen"] * dropped


def _parsed(text: str | None, wanted: Mapping) -> tuple[dict | None, str | None]:
    try:
        answer = json.loads(text or "")
    except ValueError:
        return None, "invalid_output" if text else "no_answer"
    return (answer, None) if _fits(answer, wanted) else (None, "invalid_output")


def _fits(value: object, wanted: Mapping) -> bool:
    """Whether ``value`` has the shape of a schema, in the few keywords the two schemas use."""
    kind = wanted["type"]
    if kind == "object":
        fields = wanted["properties"]
        return (
            isinstance(value, dict)
            and value.keys() == fields.keys() == set(wanted["required"])
            and all(_fits(value[k], v) for k, v in fields.items())
        )
    if kind == "array":
        return isinstance(value, list) and all(_fits(v, wanted["items"]) for v in value)
    if kind == "boolean":
        return isinstance(value, bool)
    return isinstance(value, str) and value in wanted.get("enum", (value,))


# --- together with the release gate ---------------------------------------------------------------


def on_top(
    answer: Mapping, rows: Sequence[Mapping], verdicts: Mapping[tuple[str, int], Verdict]
) -> list[dict]:
    """The gate's decision per statement (``rows``) with the new verdicts on top, one cause per
    withheld statement. Only a statement the judges released and that cites a passage needs a
    verdict: one that is missing or failed withholds it. A statement the gate withheld keeps the
    gate's cause, and one the code confirmed from the brief stays as it is."""
    out = []
    for row in rows:
        key, cause = (row["where"], row["index"]), row["cause"]
        if row["released"] and row["confirmed_by"] != "brief" and _cites(answer, key):
            verdict = verdicts.get(key)
            cause = verdict.cause if verdict else "judge_no_verdict"
        out.append(
            {
                "where": row["where"],
                "index": row["index"],
                "released": row["released"] and cause is None,
                "cause": cause,
                "confirmed_by": row["confirmed_by"],
            }
        )
    return out


def _cites(answer: Mapping, key: tuple[str, int]) -> bool:
    where, index = key
    return where == "claims" and bool(answer["claims"][index].get("citations"))


# --- the call -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Variant:
    """One cell of the matrix: a provider's model at its level, with one question form."""

    name: str
    provider: str
    form: str
    model: str
    level: str
    key: str  # the name of the environment variable, never its value
    url: str
    api: str
    input: str
    output: str
    max_output_tokens: int
    timeout_s: float


@dataclass(frozen=True)
class Attempt:
    """One request and what came back. ``final`` is the attempt that counts; one that found the
    provider out of credit or busy beyond the retries ``halts`` it and counts as none."""

    number: int
    error: str | None
    status: int | None
    final: bool
    halts: bool
    latency_s: float
    model: str | None
    reply_id: str | None
    tokens: dict = field(default_factory=dict)
    cost_usd: float = 0.0
    verdict: Verdict | None = None
    detail: str | None = None  # the provider's own error code and message


@cache
def load() -> dict:
    """The recorded configuration of the matrix."""
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def variants() -> dict[str, Variant]:
    """The four variants by name, in the order of the matrix."""
    config = load()
    shared = ("model", "level", "key", "url", "api", "input", "output")
    limits = ("max_output_tokens", "timeout_s")
    return {
        name: Variant(
            name=name,
            **cell,
            **{k: config["providers"][cell["provider"]][k] for k in (*shared, *limits)},
        )
        for name, cell in config["variants"].items()
    }


def request(variant: Variant, message: str) -> tuple[dict, dict]:
    """The headers (without the key) and the JSON body of one call."""
    if variant.provider == "openai":
        return {}, {
            "model": variant.model,
            "reasoning_effort": variant.level,
            "max_completion_tokens": variant.max_output_tokens,
            "store": False,
            "messages": [
                {"role": "developer", "content": system_text(variant.form)},
                {"role": "user", "content": message},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema(variant.form)["title"],
                    "strict": True,
                    "schema": schema(variant.form),
                },
            },
        }
    return {"Api-Revision": "2026-05-20"}, {
        "model": variant.model,
        "system_instruction": system_text(variant.form),
        "input": message,
        "generation_config": {
            "thinking_level": variant.level,
            "max_output_tokens": variant.max_output_tokens,
        },
        "response_format": {
            "type": "text",
            "mime_type": "application/json",
            "schema": schema(variant.form),
        },
        "store": False,
        "stream": True,  # the output limit of an unstreamed answer is lower (judge_v2.json)
    }


def _authorized(variant: Variant, key: str) -> dict:
    if variant.provider == "openai":
        return {"Authorization": f"Bearer {key}"}
    return {"x-goog-api-key": key}


def _openai(reply: Mapping) -> tuple[str | None, str | None, dict]:
    """(text, technical error, tokens) of a chat completion."""
    usage = reply.get("usage") or {}
    tokens = {
        "input": usage.get("prompt_tokens"),
        "output": usage.get("completion_tokens"),  # the reasoning tokens are among them
        "reasoning": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
        "cached": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
    }
    choice = (reply.get("choices") or [{}])[0]
    message = choice.get("message") or {}
    if message.get("refusal"):
        return None, "refusal", tokens
    finish = choice.get("finish_reason")
    error = None if finish == "stop" else "truncated" if finish == "length" else "no_answer"
    return message.get("content"), error, tokens


def _google(reply: Mapping) -> tuple[str | None, str | None, dict]:
    """(text, technical error, tokens) of an interaction: the text of its model_output steps."""
    usage = reply.get("usage") or {}
    written, thought = usage.get("total_output_tokens"), usage.get("total_thought_tokens")
    tokens = {
        "input": usage.get("total_input_tokens"),
        "output": None if written is None else written + (thought or 0),  # both are charged
        "reasoning": thought,
        "cached": usage.get("total_cached_tokens"),
    }
    text = "".join(
        part.get("text") or ""
        for step in reply.get("steps") or []
        if step.get("type") == "model_output"
        for part in step.get("content") or []
        if part.get("type") == "text"
    )
    status = reply.get("status")
    error = (
        None if status == "completed" else "truncated" if status == "incomplete" else "no_answer"
    )
    return text, error, tokens


def _joined(response: httpx.Response, until: float) -> dict:
    """The interaction a stream of events adds up to, in the shape of an unstreamed one: its
    model_output steps from their pieces, the rest from the last event; or the provider's
    ``error``. A stream that ends before its answer is a broken connection, and one that is not
    through at ``until`` is a timeout."""
    steps: dict[int, dict] = {}
    for line in response.iter_lines():
        if time.monotonic() > until:
            raise httpx.ReadTimeout("the whole call took longer than its limit")
        if not line.startswith("data:") or line.endswith("[DONE]"):
            continue
        event = json.loads(line.removeprefix("data:"))
        kind = event.get("event_type")
        if kind == "error":
            return {"error": event["error"]}
        if kind == "interaction.completed":
            return event["interaction"] | {"steps": [steps[i] for i in sorted(steps)]}
        if kind == "step.start":
            begun = event["step"]
            steps[event["index"]] = {"type": begun["type"], "content": begun.get("content") or []}
        elif kind == "step.delta" and event["delta"]["type"] == "text":
            steps[event["index"]]["content"].append(event["delta"])
    raise httpx.RemoteProtocolError("the stream ended before the answer")


_READ = {"openai": _openai, "google": _google}
_IDENTIFIERS = re.compile(r"(?:sk-|AIza|org-|proj_|projects/)[\w*.-]+")
_NO_CREDIT = re.compile(r"credit|insufficient_quota|spend_limit|prepa(?:y|id)|billing", re.I)
# The codes of an error event inside a stream, whose HTTP status is 200 all the same.
_QUOTA = re.compile(r"\b(?:402|429)\b|exhausted|rate_limit|too_many|quota", re.I)
_SERVER = re.compile(r"\b5\d\d\b|unavailable|internal|overloaded|deadline", re.I)


def ask(  # noqa: PLR0913 - one call: who, with what key and client, about what
    variant: Variant,
    key: str,
    client: httpx.Client,
    call: Call,
    envelopes: Mapping[str, str],
    *,
    sleep: Callable[[float], object] = time.sleep,
) -> list[Attempt]:
    """Every attempt of one call, the last one final unless it halts the provider. Asked again (at
    most twice, with a longer wait each time) only on HTTP 429, 5xx and connection errors; a call
    that came back is never repeated, whatever it said."""
    cited = {pid: envelopes[pid] for pid in dict.fromkeys(call.citations)}
    headers, sent = request(variant, user_message(call, cited))
    waits = load()["retry"]["wait_s"]
    attempts = []
    for number in range(1, len(waits) + 2):
        attempt, again = _once(variant, client, headers, key, sent, cited)
        last = number > len(waits)
        out_of_credit = attempt["error"] == "no_credit"
        halts = out_of_credit or (last and attempt["error"] == "rate_limited")
        final = not halts and (not again or last)
        if final and attempt.get("verdict") is None:
            attempt["verdict"] = read(None, attempt["error"], variant.form, cited)
        attempts.append(Attempt(number=number, final=final, halts=halts, **attempt))
        if final or halts:
            break
        sleep(waits[number - 1])
    return attempts


def _once(  # noqa: PLR0913 - the parts of one request
    variant, client, headers, secret, sent, cited
) -> tuple[dict, bool]:
    """One request: the fields of its attempt, and whether it may be sent again."""
    started = time.monotonic()
    row = {"status": None, "model": None, "reply_id": None, "error": None}
    headers = headers | _authorized(variant, secret)

    def done(**more) -> dict:
        return row | {"latency_s": round(time.monotonic() - started, 3)} | more

    options = {"json": sent, "headers": headers, "timeout": variant.timeout_s}
    reply: object = None
    try:
        if sent.get("stream"):
            with client.stream("POST", variant.url, **options) as response:
                if response.status_code == 200:
                    reply = _joined(response, started + variant.timeout_s)
                else:
                    response.read()
        else:
            response = client.post(variant.url, **options)
    except httpx.TimeoutException as error:
        connecting = isinstance(error, (httpx.ConnectTimeout, httpx.PoolTimeout))
        return done(error="connection" if connecting else "timeout"), connecting
    except httpx.TransportError as error:
        return done(error="connection", detail=type(error).__name__), True
    except (ValueError, AttributeError, TypeError, KeyError):
        return done(error="invalid_output", status=200), False
    row["status"] = response.status_code
    if response.status_code != 200 or (sent.get("stream") and "error" in reply):
        error, detail = _refusal(response, reply, secret)
        return done(error=error, detail=detail), error in ("rate_limited", "busy")
    try:
        reply = response.json() if reply is None else reply
        text, error, tokens = _READ[variant.provider](reply)
    except (ValueError, AttributeError, TypeError, IndexError):
        return done(error="invalid_output"), False
    row |= {"model": reply.get("model"), "reply_id": reply.get("id")}
    if row["model"] != variant.model and not cv.zt.pinned(str(row["model"]), variant.model):
        error = "model_mismatch"
    verdict = read(text, error, variant.form, cited)
    return (
        done(error=verdict.error, tokens=tokens, cost_usd=cost(variant, tokens), verdict=verdict),
        False,
    )


def _refusal(response: httpx.Response, reply: Mapping | None, secret: str) -> tuple[str, str]:
    """(technical error, the provider's own words) of a refused request or of an error event."""
    if reply is not None:
        detail = _problem(reply, secret)
        code = str(reply["error"].get("code") if isinstance(reply["error"], dict) else "")
        quota, busy = bool(_QUOTA.search(code)), bool(_SERVER.search(code))
    else:
        try:
            detail = _problem(response.json(), secret)
        except ValueError:
            detail = _problem(response.text, secret)
        quota, busy = response.status_code in (402, 429), response.status_code >= 500
    if response.status_code == 402 or (quota and _NO_CREDIT.search(detail)):
        return "no_credit", detail
    return "rate_limited" if quota else "busy" if busy else "call_failed", detail


def _problem(said: object, secret: str) -> str:
    """The provider's own words (code, type, status, message), without the key, a masked key or an
    account's ID: the log is committed."""
    said = said[0] if isinstance(said, list) and said else said
    said = (said.get("error") or said) if isinstance(said, dict) else said
    if isinstance(said, dict):
        parts = (str(said[k]) for k in ("code", "type", "status", "message") if said.get(k))
        said = " | ".join(parts)
    return _IDENTIFIERS.sub("[redacted]", str(said).replace(secret, "[redacted]"))[:500]


def cost(variant: Variant, tokens: Mapping) -> float:
    """The calculated cost in USD at the recorded prices, without a cache discount."""
    price_in, price_out = cv.zt.price(variant.input), cv.zt.price(variant.output)
    micro = (tokens.get("input") or 0) * price_in + (tokens.get("output") or 0) * price_out
    return round(float(micro) / 1_000_000, 6)


# --- behind the product's Judge protocol ------------------------------------------------------------


@dataclass
class SemanticRun(cv.JudgeRun):
    """What the judge brought back for one answer: the verdicts under their own key. Its readings
    hold no probability, so today's policy reads no confirmation from them."""

    verdicts: dict[str, Verdict] = field(default_factory=dict)


class SemanticJudge:
    """One variant as a ``claim_verifier.Judge``: one call per claim that cites a passage."""

    threshold = 1.0

    def __init__(self, variant: Variant, key: str, client: httpx.Client) -> None:
        self.name, self.model, self.timeout_s = variant.name, variant.model, variant.timeout_s
        self._variant, self._key, self._client = variant, key, client

    def judge(self, items: Sequence[cv.Item], texts: Mapping[str, str]) -> SemanticRun:
        """A verdict for every claim; a missing-evidence entry is not asked."""
        started = time.monotonic()
        claims = [i for i in items if i.where == "claims" and i.groups]
        calls = [Call(i.key, i.text, i.groups[0]) for i in claims]
        with ThreadPoolExecutor(max_workers=max(1, min(8, len(calls)))) as pool:
            asked = list(
                pool.map(lambda c: ask(self._variant, self._key, self._client, c, texts), calls)
            )
        run = SemanticRun(
            self.name,
            self.model,
            {i.key: [cv.Reading(g, None, "no_answer") for g in i.groups] for i in items},
        )
        for call, attempts in zip(calls, asked, strict=True):
            run.calls += len(attempts)
            run.failed += attempts[-1].error is not None
            run.cost_usd = round(run.cost_usd + sum(a.cost_usd for a in attempts), 6)
            failed = read(None, attempts[-1].error, self._variant.form, {})
            run.verdicts[call.id] = attempts[-1].verdict or failed
        run.latency_s = round(time.monotonic() - started, 3)
        return run
