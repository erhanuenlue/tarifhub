"""A local provider for the bounded agent: Ollama behind the Anthropic Messages contract the
agent loop speaks (ADR-030). The agent's default model is ``AGENT_DEFAULT_MODEL`` (ADR-033); the
section reader of an import asks ``DEFAULT_MODEL``, whose name is part of a comparison's key.

The agent loop (``evidence_agent.run_case``) talks to an ``anthropic.Anthropic``
client and reads the raw JSON of two calls: ``/v1/messages/count_tokens`` and ``/v1/messages``.
``OllamaTransport`` is the HTTP transport of such a client: it answers those two paths from
Ollama's native ``/api/chat``, so the loop, its bounds, its books and its answer checks run unchanged.
Ollama's own Anthropic endpoint was probed on 2026-12-02 and is not enough: it has no token
count (404) and ignores the answer schema.

The translation, exactly:

* **Count.** The request is sent with ``num_predict: 1``; Ollama's ``prompt_eval_count`` is the prompt
  in the model's own tokens, chat template and tools included. (With ``num_predict: 0`` Qwen3-4B
  stopped after one token, but qwen3.5 and gemma4 took 0 as no limit and wrote a whole answer
  nobody read: issue #175.) A prompt that does not fit the
  context window (``num_ctx``) is refused (HTTP 400), never truncated silently.
* **Messages.** The system prompt, user text, the assistant's text and ``tool_use`` blocks (as
  ``tool_calls``) and each ``tool_result`` (as a ``tool`` message) keep their order.
* **Tools.** Offered as functions while ``tool_choice`` is not ``none``. With ``none`` no tool is sent
  and the request's answer schema (``output_config.format``) becomes Ollama's ``format``, which
  constrains decoding. While a tool is offered the schema cannot constrain decoding, so the answer's
  form is added to the system prompt as one sentence (the only addition to the agent's prompt):
  the schema (``schema_hint="schema"``, the default), an example object of its form with the rule
  that citations name received passages only (``"example"``), or nothing (``False``). On
  2026-12-02 Qwen3-4B copied the schema's shape on two-position questions with the first, and
  invented a passage ID on the three-position question with the second.
* **Asked again.** When the model answers in text while a tool is offered and the text does not
  fit the request's answer schema (``shape``: not JSON, or off the schema), the adapter sends the
  same request once more with the schema as Ollama's ``format``, so decoding is constrained and the
  form is right by construction (issue #163: Qwen3-4B returned the answer nested in the schema's
  own keys). The prompt is unchanged, so Ollama reuses its evaluated prefix and the second pass
  costs only its output. The first pass is streamed and stopped as soon as its first key lies
  outside the (closed) schema, which the loop would refuse whatever followed: on a CPU-only
  host (about 3 output tokens a second) a copied schema then costs seconds, not minutes, and the
  two passes fit the agent's time budget. The loop checks that answer as it checks any other: its citations must
  be passages it supplied; nothing is loosened. Both passes are listed in ``local_passes`` beside
  the message (form, shape, tokens, seconds); the usage counts the prompt once and both outputs.
* **Decoding.** Temperature 0 and a fixed seed; ``max_tokens`` becomes ``num_predict``, capped at
  ``max_output``. The agent's ``thinking`` and ``effort`` settings have no Ollama counterpart and are
  not sent. Ollama's own ``think`` (a switch or a level of a thinking model) is a setting of the
  transport and is sent only when it is given: without it the request has no such key and the
  model's own default holds. Temperature, seed and ``max_output`` are settings too; their defaults
  are the values above. ``defaults`` names what a tag is asked with when no setting says otherwise:
  the agent's default model needs ``think`` false (it thinks for minutes otherwise) and more output;
  every other tag is asked with the values above and without ``think``.
* **Timing.** Every /api/chat request of a call (its count, each pass) leaves one entry in
  ``local_timing`` beside the message: the durations and token counts as Ollama reports them
  (nanoseconds) and the number of characters the model thought. ``eval_count`` holds thinking and
  answer together; Ollama reports no separate count of thinking tokens.
* **Response.** Ollama's message becomes one Anthropic message with the requested model's name:
  text, or one ``tool_use`` block per tool call (several are passed on, and the loop refuses
  them); ``stop_reason`` is ``tool_use``, ``max_tokens`` (Ollama's ``length``) or ``end_turn``;
  usage is Ollama's prompt and output token counts, priced at zero by the product books.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from typing import Any

import httpx

# the section reader's model (analyst_api._reader). Its name is part of every stored comparison's key
# (edition_import.comparison_key), and the approvals of the product page hold under that key alone:
# another model here means another key and a page without its approved sentences (ADR-035)
DEFAULT_MODEL = "qwen3:4b-instruct-2507-q4_K_M"
NUM_CTX = (
    16_384  # Qwen3-4B fits far more; 16k keeps the KV cache near 2.4 GB on a laptop
)
MAX_OUTPUT = (
    2_048  # an answer of D1 took 551 tokens; prompt and output must fit num_ctx
)
SEED = 0
# the model of the agent, the model order and the comparison path (ADR-033, 2026-12-24)
AGENT_DEFAULT_MODEL = "qwen3.5:9b-q4_K_M"
_OWN_DEFAULTS = {AGENT_DEFAULT_MODEL: {"think": False, "max_output": 8_192}}  # of this tag alone
TIMING_KEYS = (  # of an /api/chat response, as Ollama reports them (durations in nanoseconds)
    "total_duration",
    "load_duration",
    "prompt_eval_count",
    "prompt_eval_duration",
    "eval_count",
    "eval_duration",
)


def defaults(model: str) -> dict:
    """What a tag is asked with when no setting says otherwise: ``think`` (None: the key is not
    sent) and the longest output."""
    return {"think": None, "max_output": MAX_OUTPUT} | _OWN_DEFAULTS.get(model, {})


def _error(status: int, kind: str, message: str) -> httpx.Response:
    """An error in the shape the Anthropic SDK reads."""
    body = {"type": "error", "error": {"type": kind, "message": message}}
    return httpx.Response(status, json=body)


def _text(content: Any) -> str:
    """The text of a content field: a string, or the text blocks of a list."""
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content or [] if isinstance(b, dict))


def _example(schema: dict) -> Any:
    """An example object of a JSON schema's form: the choices of an enum joined by " | ", "…" for
    any other text; shown instead of the schema, which a small model may copy as its answer."""
    if "enum" in schema:
        return " | ".join(str(v) for v in schema["enum"])
    kind = schema.get("type")
    if kind == "object":
        return {k: _example(v) for k, v in (schema.get("properties") or {}).items()}
    if kind == "array":
        return [_example(schema.get("items") or {})]
    return "…"


def _fits(value: Any, schema: dict) -> bool:
    """Whether a value has the form of a JSON schema (enum, type, properties, required,
    additionalProperties false, items); a construct it does not know is taken as fitting."""
    if "enum" in schema:
        return value in schema["enum"]
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            return False
        properties = schema.get("properties") or {}
        if any(k not in value for k in schema.get("required") or []):
            return False
        if schema.get("additionalProperties") is False and set(value) - set(properties):
            return False
        return all(_fits(value[k], properties[k]) for k in value if k in properties)
    if kind == "array":
        items = schema.get("items") or {}
        return isinstance(value, list) and all(_fits(v, items) for v in value)
    if kind == "string":
        return isinstance(value, str)
    if kind == "boolean":
        return isinstance(value, bool)
    if kind in ("integer", "number"):
        allowed = int if kind == "integer" else (int, float)
        return isinstance(value, allowed) and not isinstance(value, bool)
    return True


def shape(text: str, schema: dict) -> str:
    """How an answer's text stands to its schema: fits, off_schema or not_json."""
    try:
        value = json.loads(text)
    except ValueError:
        return "not_json"
    return "fits" if _fits(value, schema) else "off_schema"


_FIRST_KEY = re.compile(r'\s*\{\s*"((?:[^"\\]|\\.)*)"\s*:')


def off_from_start(prefix: str, schema: dict) -> bool:
    """Whether the start of an answer's text already lies outside a closed object schema: its
    first key is complete and not one of the schema's properties (with additionalProperties
    false no text that follows can make it fit). Anything else is read to its end."""
    if schema.get("type") != "object" or schema.get("additionalProperties") is not False:
        return False
    first = _FIRST_KEY.match(prefix)
    return first is not None and first.group(1) not in (schema.get("properties") or {})


def to_ollama(  # noqa: PLR0913 - keyword-only settings of one request
    body: dict,
    *,
    num_ctx: int = NUM_CTX,
    max_output: int = MAX_OUTPUT,
    schema_hint: bool | str = "schema",
    think: bool | str | None = None,
    temperature: float = 0,
    seed: int = SEED,
) -> dict:
    """The Ollama /api/chat request for one Anthropic Messages request. ``think`` is added only
    when it is given, after every key of before."""
    choice = (body.get("tool_choice") or {}).get("type")
    offered = bool(body.get("tools")) and choice != "none"
    schema = ((body.get("output_config") or {}).get("format") or {}).get("schema")
    system = body.get("system") or ""
    if isinstance(system, list):
        system = _text(system)
    style = {True: "schema", False: "off", "0": "off"}.get(schema_hint, schema_hint)
    if offered and schema is not None and style == "schema":
        system += (
            "\n\nWenn du antwortest statt zu suchen, antworte nur mit einem JSON-Objekt nach diesem "
            "Schema: " + json.dumps(schema, ensure_ascii=False)
        )
    elif offered and schema is not None and style == "example":
        system += (
            "\n\nWenn du antwortest statt zu suchen, antworte nur mit einem JSON-Objekt dieser "
            "Form (ein Beispiel, kein Schema): "
            + json.dumps(_example(schema), ensure_ascii=False)
            + ". In citations stehen nur ids von Passagen, die du erhalten hast."
        )
    messages: list[dict] = [{"role": "system", "content": system}] if system else []
    for message in body.get("messages", []):
        content = message.get("content")
        if message.get("role") == "assistant":
            blocks = (
                content
                if isinstance(content, list)
                else [{"type": "text", "text": content}]
            )
            calls = [
                {"function": {"name": b["name"], "arguments": b.get("input") or {}}}
                for b in blocks
                if b.get("type") == "tool_use"
            ]
            out = {
                "role": "assistant",
                "content": _text([b for b in blocks if b.get("type") == "text"]),
            }
            if calls:
                out["tool_calls"] = calls
            messages.append(out)
            continue
        if isinstance(content, str):
            messages.append({"role": "user", "content": content})
            continue
        text = [b for b in content or [] if b.get("type") == "text"]
        for block in content or []:
            if block.get("type") == "tool_result":
                messages.append(
                    {"role": "tool", "content": _text(block.get("content"))}
                )
        if text:
            messages.append({"role": "user", "content": _text(text)})
    request: dict = {
        "model": body["model"],
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": temperature,
            "seed": seed,
            "num_ctx": num_ctx,
            "num_predict": min(int(body.get("max_tokens") or max_output), max_output),
        },
    }
    if offered:
        request["tools"] = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t.get("description", ""),
                    "parameters": t.get("input_schema", {"type": "object"}),
                },
            }
            for t in body["tools"]
        ]
    elif schema is not None:
        request["format"] = schema
    if think is not None:
        request["think"] = think
    return request


def from_ollama(model: str, data: dict) -> dict:
    """The Anthropic message for one Ollama /api/chat response."""
    message = data.get("message") or {}
    calls = message.get("tool_calls") or []
    content: list[dict] = []
    if message.get("content") and not calls:
        content.append({"type": "text", "text": message["content"]})
    for n, call in enumerate(calls):
        function = call.get("function") or {}
        arguments = function.get("arguments")
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except ValueError:
                arguments = {"_unparsed": arguments}
        seed = json.dumps(
            [n, function.get("name"), arguments], sort_keys=True, ensure_ascii=False
        )
        content.append(
            {
                "type": "tool_use",
                "id": "toolu_local_" + hashlib.sha256(seed.encode()).hexdigest()[:20],
                "name": function.get("name"),
                "input": arguments if isinstance(arguments, dict) else {},
            }
        )
    stop = (
        "tool_use"
        if calls
        else "max_tokens"
        if data.get("done_reason") == "length"
        else "end_turn"
    )
    digest = hashlib.sha256(
        json.dumps(content, sort_keys=True, ensure_ascii=False).encode()
    )
    return {
        "id": "msg_local_" + digest.hexdigest()[:24],
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": content,
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": {
            "input_tokens": int(data.get("prompt_eval_count") or 0),
            "output_tokens": int(data.get("eval_count") or 0),
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 0,
        },
    }


def _noted(data: dict, form: str, seconds: float, *, constrained: bool, stopped: bool) -> dict:
    """One pass of a request as ``local_passes`` lists it: no text, only its form and cost."""
    return {
        "format": constrained,
        "shape": form,
        "stopped_early": stopped,
        "input_tokens": int(data.get("prompt_eval_count") or 0),
        "output_tokens": int(data.get("eval_count") or 0),
        "seconds": seconds,
    }


def _timed(data: dict, request: str, *, constrained: bool = False, stopped: bool = False) -> dict:
    """One /api/chat request of a call as ``local_timing`` lists it: what Ollama reports of its
    time and tokens (None where it reports nothing) and how many characters the model thought."""
    thinking = (data.get("message") or {}).get("thinking") or ""
    return {
        "request": request,  # count (num_predict 1) or generate
        "format": constrained,
        "stopped_early": stopped,
        **{key: data.get(key) for key in TIMING_KEYS},
        "thinking_chars": len(thinking),
    }


def _left(ends: float) -> float:
    """The seconds left until ``ends``; the time-out of the caller's client when there are none."""
    left = ends - time.monotonic()
    if left <= 0:
        raise httpx.ReadTimeout("the time of this call is over")
    return left


class OllamaTransport(httpx.BaseTransport):
    """The transport of an Anthropic client whose model runs in Ollama at ``ollama_url``."""

    def __init__(  # noqa: PLR0913 - keyword-only settings of one transport
        self,
        ollama_url: str,
        *,
        num_ctx: int = NUM_CTX,
        max_output: int = MAX_OUTPUT,
        timeout_s: float = 900.0,
        upstream: httpx.BaseTransport | None = None,
        schema_hint: bool | str = "schema",
        ask_again: bool = True,
        think: bool | str | None = None,
        temperature: float = 0,
        seed: int = SEED,
    ) -> None:
        self._client = httpx.Client(
            base_url=ollama_url.rstrip("/"), timeout=timeout_s, transport=upstream
        )
        self._timeout_s = timeout_s
        self._num_ctx, self._max_output, self._hint = num_ctx, max_output, schema_hint
        self._ask_again = ask_again
        # what every request of this transport carries beside the defaults of before
        self._sampling = {"think": think, "temperature": temperature, "seed": seed}
        self._counted: dict | None = None  # the timing of the last count, listed with its call

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        """Answer /v1/messages/count_tokens and /v1/messages from Ollama's /api/chat."""
        try:
            body = json.loads(request.content or b"{}")
        except ValueError:
            return _error(400, "invalid_request_error", "the request is not JSON")
        path = request.url.path
        ends = self._ends(request)
        if path.endswith("/v1/messages/count_tokens"):
            return self._count(body, ends)
        if path.endswith("/v1/messages"):
            return self._create(body, ends)
        return _error(404, "not_found_error", f"the local provider has no {path}")

    def _ends(self, request: httpx.Request) -> float:
        """When the answer has to be there: the limit the caller sets for this one call holds for every
        pass of it together, and never beyond this transport's own."""
        own = (request.extensions.get("timeout") or {}).get("read")
        return time.monotonic() + (self._timeout_s if own is None else min(own, self._timeout_s))

    def _chat(self, payload: dict, ends: float) -> httpx.Response:
        return self._client.post("/api/chat", json=payload, timeout=_left(ends))

    def _count(self, body: dict, ends: float) -> httpx.Response:
        payload = to_ollama({**body, "max_tokens": 1}, num_ctx=self._num_ctx, **self._sampling)
        payload["options"]["num_predict"] = 1  # one token: 0 is no limit for some models
        answer = self._chat(payload, ends)
        if answer.status_code != 200:
            return _error(answer.status_code, "api_error", answer.text[:300])
        self._counted = _timed(answer.json(), "count")
        counted = int(answer.json().get("prompt_eval_count") or 0)
        if counted + 1 >= self._num_ctx:
            return _error(
                400,
                "invalid_request_error",
                f"the prompt does not fit num_ctx {self._num_ctx}",
            )
        return httpx.Response(200, json={"input_tokens": counted})

    def _overflow(self, data: dict, payload: dict) -> httpx.Response | None:
        if (
            int(data.get("prompt_eval_count") or 0) + payload["options"]["num_predict"]
            > self._num_ctx
        ):
            return _error(
                400,
                "invalid_request_error",
                f"the prompt and output exceed num_ctx {self._num_ctx}",
            )
        return None

    def _pass(self, payload: dict, ends: float) -> tuple[dict | None, httpx.Response | None, float]:
        """One /api/chat pass: its data, or the error response to return; and its seconds."""
        started = time.monotonic()
        answer = self._chat(payload, ends)
        seconds = round(time.monotonic() - started, 1)
        if answer.status_code != 200:
            return None, _error(answer.status_code, "api_error", answer.text[:300]), seconds
        data = answer.json()
        return data, self._overflow(data, payload), seconds

    def _streamed(
        self, payload: dict, schema: dict, ends: float
    ) -> tuple[dict | None, httpx.Response | None, float, bool]:
        """The first pass, streamed: stopped as soon as its first key lies outside a closed
        schema (the loop would refuse that answer whatever follows), else read to its end."""
        started, content, calls, last, stopped = time.monotonic(), "", [], {}, False
        thinking = ""  # a thinking model's chunks before its answer: kept for their length only
        said = {"json": {**payload, "stream": True}, "timeout": _left(ends)}
        with self._client.stream("POST", "/api/chat", **said) as answer:
            if answer.status_code != 200:
                answer.read()
                seconds = round(time.monotonic() - started, 1)
                return None, _error(answer.status_code, "api_error", answer.text[:300]), seconds, False
            chunks = 0
            for line in answer.iter_lines():
                if not line.strip():
                    continue
                last = json.loads(line)
                chunks += 1
                message = last.get("message") or {}
                content += message.get("content") or ""
                thinking += message.get("thinking") or ""
                calls += message.get("tool_calls") or []
                if last.get("done"):
                    break
                if not calls and off_from_start(content, schema):
                    stopped = True  # leaving the block closes the stream: Ollama stops generating
                    break
                _left(ends)  # each chunk comes in time by itself: only this ends the whole answer
        seconds = round(time.monotonic() - started, 1)
        data = {k: v for k, v in last.items() if k not in ("message", "done")}
        data["message"] = {"role": "assistant", "content": content}
        if thinking:
            data["message"]["thinking"] = thinking
        if calls:
            data["message"]["tool_calls"] = calls
        if stopped:  # no final chunk: its output is the chunks read, one token each
            data = {"message": data["message"], "eval_count": chunks, "done_reason": "stop"}
            return data, None, seconds, True
        return data, self._overflow(data, payload), seconds, False

    def _create(self, body: dict, ends: float) -> httpx.Response:
        payload = to_ollama(
            body,
            num_ctx=self._num_ctx,
            max_output=self._max_output,
            schema_hint=self._hint,
            **self._sampling,
        )
        schema = ((body.get("output_config") or {}).get("format") or {}).get("schema")
        timing, self._counted = ([self._counted] if self._counted else []), None
        if "tools" not in payload or schema is None or not self._ask_again:
            data, failed, _ = self._pass(payload, ends)
            if failed is not None:
                return failed
            timing.append(_timed(data, "generate", constrained="format" in payload))
            return httpx.Response(
                200, json={**from_ollama(body["model"], data), "local_timing": timing}
            )
        data, failed, seconds, stopped = self._streamed(payload, schema, ends)
        if failed is not None:
            return failed
        timing.append(_timed(data, "generate", stopped=stopped))
        message = data.get("message") or {}
        passes = []
        if not message.get("tool_calls"):
            form = "off_schema" if stopped else shape(message.get("content") or "", schema)
            passes.append(_noted(data, form, seconds, constrained=False, stopped=stopped))
            if form != "fits":
                again, failed, seconds = self._pass({**payload, "format": schema}, ends)
                if failed is not None:
                    return failed
                timing.append(_timed(again, "generate", constrained=True))
                form = shape((again.get("message") or {}).get("content") or "", schema)
                passes.append(_noted(again, form, seconds, constrained=True, stopped=False))
                data = {
                    **again,
                    "prompt_eval_count": again.get("prompt_eval_count")
                    or data.get("prompt_eval_count"),
                    "eval_count": int(data.get("eval_count") or 0)
                    + int(again.get("eval_count") or 0),
                }
        answer = from_ollama(body["model"], data)
        if passes:
            answer["local_passes"] = passes
        answer["local_timing"] = timing
        return httpx.Response(200, json=answer)

    def close(self) -> None:
        """Close the connection pool to Ollama."""
        self._client.close()


def client(ollama_url: str, *, timeout_s: float = 900.0, wrap=None, **options):
    """An Anthropic client whose calls the local model in Ollama answers (no key, no cost).
    ``wrap`` may wrap the transport (the API's tracing does)."""
    import anthropic  # noqa: PLC0415 - the ai extra

    transport = OllamaTransport(ollama_url, timeout_s=timeout_s, **options)
    if wrap is not None:
        transport = wrap(transport)
    return anthropic.Anthropic(
        api_key="local-no-key",
        base_url="http://local-provider",
        max_retries=0,
        timeout=timeout_s,
        http_client=httpx.Client(transport=transport, timeout=timeout_s),
    )
